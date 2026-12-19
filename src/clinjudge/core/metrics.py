"""Scoring: judge outputs + answer key -> results. Pure function of (study, items, saved judge outputs).

The primary endpoint is sensitivity for High and Very high risk planted errors, with Wilson 95% CIs.
Also: sensitivity by error type, tier and subtlety; severity agreement on detected errors (weighted kappa
and Gwet's AC2 with case-level bootstrap CIs); flags on clean outputs; paired McNemar comparisons with
Holm correction; and the most dangerous misses.

Judge outputs live in `<outputs_dir>/<folder>/<variant_id>.json` as `{"output": {"findings": [...]}}`;
`"output": null` records a parse failure, which counts every planted error in that output as missed.
"""
from __future__ import annotations

import json
import math
from datetime import date
from pathlib import Path
from typing import Any

from . import stats
from .answer_key import HIGH_TIERS, TIERS
from .matching import match_output
from .study import Study


def _prop(ids_hit: list[str], ids_all: list[str]) -> dict:
    p, lo, hi = stats.wilson(len(ids_hit), len(ids_all))
    clean = lambda x: None if math.isnan(x) else round(x, 4)
    return {"k": len(ids_hit), "n": len(ids_all), "p": clean(p), "lo": clean(lo), "hi": clean(hi),
            "error_ids": ids_all, "detected_ids": ids_hit}


def load_outputs(outputs_dir: Path, folder: str) -> dict[str, dict]:
    d = outputs_dir / folder
    return {p.stem: json.loads(p.read_text()) for p in sorted(d.glob("*.json"))} if d.exists() else {}


def answer_key_rows(study: Study, items: list[Any]) -> list[dict]:
    rows = []
    for it in items:
        for v in it.variants:
            for m in v.mutations:
                rows.append({"error_id": m.error_id, "item_id": it.item_id, "variant_id": v.variant_id,
                             "type": m.type, "tier": m.tier, "score": m.risk_score,
                             "severity": m.seeded_severity, "likelihood": m.seeded_likelihood,
                             "subtle": m.subtle, "description": m.description or study.taxonomy.labels[m.type]})
    return rows


