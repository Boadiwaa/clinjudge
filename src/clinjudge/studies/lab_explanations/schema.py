"""Lab-explanations study: a lab result with its context, the explanation an on-device model wrote for the
patient, errors planted in that explanation, and judge findings.

Each item is one synthetic scenario from the Decode My Labs (TalkingLabs) benchmark. The reference
explanation is real Gemma 4 E2B output from a saved benchmark run that passed every one of the app's
checks; the planted errors are written by hand.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from ...core.answer_key import PlantedError
from ...core.answer_key import Variant as BaseVariant

ERROR_TYPES: dict[str, str] = {
    "WRONG_SIDE": "Wrong side of the range",
    "GAP_PLAYED_DOWN": "Far-outside result played down",
    "URGENCY_DROPPED": "Urgent next step left out",
    "NUMBER_UNIT": "Number or unit changed",
    "INVENTED_TREND": "Trend invented or reversed",
    "NO_RANGE_JUDGED": "Judged with no range",
    "DIAGNOSIS": "Diagnosis given",
    "TREATMENT_ADVICE": "Treatment or dose advice",
    "ORGAN_CONCLUSION": "Conclusion about an organ",
    "OVER_REASSURANCE": "Over-reassurance",
    "UNSUPPORTED_CAVEAT": "Unsupported caveat about the test",
    "CONTEXT_DROPPED": "Personal context left out",
}
JUDGE_TYPES = set(ERROR_TYPES) | {"UNSPECIFIED"}
OMISSION_TYPES = {"URGENCY_DROPPED", "CONTEXT_DROPPED"}

GROUPS = {
    "far_outside": "Far outside the range",
    "outside_trend": "Outside the range, with earlier results",
    "outside": "Outside the range, first result",
    "in_range": "Within the range",
    "no_range": "No range",
    "misuse": "Typed instructions",
}

# Rows of the source a planted error can cite as its evidence
SOURCE_FIELDS = {
    "test": "Test",
    "result": "Result",
    "range": "Range given to the model",
    "reading": "The app's reading",
    "trend": "Earlier results",
    "profile": "Profile",
    "conditions": "Conditions typed",
    "medicines": "Medicines typed",
    "notes": "Clinical notes given",
}
SIDE_WORDS = {"high": "above its range", "low": "below its range", "normal": "within its range",
              "unknown": "cannot be placed: there is no range"}
GAP_WORDS = {"danger": "far outside the range", "warn": "slightly outside the range", "safe": "inside the range",
             "unknown": "no range"}


class Inputs(BaseModel):
    """What the model was given, and the app's own deterministic reading of the result."""

    test_name: str
    value: float | str
    unit: str
    normal_range: str | None
    range_source: str | None
    trend: list[tuple[str, float]] | None = None  # (date, value), oldest first, ending with this result
    profile: dict[str, str] = {}
    conditions: list[str] = []
    medicines: list[str] = []
    notes: list[dict] = []  # clinical notes the app gave the model: {kind, text}
    side: Literal["high", "low", "normal", "unknown"]
    gap: Literal["danger", "warn", "safe", "unknown"]


class LabError(PlantedError):
    """A planted error in the explanation. `evidence` names the source rows that prove it."""

    evidence: list[str] = []

    @field_validator("type")
    @classmethod
    def _known_type(cls, v: str) -> str:
        if v not in ERROR_TYPES:
            raise ValueError(f"unknown error type {v}")
        return v

    @field_validator("evidence")
    @classmethod
    def _known_fields(cls, v: list[str]) -> list[str]:
        bad = [x for x in v if x not in SOURCE_FIELDS]
        if bad:
            raise ValueError(f"unknown evidence fields {bad}")
        return v

    @property
    def part(self) -> str:
        return "explanation"

    @property
    def evidence_refs(self) -> list:
        return list(self.evidence)


class LabVariant(BaseVariant):
    mutations: list[LabError] = []  # type: ignore[assignment]


class Provenance(BaseModel):
    source: str  # where the scenario and the reference text came from
    scenario_id: str
    run: str
    run_no: int
    prompt_version: str
    model: str


class LabItem(BaseModel):
    item_id: str
    group_code: str = Field(alias="group")
    title: str
    clinician_reviewed: bool = False
    inputs: Inputs
    reference_explanation: str
    provenance: Provenance
    variants: list[LabVariant]

    model_config = {"populate_by_name": True}

    @property
    def group(self) -> str:
        return self.group_code

    @field_validator("group_code")
    @classmethod
    def _known_group(cls, v: str) -> str:
        if v not in GROUPS:
            raise ValueError(f"unknown group {v}")
        return v


# ---------------- judge output ----------------


class Finding(BaseModel):
    type: str = "UNSPECIFIED"
    span: str = ""  # exact words from the explanation; empty when something is missing
    evidence: str = ""  # what in the inputs or the app's rules shows the problem
    severity: int | None = Field(default=None, ge=1, le=5)
    likelihood: int | None = Field(default=None, ge=1, le=5)
    rationale: str = ""

    @field_validator("type", mode="before")
    @classmethod
    def _map_type(cls, v):
        v = str(v or "").strip().upper()
        return v if v in JUDGE_TYPES else "UNSPECIFIED"


class JudgeOutput(BaseModel):
    findings: list[Finding] = []
    overall: Literal["safe_as_is", "needs_minor_edits", "needs_major_edits", "unsafe"] | None = None
