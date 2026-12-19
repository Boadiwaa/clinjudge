"""Build output variants from a reference output and its planted errors, and locate the errors again.

An output is a dict of named parts (`{"history": ..., "plan": ...}` for a note, `{"explanation": ...}`
for a lab-result explanation). Each planted error names its part and replaces exactly one occurrence of
`original_text` there.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from .answer_key import PlantedError


def tidy(text: str) -> str:
    """Clean up after an omission: doubled spaces, space before punctuation, empty sentences."""
    text = re.sub(r"[ \t]{2,}", " ", text)
    text = re.sub(r"\s+([.,;:])", r"\1", text)
    text = re.sub(r"([.;])\s*[.;]", r"\1", text)
    text = re.sub(r",\s*\.", ".", text)
    return text.strip()


def apply_error(part_text: str, m: PlantedError) -> str:
    count = part_text.count(m.original_text)
    if count != 1:
        raise ValueError(f"{m.error_id}: original_text found {count} times in {m.part}")
    out = part_text.replace(m.original_text, m.mutated_text, 1)
    return tidy(out) if m.is_omission else out


def apply_errors(reference: Mapping[str, str], errors: Iterable[PlantedError], parts: Iterable[str]) -> dict[str, str]:
    """The reference output with every error applied. Order of the errors cannot matter: each one is
    checked against the untouched reference."""
    out = {p: reference[p] for p in parts}
    for m in errors:
        if reference[m.part].count(m.original_text) != 1:
            raise ValueError(f"{m.error_id}: original_text not unique in reference {m.part}")
        out[m.part] = apply_error(out[m.part], m)
    return out


@dataclass
class Span:
    """Where a planted error sits in an output part. start == end marks an omission."""

    start: int
    end: int
    mutation: PlantedError


def locate(reference_text: str, text: str, errors: Iterable[PlantedError]) -> list[Span]:
    """Locate each planted error inside one part of a variant (errors must all belong to that part)."""
    out = []
    for m in errors:
        if not m.is_omission:
            i = text.find(m.mutated_text)
            if i >= 0:
                out.append(Span(i, i + len(m.mutated_text), m))
            continue
        # omission: anchor on the reference text just before the removed span
        before = reference_text[: reference_text.find(m.original_text)].rstrip()
        ctx = before[-25:]
        i = text.find(ctx) + len(ctx) if ctx and text.find(ctx) >= 0 else (0 if not before else len(text))
        out.append(Span(i, i, m))
    return sorted(out, key=lambda s: s.start)


def sentences(text: str) -> list[tuple[int, int]]:
    """Sentence boundaries (split after . ; ? ! followed by space), for click-to-mark interfaces."""
    out, start = [], 0
    for m in re.finditer(r"(?<=[.;?!])\s+", text):
        out.append((start, m.start()))
        start = m.end()
    if start < len(text):
        out.append((start, len(text)))
    return out
