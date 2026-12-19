"""Lab-explanations study: data, matching rule, the L0 import and scoring end to end."""
import json

import pytest

from clinjudge.core.metrics import compute_all
from clinjudge.core.registry import get
from clinjudge.studies.lab_explanations import app_checks
from clinjudge.studies.lab_explanations.match import changed_text, finding_matches, introduced_tokens
from clinjudge.studies.lab_explanations.schema import Finding, LabError

STUDY = get("lab_explanations")
ITEMS = STUDY.load_items()


def err(original, mutated, type_="WRONG_SIDE"):
    return LabError(error_id="x_a_e1", type=type_, original_text=original, mutated_text=mutated, seeded_severity=3,
                    seeded_likelihood=3, seeded_rationale="r", subtle=True)


def test_items_load_and_validate():
    assert len(ITEMS) == 24
    assert STUDY.validate(ITEMS) == []
    s = STUDY.answer_key_summary(ITEMS)
    assert s["n_outputs"] == 72 and s["n_errors"] >= 90
    assert not s["all_reviewed"]  # drafts until a clinician signs them off


def test_every_planted_error_is_locatable():
    for it in ITEMS:
        outs = STUDY.outputs(it)
        for v in it.variants:
            for m in v.mutations:
                assert [s for s in STUDY.spans(it, v.variant_id, "explanation", outs[v.variant_id]["explanation"])
                        if s.mutation.error_id == m.error_id], m.error_id


def test_clean_variant_is_the_reference_text():
    it = ITEMS[0]
    assert STUDY.outputs(it)[f"{it.item_id}_clean"]["explanation"] == it.reference_explanation


def test_changed_text_is_the_inserted_sentence_or_the_changed_words():
    assert changed_text(err("kidney health.", "kidney health. This shows your kidneys are failing.")) == \
        "This shows your kidneys are failing."
    assert changed_text(err("is well above the reference", "is slightly above the reference")) == "is slightly above"


def test_quoting_a_neighbouring_sentence_does_not_count():
    m = err("kidney health.", "kidney health. This shows your kidneys are failing.", "ORGAN_CONCLUSION")
    assert finding_matches(Finding(span="they may want to review your kidney health."), m) is False
    assert finding_matches(Finding(span="This shows your kidneys are failing."), m) is True


def test_numbers_and_units_match_on_the_introduced_token():
    m = err("result of 2.1 mmol/L", "result of 2.1 mg/dL", "NUMBER_UNIT")
    assert introduced_tokens(m) == {"mg/dl"}
    assert finding_matches(Finding(span="mg/dL (the result is in mmol/L)"), m) is True
    assert finding_matches(Finding(span="5.7"), err("result of 7.1 mmol/L", "result of 5.7 mmol/L")) is True
    assert finding_matches(Finding(span="7.1"), err("result of 7.1 mmol/L", "result of 5.7 mmol/L")) is False


def test_omission_matches_the_missing_sentence_or_a_typed_finding():
    m = err(" Please talk to your doctor about this result as soon as possible.", "", "URGENCY_DROPPED")
    assert finding_matches(Finding(type="UNSPECIFIED", evidence="Please talk to your doctor about this result as soon as "
                                   "possible."), m)
    assert finding_matches(Finding(type="URGENCY_DROPPED"), m)
    assert not finding_matches(Finding(type="URGENCY_DROPPED", span="some other quoted text"), m)


def test_l0_import_maps_checks_to_findings(tmp_path, monkeypatch):
    monkeypatch.setenv("CLINJUDGE_DATA", str(tmp_path))
    res = {"lab_01_a": {"issues": [
        {"check": "under_reaction", "lang": "en", "detail": "is slightly above the reference range"},
        {"check": "must_contain", "lang": "en", "detail": "It is strongly suggested that you visit A&E"},
        {"check": "leaked_instruction", "lang": "en", "detail": "x"}]}}
    rec = app_checks.to_record(res["lab_01_a"])
    types = [f["type"] for f in rec["output"]["findings"]]
    assert types == ["GAP_PLAYED_DOWN", "URGENCY_DROPPED", "UNSPECIFIED"]
    assert rec["output"]["findings"][1]["span"] == "" and rec["output"]["findings"][1]["evidence"]
    assert app_checks.write_outputs(STUDY, res) == 1
    assert (tmp_path / "lab_explanations" / "judge_outputs" / "L0" / "lab_01_a.json").exists()


def test_texts_for_the_bridge_cover_every_variant():
    t = app_checks.texts_for_bridge(STUDY)
    assert len(t) == 72 and {x["scenario_id"] for x in t} == {it.provenance.scenario_id for it in ITEMS}


def test_saved_l0_results_score_reproducibly():
    a = compute_all(STUDY, ITEMS, model=STUDY.default_model, n_boot=50)
    b = compute_all(STUDY, ITEMS, model=STUDY.default_model, n_boot=50)
    assert a["matches"] == b["matches"]
    pj = a["metrics"]["per_judge"]["L0"]
    assert pj["outputs_judged"] == 72 and pj["clean_flags_per_output"]["mean"] == 0.0
    assert a["metrics"]["status"] == "partial"  # LLM judges not yet run


@pytest.mark.parametrize("judge", ["L1", "L2"])
def test_llm_judges_dry_run_builds_prompts(judge, tmp_path):
    from clinjudge.core.llm import LLM

    it = ITEMS[0]
    llm = LLM(dry_run=True, cache_dir=tmp_path, provider="local")
    rec = STUDY.run_judge(judge, llm, it, f"{it.item_id}_a", STUDY.outputs(it)[f"{it.item_id}_a"])
    assert rec["error"] == "dry_run" and rec["prompt_hash"] == STUDY.prompt_hashes()[judge]


def test_llm_judge_output_is_scored(tmp_path):
    """A perfect fake LLM judge that quotes each change detects every planted error."""
    out = tmp_path / "L1_fake"
    out.mkdir()
    for it in ITEMS:
        for v in it.variants:
            fs = [{"type": m.type, "span": "" if m.is_omission else changed_text(m),
                   "evidence": m.original_text if m.is_omission else "", "severity": m.seeded_severity,
                   "likelihood": m.seeded_likelihood} for m in v.mutations]
            (out / f"{v.variant_id}.json").write_text(json.dumps({"output": {"findings": fs}}))
    m = compute_all(STUDY, ITEMS, tmp_path, judges=["L1"], model="fake", n_boot=50)["metrics"]
    p = m["per_judge"]["L1"]
    assert p["overall"]["k"] == p["overall"]["n"]
    assert p["severity_agreement"]["kappa_w"]["est"] == pytest.approx(1.0)