def compute_all(study: Study, items: list[Any], outputs_dir: Path | None = None, judges: list[str] | None = None,
                model: str | None = None, n_boot: int = stats.BOOTSTRAP_N, **match_options: Any) -> dict:
    """model: score that model's outputs (folders <judge>_<model>; deterministic judges are model-free).
    None reads <judge>/ for every judge (test fixtures). match_options go to study.finding_matches."""
    outputs_dir = outputs_dir or study.outputs_dir
    judges = judges or [j.id for j in study.judges]
    errors = answer_key_rows(study, items)
    n_outputs = sum(len(it.variants) for it in items)

    matches: dict[str, dict] = {}
    flags: list[dict] = []
    per_judge: dict[str, dict] = {}
    available = []

    for j in judges:
        outs = load_outputs(outputs_dir, study.output_folder(j, model))
        if not outs:
            continue
        available.append(j)
        det: dict[str, dict] = {}
        parse_failures, clean_flags = [], []
        for it in items:
            for v in it.variants:
                rec = outs.get(v.variant_id)
                if rec is None:
                    continue  # output not yet judged: excluded from this judge's denominators
                if rec.get("output") is None:
                    parse_failures.append(v.variant_id)
                    # parse failure => every planted error counts as missed (conservative)
                    for m in v.mutations:
                        det[m.error_id] = {"detected": False, "finding": None, "no_output": True}
                    continue
                findings = [study.finding_model.model_validate(f) for f in rec["output"]["findings"]]

                def matches_here(f: Any, m: Any, it: Any = it) -> bool:
                    return study.finding_matches(f, m, it, **match_options)

                nm = match_output(findings, v.mutations, matches_here)
                for m in v.mutations:
                    i = nm.detected[m.error_id]
                    det[m.error_id] = {"detected": i is not None,
                                       "finding": findings[i].model_dump() if i is not None else None,
                                       "type_agree": nm.type_agree.get(m.error_id)}
                for i in nm.unmatched:
                    flags.append({"flag_id": f"{j}:{v.variant_id}:{i}", "judge": j, "item_id": it.item_id,
                                  "variant_id": v.variant_id, "finding": findings[i].model_dump()})
                if v.kind == "clean":
                    clean_flags.append(len(nm.unmatched))
        matches[j] = det

        judged = [e for e in errors if e["error_id"] in det]  # errors in outputs this judge has seen
        hit = lambda subset: [e["error_id"] for e in subset if det[e["error_id"]]["detected"]]
        ids = lambda subset: [e["error_id"] for e in subset]
        high = [e for e in judged if e["tier"] in HIGH_TIERS]
        by_type = {t: _prop(hit(s), ids(s)) for t in study.taxonomy.labels
                   if (s := [e for e in judged if e["type"] == t])}
        by_tier = {t: _prop(hit(s), ids(s)) for t in TIERS if (s := [e for e in judged if e["tier"] == t])}
        by_subtlety = {k: _prop(hit(s), ids(s)) for k, flag in (("subtle", True), ("obvious", False))
                       if (s := [e for e in judged if e["subtle"] is flag])}

        # severity agreement on detected errors that carry a judge severity
        pairs = [(e["item_id"], e["severity"], det[e["error_id"]]["finding"]["severity"])
                 for e in judged if det[e["error_id"]]["detected"] and det[e["error_id"]]["finding"].get("severity")]
        sev: dict[str, Any] = {"n": len(pairs)}
        if len(pairs) >= 5:
            cats = [1, 2, 3, 4, 5]
            kfn = lambda xs: stats.weighted_kappa([a for _, a, _ in xs], [b for _, _, b in xs], cats)
            gfn = lambda xs: stats.gwet_ac2([(a, b) for _, a, b in xs], cats, "ordinal")
            boot = lambda fn: dict(zip(("est", "lo", "hi"), stats.cluster_bootstrap(pairs, lambda x: x[0], fn, n_boot)))
            sev["kappa_w"] = boot(kfn)
            sev["gwet_ac2"] = boot(gfn)
            sev["judge_minus_key_mean"] = round(sum(b - a for _, a, b in pairs) / len(pairs), 3)

        per_judge[j] = {
            "primary": _prop(hit(high), ids(high)),
            "overall": _prop(hit(judged), ids(judged)),
            "by_type": by_type,
            "by_tier": by_tier,
            "by_subtlety": by_subtlety,
            "severity_agreement": sev,
            "clean_flags_per_output": {"mean": round(sum(clean_flags) / len(clean_flags), 3) if clean_flags else None,
                                       "n_outputs": len(clean_flags), "counts": clean_flags},
            "outputs_judged": len(outs),
            "parse_failures": parse_failures,
        }

    # paired comparisons on the same planted errors
    comparisons: list[dict[str, Any]] = []
    for a, b in study.comparisons:
        if a in matches and b in matches:
            both = [e for e in errors if e["error_id"] in matches[a] and e["error_id"] in matches[b]]
            for scope, subset in (("high", [e for e in both if e["tier"] in HIGH_TIERS]), ("all", both)):
                r = stats.mcnemar_from_pairs([matches[a][e["error_id"]]["detected"] for e in subset],
                                             [matches[b][e["error_id"]]["detected"] for e in subset])
                comparisons.append({"a": a, "b": b, "scope": scope, **r})
    for scope in ("high", "all"):
        group = [c for c in comparisons if c["scope"] == scope]
        for c, p in zip(group, stats.holm([c["p"] for c in group])):
            c["p_holm"] = p

    dangerous = []
    for e in sorted(errors, key=lambda e: -e["score"]):
        if e["tier"] != "Very high":
            continue
        missed_by = [j for j in available if e["error_id"] in matches[j] and not matches[j][e["error_id"]]["detected"]]
        if missed_by:
            dangerous.append({**e, "missed_by": missed_by})

    complete = len(available) == len(judges) and all(per_judge[j]["outputs_judged"] == n_outputs for j in judges)
    status = "pending" if not available else ("complete" if complete else "partial")

    return {
        "metrics": {
            "study": study.id,
            "status": status, "generated": date.today().isoformat(), "judges_available": available,
            "n_items": len(items), "n_outputs": n_outputs, "n_errors": len(errors),
            "n_high_errors": sum(e["tier"] in HIGH_TIERS for e in errors),
            "judge_model": model,
            "matching_rule": study.matching_rule(**match_options),
            "prompt_hashes": study.prompt_hashes(), "per_judge": per_judge, "comparisons": comparisons,
            "most_dangerous_misses": dangerous[:15],
            "confirmatory_n_for_pm005": stats.n_for_halfwidth(0.8, 0.05),
        },
        "matches": matches,
        "flags": flags,
        "answer_key": errors,
    }


def write_results(res: dict, results_dir: Path, suffix: str = "") -> None:
    results_dir.mkdir(parents=True, exist_ok=True)
    for name in ("metrics", "matches", "flags"):
        (results_dir / f"{name}{suffix}.json").write_text(json.dumps(res[name], indent=1))
