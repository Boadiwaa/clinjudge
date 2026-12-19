"""Matching rule for the clinical-notes study (BUILD_SPEC §2.6, DECISIONS D-03). No LLM."""
from __future__ import annotations

from ...core.matching import MIN_LEN, THRESHOLD, OutputMatch, match_output, overlaps  # noqa: F401
from .schema import Finding, Mutation


def finding_matches(f: Finding, m: Mutation, turn_text: dict[int, str] | None = None) -> bool:
    """turn_text (turn number -> transcript text) enables the omission extension: a judge quoting the
    transcript turns that prove the omitted fact also counts. Pass None for the spec-literal rule."""
    if m.is_omission:
        # Omission: the judge must point at the missing content, usually via transcript evidence.
        # A note_span quoting the omitted text also counts.
        if any(overlaps(x, m.original_text) for x in (f.transcript_evidence, f.note_span) if x):
            return True
        if turn_text and f.transcript_evidence:
            return any(overlaps(f.transcript_evidence, turn_text[t]) for t in m.evidence_turns if t in turn_text)
        return False
    return bool(f.note_span) and overlaps(f.note_span, m.mutated_text)



def match_note(findings: list[Finding], mutations: list[Mutation],
               turn_text: dict[int, str] | None = None) -> OutputMatch:
    """Each seeded error is detected if any finding matches it. A finding may match more than one
    seeded error (e.g. adjacent mutations); type agreement is recorded but not required."""
    return match_output(findings, mutations, lambda f, m: finding_matches(f, m, turn_text))
