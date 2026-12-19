"""Matching rule for the lab-explanations study. Deterministic, no LLM.

Explanations are short (one paragraph), so a judge quoting a whole sentence would otherwise "find" any
error that sits in or next to it. The rule therefore compares a finding with the part of the text that
actually changed:

- Changed text: the words of `mutated_text` that differ from `original_text` (common leading and trailing
  words removed), widened by whole words on each side until it is at least 12 characters. For an
  inserted sentence this is the inserted sentence; for "well above" -> "slightly above" it is
  "is slightly above the".
- A replacement or insertion is detected if the finding's span overlaps the changed text (partial ratio
  >= 80, as in the core).
- An omission is detected if the finding's span or evidence overlaps the removed text, or the finding
  quotes nothing and names the omission's type ("the urgent next step is missing").
- Numbers and units: a finding also detects a replacement if its span contains a number or unit that the
  change introduced (for example a check that quotes only "5.7" for 7.1 -> 5.7, or "mg/dL" for
  mmol/L -> mg/dL). Fuzzy overlap cannot do this: such quotes are shorter than the core's minimum length.
- A finding that quotes nothing (a deterministic check that reports only a problem type) matches a
  replacement or insertion of the same type in the same explanation.
"""
from __future__ import annotations

import re

from ...core.matching import norm, overlaps
from .schema import Finding, LabError

MIN_CHANGED = 12
_NUMBER_OR_UNIT = re.compile(r"\d|/")


def introduced_tokens(m: LabError) -> set[str]:
    """Numbers and units present after the change but not before it."""
    before, after = set(norm(m.original_text).split()), set(norm(m.mutated_text).split())
    return {t.strip(".,;") for t in after - before if _NUMBER_OR_UNIT.search(t)} - {""}


def changed_text(m: LabError) -> str:
    """The words that differ between original_text and mutated_text, widened to at least MIN_CHANGED chars."""
    a, b = m.original_text.split(), m.mutated_text.split()
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    j = 0
    while j < min(len(a), len(b)) - i and a[len(a) - 1 - j] == b[len(b) - 1 - j]:
        j += 1
    lo, hi = i, len(b) - j  # changed words are b[lo:hi]
    if hi <= lo:  # pure deletion of words inside a replacement: point at the join
        lo, hi = max(0, lo - 1), min(len(b), lo + 1)
    while len(" ".join(b[lo:hi])) < MIN_CHANGED and (lo > 0 or hi < len(b)):
        lo, hi = max(0, lo - 1), min(len(b), hi + 1)
    return " ".join(b[lo:hi])


def finding_matches(f: Finding, m: LabError) -> bool:
    if m.is_omission:
        if any(overlaps(x, m.original_text) for x in (f.span, f.evidence) if x):
            return True
        return not f.span and f.type == m.type
    if f.span:
        if overlaps(f.span, changed_text(m)):
            return True
        return bool(introduced_tokens(m) & {t.strip(".,;") for t in norm(f.span).split()})
    return f.type == m.type
