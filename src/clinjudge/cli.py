"""Command line: `clinjudge <command> --study <id> ...`. Run `clinjudge --help` for the list.

    clinjudge studies                         list the studies this install knows
    clinjudge validate --study S [--table]    check the answer key; --table prints every planted error
    clinjudge outputs  --study S --out DIR    write every output variant as JSON
    clinjudge judge    --study S --judge J    run an LLM judge (cached; --dry-run shows the prompts)
    clinjudge score    --study S [--model M]  match judge outputs to the answer key -> results/
    clinjudge agree    --study S              clinician agreement from the ratings database -> results/
    clinjudge protocol --study S [-o FILE]    the study protocol as Markdown
    clinjudge serve                           the web app (http://localhost:8080)

Studies can add their own commands (for example `clinjudge lab_explanations build`).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from pathlib import Path
from typing import Any

from .core import registry
from .core.study import Study


def _load_env_file() -> None:
    """Read KEY=value lines from ./.env (API keys, server URLs) without overriding the environment."""
    p = Path.cwd() / ".env"
    if not p.exists():
        return
    for line in p.read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            if v.strip():
                os.environ.setdefault(k.strip(), v.strip())


def _clean(x: Any) -> Any:
    if isinstance(x, float) and math.isnan(x):
        return None
    if isinstance(x, dict):
        return {k: _clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_clean(v) for v in x]
    return x


# ---------------------------------------------------------------- commands


def cmd_studies(args: argparse.Namespace) -> int:
    for sid in registry.available():
        try:
            st = registry.get(sid)
            n = len(st.load_items())
            print(f"{sid:<20} {st.title} ({n} items, judges: {', '.join(st.judge_labels.values())})")
        except Exception as e:  # noqa: BLE001
            print(f"{sid:<20} (could not load: {e})")
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    st = registry.get(args.study)
    items = st.load_items()
    summary = st.answer_key_summary(items)
    print(f"{summary['n_items']} items, {summary['n_outputs']} outputs, {summary['n_errors']} planted errors "
          f"({summary['n_subtle']} subtle); clinician reviewed: {'all' if summary['all_reviewed'] else 'not all'}")
    print("by tier: " + ", ".join(f"{t} {n}" for t, n in summary["by_tier"].items()))
    print("by type: " + ", ".join(f"{t} {n}" for t, n in summary["by_type"].items() if n))
    if args.table and hasattr(st, "error_table"):
        print("\n" + st.error_table(items))
    if args.evidence:
        for it in items:
            rows = {r.ref: r for r in st.source_rows(it)}
            for v in it.variants:
                for m in v.mutations:
                    cited = " | ".join(f"{r}:{rows[r].text[:42]}" for r in m.evidence_refs if r in rows)
                    print(f"{m.error_id:<16} {m.type:<20}{cited}")
    problems = st.validate(items)
    if problems:
        print("\nPROBLEMS:\n  " + "\n  ".join(problems))
    return 1 if any(not p.startswith("target not met") for p in problems) else 0


def cmd_outputs(args: argparse.Namespace) -> int:
    st = registry.get(args.study)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    n = 0
    for it in st.load_items():
        for vid, parts in st.outputs(it).items():
            (out / f"{vid}.json").write_text(json.dumps({"variant_id": vid, "item_id": it.item_id, "parts": parts},
                                                        indent=2, ensure_ascii=False))
            n += 1
    print(f"wrote {n} outputs to {out}")
    return 0


def cmd_judge(args: argparse.Namespace) -> int:
    from .core.llm import LLM, CallCapReached, NoApiKey, ServerUnavailable

    _load_env_file()
    st = registry.get(args.study)
    ids = [j.id for j in st.judges]
    judges = [j for j in ids if st.judge(j).kind == "llm"] if args.judge == "all" else [args.judge]
    if not judges or any(j not in ids for j in judges):
        print(f"unknown judge; {st.id} has {', '.join(ids)}")
        return 1
    llm = None
    if any(st.judge(j).kind == "llm" for j in judges):
        llm = LLM(model=args.model, dry_run=args.dry_run, provider=args.provider)
        if not args.dry_run:
            try:
                llm.check_ready()
            except (NoApiKey, ServerUnavailable) as e:
                print(f"{e}\nUse --dry-run to inspect prompts. No outputs written.")
                return 1
        print(f"study={st.id} provider={llm.provider} model={llm.model}")
    work = [(it, vid, parts) for it in st.load_items() for vid, parts in st.outputs(it).items()]
    if args.variants:
        keep = set(args.variants.split(","))
        work = [w for w in work if w[1] in keep]
    if args.limit:
        work = work[: args.limit]
    try:
        for j in judges:
            out_dir = st.outputs_dir / st.output_folder(j, llm.model if llm else None)
            out_dir.mkdir(parents=True, exist_ok=True)
            for it, vid, parts in work:
                try:
                    rec = st.run_judge(j, llm, it, vid, parts)
                except NotImplementedError:
                    print(f"{j} is not run by `clinjudge judge`; see `clinjudge {st.id} --help`.")
                    return 1
                if rec.get("error") == "dry_run":
                    continue
                (out_dir / f"{vid}.json").write_text(json.dumps(rec, indent=1, ensure_ascii=False))
                nf = len(rec["output"]["findings"]) if rec.get("output") else "ERR"
                print(f"{j} {vid}: findings={nf} {rec.get('error') or ''}")
    except (CallCapReached, NoApiKey, ServerUnavailable) as e:
        print(f"STOPPED: {e}")
    if llm:
        print(f"LLM calls used so far: {llm.calls_used}/{llm.hard_cap}")
    return 0


def cmd_score(args: argparse.Namespace) -> int:
    from .core.metrics import compute_all, write_results

    st = registry.get(args.study)
    model = args.model or st.default_model
    opts = dict(o.split("=", 1) for o in args.option or [])
    match_opts: dict[str, Any] = {k: v.lower() in ("1", "true", "yes") for k, v in opts.items()}
    if args.strict_spec:
        match_opts["strict_spec"] = True
    res = compute_all(st, st.load_items(), model=model, **match_opts)
    write_results(res, st.results_dir, suffix="_strict" if args.strict_spec else "")
    m = res["metrics"]
    print(f"study={st.id} status={m['status']} judges={m['judges_available']} errors={m['n_errors']} "
          f"high={m['n_high_errors']}")
    for j, d in m["per_judge"].items():
        p = d["primary"]
        print(f"  {j}: {p['k']}/{p['n']} = {p['p']} ({p['lo']}-{p['hi']})")
    return 0


def cmd_agree(args: argparse.Namespace) -> int:
    from .core.agreement import compute
    from .core.ratings import connect, db_path

    st = registry.get(args.study)
    con = connect(st.id)
    if con is None:
        print(f"No ratings database at {db_path(st.id)}.")
        return 1

    def load(name: str) -> Any:
        p = st.results_dir / name
        return json.loads(p.read_text()) if p.exists() else None

    res = _clean(compute(con, st, st.load_items(), load("matches.json") or {}, load("flags.json") or []))
    st.results_dir.mkdir(parents=True, exist_ok=True)
    (st.results_dir / "agreement.json").write_text(json.dumps(res, indent=1))
    print(json.dumps({k: res[k] for k in ("unlock_rule", "unlocked", "progress")}, indent=1))
    return 0


def cmd_protocol(args: argparse.Namespace) -> int:
    from .core.protocol import markdown

    st = registry.get(args.study)
    md = markdown(st, st.load_items())
    if args.out:
        Path(args.out).write_text(md)
        print(f"wrote {args.out}")
    else:
        print(md)
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    os.environ.setdefault("PORT", str(args.port))
    if args.study:
        os.environ["CLINJUDGE_STUDY"] = args.study
    from .app.main import run

    run()
    return 0


# ---------------------------------------------------------------- parser


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="clinjudge", description="Measure how well judges find errors in clinical "
                                 "AI outputs.")
    sub = ap.add_subparsers(dest="command", required=True)

    def with_study(p: argparse.ArgumentParser, required: bool = True) -> argparse.ArgumentParser:
        p.add_argument("--study", required=required, choices=list(registry.available()), metavar="STUDY",
                       help=f"one of: {', '.join(registry.available())}")
        return p

    sub.add_parser("studies", help="list studies").set_defaults(fn=cmd_studies)
    p = with_study(sub.add_parser("validate", help="check the answer key"))
    p.add_argument("--table", action="store_true", help="print every planted error for clinical review")
    p.add_argument("--evidence", action="store_true", help="print each planted error with the source rows it cites")
    p.set_defaults(fn=cmd_validate)
    p = with_study(sub.add_parser("outputs", help="write every output variant as JSON"))
    p.add_argument("--out", required=True)
    p.set_defaults(fn=cmd_outputs)
    p = with_study(sub.add_parser("judge", help="run judges (LLM, or deterministic ones written in Python)"))
    p.add_argument("--judge", default="all", help="a judge id, or all (every LLM judge)")
    p.add_argument("--model", default=None, help="model name (default: $JUDGE_MODEL or the provider default)")
    p.add_argument("--provider", default=None, choices=["local", "anthropic"], help="default: $JUDGE_PROVIDER or local")
    p.add_argument("--limit", type=int, default=None, help="max outputs per judge")
    p.add_argument("--variants", default=None, help="comma-separated variant ids")
    p.add_argument("--dry-run", action="store_true", help="print prompts, call nothing, write nothing")
    p.set_defaults(fn=cmd_judge)
    p = with_study(sub.add_parser("score", help="score judge outputs against the answer key"))
    p.add_argument("--model", default=None, help="whose LLM-judge outputs to score (default: the study's)")
    p.add_argument("--strict-spec", action="store_true", help="clinical notes: spec-literal omission matching")
    p.add_argument("--option", action="append", help="extra matching option for the study, key=value")
    p.set_defaults(fn=cmd_score)
    with_study(sub.add_parser("agree", help="clinician agreement from the ratings database")).set_defaults(fn=cmd_agree)
    p = with_study(sub.add_parser("protocol", help="the study protocol as Markdown"))
    p.add_argument("-o", "--out", default=None)
    p.set_defaults(fn=cmd_protocol)
    p = with_study(sub.add_parser("serve", help="run the web app"), required=False)
    p.add_argument("--port", type=int, default=8080)
    p.set_defaults(fn=cmd_serve)

    # study-specific commands: clinjudge <study id> <command> ...
    for sid in registry.available():
        try:
            st: Study = registry.get(sid)
        except Exception:  # noqa: BLE001  (a broken third-party study must not break the CLI)
            continue
        extra = st.cli_commands()
        if not extra:
            continue
        sp = sub.add_parser(sid, help=f"{st.title}: study-specific commands")
        ssub = sp.add_subparsers(dest="study_command", required=True)
        for name, help_, add_args, fn in extra:
            q = ssub.add_parser(name, help=help_)
            add_args(q)
            q.set_defaults(fn=fn)
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.fn(args) or 0)


if __name__ == "__main__":
    sys.exit(main())
