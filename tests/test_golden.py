"""The published clinical-notes results must not change.

Rebuilds metrics, matches and flags (primary and strict-spec matching) from the cached judge outputs and
compares them with the copies of the published v1.0 files in tests/golden/clinical_notes_v1. Every change to
the toolkit has to keep this passing.

The toolkit names a few fields generically (an "item" is a case, an "output" is a note) and adds the
study id; RENAMES maps the new names back before comparing. Nothing else may differ apart from the
`generated` date.
"""
import json
from pathlib import Path

import pytest

from clinjudge.core.metrics import compute_all
from clinjudge.core.registry import get

GOLDEN = Path(__file__).parent / "golden" / "clinical_notes_v1"
RENAMES = {"item_id": "case_id", "n_items": "n_cases", "n_outputs": "n_notes", "outputs_judged": "notes_judged",
           "clean_flags_per_output": "clean_flags_per_note"}
ADDED = {"study"}


def as_v1(x):
    """Rename the toolkit's generic keys back to v1.0 names, drop added keys and the date."""
    if isinstance(x, dict):
        return {RENAMES.get(k, k): as_v1(v) for k, v in x.items() if k not in ADDED | {"generated"}}
    if isinstance(x, list):
        return [as_v1(v) for v in x]
    return x


@pytest.mark.parametrize("strict", [False, True], ids=["primary", "strict_spec"])
def test_published_results_unchanged(strict):
    study = get("clinical_notes")
    res = compute_all(study, study.load_items(), model=study.default_model, strict_spec=strict)
    suffix = "_strict" if strict else ""
    for name in ("metrics", "matches", "flags"):
        published = json.loads((GOLDEN / f"{name}{suffix}.json").read_text())
        rebuilt = json.loads(json.dumps(res[name]))  # same float and key handling as the written files
        assert as_v1(rebuilt) == as_v1(published), f"{name}{suffix}.json changed"
