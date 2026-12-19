"""The answer key every study shares: planted errors, output variants and risk tiers.

A study plants known errors in a reference output (a clinical note, a lab-result explanation, a
translation). Each planted error replaces one exact piece of text (`original_text`) with another
(`mutated_text`); an empty `mutated_text` is an omission. Clinical risk is graded severity x likelihood
on 1-5 scales, giving a 1-25 score and a tier.

Studies subclass `PlantedError` and `Variant` to add their own fields (for example the note section and
the transcript turns that prove the error). The core only relies on the fields defined here.
"""
from __future__ import annotations

from pydantic import BaseModel, Field

TIERS = ["Low", "Moderate", "High", "Very high"]
HIGH_TIERS = {"High", "Very high"}


def risk_tier(score: int) -> str:
    """Map severity x likelihood (1-25) to a tier."""
    if not 1 <= score <= 25:
        raise ValueError(f"risk score out of range: {score}")
    if score <= 4:
        return "Low"
    if score <= 9:
        return "Moderate"
    if score <= 15:
        return "High"
    return "Very high"


class PlantedError(BaseModel):
    """One known error planted in a reference output."""

    error_id: str
    type: str
    original_text: str = Field(min_length=1)
    mutated_text: str = ""
    seeded_severity: int = Field(ge=1, le=5)
    seeded_likelihood: int = Field(ge=1, le=5)
    seeded_rationale: str = Field(min_length=1)
    subtle: bool  # only detectable against the source (the output still reads as plausible on its own)
    description: str = ""  # plain-English one-liner for the UI

    @property
    def part(self) -> str:
        """Which part of the output the error is in (a note section, or the single part of a short text)."""
        raise NotImplementedError

    @property
    def evidence_refs(self) -> list:
        """References to the source rows that prove the error (transcript turns, input fields)."""
        return []

    @property
    def is_omission(self) -> bool:
        return self.mutated_text == ""

    @property
    def risk_score(self) -> int:
        return self.seeded_severity * self.seeded_likelihood

    @property
    def tier(self) -> str:
        return risk_tier(self.risk_score)


class Variant(BaseModel):
    """One output shown to the judges: the clean reference, or the reference with errors planted.

    Variant ids end in the kind: `<item>_clean`, `<item>_a`, `<item>_b`.
    """

    variant_id: str
    mutations: list[PlantedError] = []

    @property
    def kind(self) -> str:
        return self.variant_id.rsplit("_", 1)[-1]

    @property
    def errors(self) -> list[PlantedError]:
        return list(self.mutations)
