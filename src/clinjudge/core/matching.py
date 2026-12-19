"""Deterministic matching of judge findings to planted errors. No LLM.

Text overlap uses rapidfuzz's partial ratio on normalised text: the shorter string is aligned inside the
longer one, so a judge quoting part of a changed sentence still counts. Each study decides *which* texts
to compare (its `finding_matches`); this module supplies the comparison and the bookkeeping.
"""
from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

from rapidfuzz import fuzz

THRESHOLD = 80
MIN_LEN = 4  # spans shorter than this are too ambiguous to match on (e.g. "a", "OD")


def norm(s: str) -> str:
    s = s.lower().replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    s = re.sub(r"[^\w\s'/.%-]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def overlaps(a: str, b: str, threshold: int = THRESHOLD) -> bool:
    a, b = norm(a), norm(b)
    if len(a) < MIN_LEN or len(b) < MIN_LEN:
        return False
    return fuzz.partial_ratio(a, b) >= threshold


@dataclass
class OutputMatch:
    detected: dict[str, int | None] = field(default_factory=dict)  # error_id -> finding index or None
    unmatched: list[int] = field(default_factory=list)  # finding indices matching no planted error
    type_agree: dict[str, bool] = field(default_factory=dict)


def match_output(findings: Sequence[Any], errors: Sequence[Any], matches: Callable[[Any, Any], bool]) -> OutputMatch:
    """Each planted error is detected if any finding matches it (the first such finding is recorded).

    A finding may match more than one planted error (e.g. adjacent changes). Type agreement is recorded
    but not required. Findings that match nothing are returned as unmatched: candidate false alarms, or
    real problems in the reference output, until a clinician adjudicates them.
    """
    res = OutputMatch()
    used: set[int] = set()
    for m in errors:
        hit = next((i for i, f in enumerate(findings) if matches(f, m)), None)
        res.detected[m.error_id] = hit
        if hit is not None:
            used.add(hit)
            res.type_agree[m.error_id] = findings[hit].type == m.type
    res.unmatched = [i for i in range(len(findings)) if i not in used]
    return res
