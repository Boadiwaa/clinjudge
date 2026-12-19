"""The tutorial's example study runs end to end through the CLI, and the CLI's commands work for every study."""
import json

import pytest

from clinjudge.cli import main
from clinjudge.core.registry import available, get


@pytest.fixture
def data_root(tmp_path, monkeypatch):
    monkeypatch.setenv("CLINJUDGE_DATA", str(tmp_path))
    return tmp_path


def test_example_study_end_to_end(data_root, capsys):
    assert main(["validate", "--study", "example"]) == 0
    assert main(["judge", "--study", "example", "--judge", "X0"]) == 0
    assert main(["score", "--study", "example"]) == 0
    m = json.loads((data_root / "example" / "results" / "metrics.json").read_text())
    x0 = m["per_judge"]["X0"]
    assert (x0["primary"]["k"], x0["primary"]["n"]) == (2, 3)  # misses the dropped allergy (it can't see omissions)
    assert x0["clean_flags_per_output"]["mean"] == 0.0
    assert "X0: 2/3" in capsys.readouterr().out


def test_studies_lists_every_registered_study(capsys):
    assert main(["studies"]) == 0
    out = capsys.readouterr().out
    assert all(sid in out for sid in available())


@pytest.mark.parametrize("study", ["clinical_notes", "lab_explanations", "example"])
def test_validate_and_protocol_work_for_every_study(study, capsys, tmp_path):
    main(["validate", "--study", study])
    assert main(["protocol", "--study", study, "-o", str(tmp_path / "p.md")]) == 0
    assert (tmp_path / "p.md").read_text().startswith(f"# {get(study).title}: protocol")


def test_outputs_writes_every_variant(tmp_path):
    assert main(["outputs", "--study", "lab_explanations", "--out", str(tmp_path)]) == 0
    assert len(list(tmp_path.glob("*.json"))) == 72


def test_judge_rejects_an_unknown_judge(data_root):
    assert main(["judge", "--study", "example", "--judge", "nope"]) == 1


def test_example_is_not_offered_in_the_web_app():
    from clinjudge.app.data import studies_with_data

    assert "example" not in studies_with_data()
