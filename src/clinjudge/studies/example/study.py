"""Example study: one-line medicine summaries written from what a patient said.

The smallest complete study (about 100 lines), used by the tutorial in docs/add-a-study.md. The source is
one sentence a patient said; the output is a one-line summary of their medicines and allergies. Errors
are planted in the summary, and one deterministic judge (X0) flags any number or drug name in the summary
that the patient never said. Its data ship inside the package, so it works straight after `pip install`.

    clinjudge validate --study example
    clinjudge judge --study example --judge X0
    clinjudge score --study example
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from ...core import paths
from ...core.answer_key import PlantedError
from ...core.answer_key import Variant as BaseVariant
from ...core.matching import overlaps
from ...core.study import JudgeSpec, SourceRow, Study, StudyText, Taxonomy

TYPES = {"DOSE": "Dose changed", "DRUG": "Different drug", "ALLERGY_DROPPED": "Allergy left out"}


# 1. The answer key: a planted error, and an item (source + reference output + variants)
class Error(PlantedError):
    @property
    def part(self) -> str:
        return "summary"

    @property
    def evidence_refs(self) -> list:
        return ["said"]


class ExampleVariant(BaseVariant):
    mutations: list[Error] = []  # type: ignore[assignment]


class Item(BaseModel):
    item_id: str
    title: str
    said: str  # the source: what the patient said
    summary: str  # the reference output
    clinician_reviewed: bool = False
    variants: list[ExampleVariant]

    @property
    def group(self) -> str:
        return "all"


# 2. What a judge returns
class Finding(BaseModel):
    type: str = "UNSPECIFIED"
    span: str = ""
    severity: int | None = Field(default=None, ge=1, le=5)
    likelihood: int | None = Field(default=None, ge=1, le=5)
    rationale: str = ""


# 3. A deterministic judge: words in the summary with a digit, or ending in a drug suffix, never said
DRUGISH = re.compile(r"\b(\w+(?:pril|olol|statin|formin|cillin|azole)|\d+(?:\.\d+)?\s*(?:mg|g|ml))\b", re.I)


def numbers_and_drugs_check(item: Item, summary: str) -> list[dict]:
    said = item.said.lower()
    return [{"type": "DOSE" if m.group(1)[0].isdigit() else "DRUG", "span": m.group(1),
             "rationale": "not in what the patient said"}
            for m in DRUGISH.finditer(summary) if m.group(1).lower() not in said]


# 4. The study
class ExampleStudy(Study):
    id = "example"
    title = "Example: medicine summaries"
    taxonomy = Taxonomy(labels=TYPES)
    parts = [("summary", "Summary")]
    groups = {"all": "All"}
    judges = [JudgeSpec("X0", "X0 Words check", kind="deterministic", model_specific=False,
                        description="Flags numbers and drug names the patient never said.")]
    finding_model = Finding
    show_in_app = False
    text = StudyText(item_noun="example", output_noun="summary", source_title="What the patient said",
                     eyebrow="Toolkit example", headline="A study in a hundred lines",
                     intro="{n_errors} errors planted in {n_outputs} one-line medicine summaries.",
                     steps=(("Write", "A sentence and a summary."), ("Plant", "Change a dose, swap a drug."),
                            ("Judge", "A rule that flags unsaid words."), ("Score", "Against the key.")))

    @property
    def data_dir(self) -> Path:
        return Path(__file__).parent / "data"  # items ship with the package

    @property
    def outputs_dir(self) -> Path:
        return paths.data_root() / self.id / "judge_outputs"  # outputs and results go to the data root

    @property
    def results_dir(self) -> Path:
        return paths.data_root() / self.id / "results"

    def load_items(self) -> list[Item]:
        return [Item.model_validate(d) for d in json.loads((self.data_dir / "items.json").read_text())]

    def reference(self, item: Item) -> dict[str, str]:
        return {"summary": item.summary}

    def source_rows(self, item: Item) -> list[SourceRow]:
        return [SourceRow("said", "Patient", item.said)]

    def finding_matches(self, finding: Any, error: Any, item: Any, **_: Any) -> bool:
        if error.is_omission:
            return not finding.span and finding.type == error.type
        return bool(finding.span) and overlaps(finding.span, error.mutated_text, threshold=70)

    def run_judge(self, judge: str, llm: Any, item: Item, variant_id: str, output: dict[str, str]) -> dict:
        findings = numbers_and_drugs_check(item, output["summary"])
        return {"judge": judge, "error": None, "output": {"findings": findings}}


STUDY = ExampleStudy()
