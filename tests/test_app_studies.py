"""Every page builds for every study with data, with no results and with synthetic full results, and the
study picker offers each study. (The clinical-notes pages are also covered in detail by test_app.py.)"""
import json

import pytest

from clinjudge.app import main
from clinjudge.app.data import AppData, load, studies_with_data
from clinjudge.app.main import PAGES
from clinjudge.core.metrics import compute_all
from test_app import make_ctx, without_results

STUDIES = ["clinical_notes", "lab_explanations"]
QUERIES = {"/explorer": [{}, {"mode": "explain"}, {"variant": "clean", "mode": "explain"}, {"tier": "High+"},
                         {"subtle": "subtle"}, {"mode": "explain", "error": "nope"}],
           "/rate": [{}, {"tab": "flags"}], "/protocol": [{}, {"section": "matching-rule"}]}


def test_both_studies_are_offered():
    have = studies_with_data()
    assert set(STUDIES) <= set(have)
    assert [s for s, _ in main.study_choices()] == have


def fake_full(study_id: str, tmp_path) -> AppData:
    d = load(study_id)
    for j in d.study.judges:
        out = tmp_path / j.id
        out.mkdir()
        for it in d.items:
            for v in it.variants:
                fs = [{"type": m.type, "span": m.mutated_text, "note_span": m.mutated_text, "severity": m.seeded_severity,
                       "likelihood": m.seeded_likelihood, "rationale": "test"} for i, m in enumerate(v.mutations) if i % 2 == 0]
                fs.append({"type": "UNSPECIFIED", "span": "stray flag text for testing", "note_span": "stray flag text"})
                (out / f"{v.variant_id}.json").write_text(json.dumps({"output": {"findings": fs}}))
    res = compute_all(d.study, d.items, tmp_path, n_boot=20)
    return AppData(study=d.study, items=d.items, outputs=d.outputs, summary=d.summary, metrics=res["metrics"],
                   matches=res["matches"], flags=res["flags"])


@pytest.mark.parametrize("study_id", STUDIES)
@pytest.mark.parametrize("route", list(PAGES))
def test_pages_build_for_every_study(study_id, route, tmp_path, monkeypatch):
    monkeypatch.setenv("RATER_CODE", "x")
    monkeypatch.setenv("RATINGS_DIR", str(tmp_path / "ratings"))
    for data in (without_results(load(study_id)), fake_full(study_id, tmp_path)):
        for narrow in (False, True):
            for q in QUERIES.get(route, [{}]):
                ctx = make_ctx(data, narrow=narrow, query=q)
                if route == "/rate":
                    ctx.state["rater"] = {"id": 1, "initials": "ZZ"}
                assert PAGES[route](ctx) is not None


def test_lab_explorer_highlights_the_evidence_rows():
    from clinjudge.app.pages import explorer

    d = without_results(load("lab_explanations"))
    ctx = make_ctx(d, query={"mode": "explain", "error": "lab_01_a_e1"})
    pane = explorer._source(ctx, d.item("lab_01"), {"reading"})
    assert "1 highlighted" in pane.content.controls[0].controls[1].value
