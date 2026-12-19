"""The published clinical-notes results must not change.

Rebuilds metrics, matches and flags (primary and strict-spec matching) from the cached judge outputs and
compares them with the copies of the published files in tests/golden/clinical_notes_v1. Every refactor of
the toolkit has to keep this passing.
"""
import json
from pathlib import Path

import pytest

from jtj.metrics import compute_all
from jtj.mutate import DATA, load_cases

GOLDEN = Path(__file__).parent / "golden" / "clinical_notes_v1"
MODEL = "gemma-4-E2B-it-Q4_0"


def _drop_date(x):
    if isinstance(x, dict):
        x = dict(x)
        x.pop("generated", None)
    return x


@pytest.mark.parametrize("strict", [False, True], ids=["primary", "strict_spec"])
def test_published_results_unchanged(strict):
    res = compute_all(load_cases(), DATA / "judge_outputs", strict_spec_matching=strict, model=MODEL)
    suffix = "_strict" if strict else ""
    for name in ("metrics", "matches", "flags"):
        published = json.loads((GOLDEN / f"{name}{suffix}.json").read_text())
        rebuilt = json.loads(json.dumps(res[name]))  # same float and key handling as the written files
        assert _drop_date(rebuilt) == _drop_date(published), f"{name}{suffix}.json changed"
