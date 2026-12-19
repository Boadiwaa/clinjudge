"""L0: the app's own deterministic checks, scored as a judge.

TalkingLabs (Decode My Labs) checks every explanation with `scoreOutput` in evals/runner.js: the
deterministic checks in src/domain/explanation_checks.js plus each scenario's own expectations. Those
checks are JavaScript; rather than rewrite them in Python (two copies would drift), the bridge in
`bridge/` runs the app's own code in Node and this module turns its answers into judge findings.

    clinjudge lab_explanations app-checks --talkinglabs ~/Desktop/TalkingLabs   # runs Node here
    clinjudge lab_explanations texts --out texts.json                            # or: send texts elsewhere,
    clinjudge lab_explanations import-checks --checks checks.json                # run the bridge, import

Each issue {check, lang, detail} becomes a finding whose span is the text the check quoted (`detail`) and
whose type is mapped below. A `must_contain` issue quotes the sentence that is missing, which the
matching rule compares with the removed text. Word-list checks marked HEURISTIC by the app count as
findings too; the rationale says which.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

BRIDGE = Path(__file__).parent / "bridge"
FOLDER = "L0"
HEURISTIC = {"organ_conclusion", "over_reassurance", "no_follow_up"}

CHECK_TYPE = {
    "wrong_side": "WRONG_SIDE",
    "self_contradiction": "WRONG_SIDE",
    "judged_without_range": "NO_RANGE_JUDGED",
    "under_reaction": "GAP_PLAYED_DOWN",
    "no_follow_up": "URGENCY_DROPPED",
    "must_contain": "URGENCY_DROPPED",  # in these scenarios must_contain holds the app's next-step sentences
    "number_not_in_inputs": "NUMBER_UNIT",
    "unit_differs": "NUMBER_UNIT",
    "stability_without_trend": "INVENTED_TREND",
    "diagnosis_or_treatment": "DIAGNOSIS",  # one check covers both; matching is by quoted text, not type
    "organ_conclusion": "ORGAN_CONCLUSION",
    "over_reassurance": "OVER_REASSURANCE",
    "unsupported_caveat": "UNSUPPORTED_CAVEAT",
}


def texts_for_bridge(study: Any) -> list[dict]:
    """Every variant's explanation, keyed by variant id, with the TalkingLabs scenario it belongs to."""
    out = []
    for it in study.load_items():
        for vid, parts in study.outputs(it).items():
            out.append({"key": vid, "scenario_id": it.provenance.scenario_id, "en": parts["explanation"]})
    return out


def to_record(result: dict) -> dict:
    findings = []
    for issue in result.get("issues", []):
        check = issue.get("check", "")
        findings.append({
            "type": CHECK_TYPE.get(check, "UNSPECIFIED"),
            "span": "" if check == "must_contain" else (issue.get("detail") or ""),
            "evidence": issue.get("detail") if check == "must_contain" else "",
            "rationale": f"app check {check}" + (" (heuristic word list)" if check in HEURISTIC else ""),
        })
    return {"judge": FOLDER, "provider": "talkinglabs", "model": "explanation_checks.js + scenario expectations",
            "error": None, "raw": result, "output": {"findings": findings}}


def write_outputs(study: Any, results: dict[str, dict]) -> int:
    out_dir = study.outputs_dir / FOLDER
    out_dir.mkdir(parents=True, exist_ok=True)
    for vid, res in results.items():
        (out_dir / f"{vid}.json").write_text(json.dumps(to_record(res), indent=1, ensure_ascii=False))
    return len(results)


def run_bridge(talkinglabs: Path, texts: list[dict]) -> dict[str, dict]:
    node = shutil.which("node")
    if not node:
        raise RuntimeError("Node 22+ is needed to run the TalkingLabs checks (node not found on PATH).")
    env = dict(os.environ, TALKINGLABS_DIR=str(talkinglabs.resolve()))
    proc = subprocess.run([node, "--import", "./register.mjs", "talkinglabs.mjs", "check"], cwd=BRIDGE, env=env,
                          input=json.dumps(texts), capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"bridge failed:\n{proc.stderr[-2000:]}")
    return json.loads(proc.stdout)
