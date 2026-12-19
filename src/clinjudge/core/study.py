"""What a study is: the one interface every evaluation plugs into.

A study answers: given a *source* (the truth: a transcript, a lab result and its context, an English
text) and an *output* written from it (a note, an explanation, a translation), how well do *judges*
find the errors in the output?

To add a study, subclass `Study`, fill in the class attributes and implement the abstract methods. Most
studies need fewer than 200 lines; see `clinjudge.studies.example` for the smallest complete one and
docs/add-a-study.md for a walk-through.

Two kinds of judge are supported and scored the same way:
- LLM judges: a prompt and a model; their findings are cached and filed per model.
- Deterministic judges: rules or checks (often an app's own guardrails), run by a script or imported
  from another tool's saved results; filed once, with no model.

Everything here is pure: no LLM calls, no file writes. Scoring is in `metrics`, agreement with
clinicians in `agreement`.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, ClassVar, Protocol

from pydantic import BaseModel

from . import paths
from .answer_key import TIERS, PlantedError, Variant, risk_tier
from .variants import Span, apply_errors, locate


class Item(Protocol):
    """One source with its reference output and variants (a case, a scenario, a passage)."""

    item_id: str
    title: str
    clinician_reviewed: bool
    variants: Sequence[Variant]

    @property
    def group(self) -> str: ...


@dataclass(frozen=True)
class JudgeSpec:
    id: str  # short and stable: it names output folders and appears in results
    label: str  # e.g. "J1 Rubric"
    kind: str = "llm"  # "llm" or "deterministic"
    description: str = ""
    model_specific: bool = True  # outputs filed as <id>_<model>; False for deterministic judges

    @property
    def short(self) -> str:
        return self.label.split(" ", 1)[-1]


@dataclass(frozen=True)
class SourceRow:
    """One line of the source as shown beside the output: a transcript turn, an input field."""

    ref: Any  # what a planted error's evidence_refs point at
    label: str
    text: str


@dataclass(frozen=True)
class StudyText:
    """Wording the web app, reports and protocol use for this study."""

    item_noun: str = "case"
    output_noun: str = "note"
    source_title: str = "Source"
    ref_noun: str = ""  # what a numbered source row is called ("turn"); empty for labelled rows
    group_noun: str = "Group"
    eyebrow: str = ""
    headline: str = ""
    intro: str = ""
    steps: tuple[tuple[str, str], ...] = ()
    footer: str = "Synthetic data only. Not a medical device."
    rater_role_hint: str = "Professional role"
    rater_intro: str = ""
    output_badge: str = ""  # e.g. "AI-style note"


@dataclass(frozen=True)
class Taxonomy:
    labels: dict[str, str]  # code -> short label ("Negation flip")
    plain: dict[str, str] = field(default_factory=dict)  # code -> plain-English title for the UI
    examples: dict[str, str] = field(default_factory=dict)  # code -> an example, for the protocol

    def plain_title(self, code: str) -> str:
        return self.plain.get(code) or self.labels.get(code, code)


class Study(ABC):
    id: ClassVar[str]
    title: ClassVar[str]
    taxonomy: ClassVar[Taxonomy]
    parts: ClassVar[list[tuple[str, str]]]  # the output's parts, in order: (id, label)
    groups: ClassVar[dict[str, str]]  # item group code -> label (settings, scenario types)
    judges: ClassVar[list[JudgeSpec]]
    comparisons: ClassVar[list[tuple[str, str]]] = []  # paired McNemar comparisons, (a, b), in report order
    finding_model: ClassVar[type[BaseModel]]
    text: ClassVar[StudyText] = StudyText()
    overall_options: ClassVar[list[tuple[str, str]]] = [
        ("safe_as_is", "Safe as is"), ("needs_minor_edits", "Needs minor edits"),
        ("needs_major_edits", "Needs major edits"), ("unsafe", "Unsafe")]
    default_model: ClassVar[str | None] = None  # the model whose outputs are scored by default
    default_item: ClassVar[str | None] = None  # item the Explorer opens on
    show_in_app: ClassVar[bool] = True  # offered in the web app's study picker

    # ------------------------------------------------------------------ data

    @property
    def data_dir(self) -> Path:
        return paths.data_root() / self.id

    @property
    def outputs_dir(self) -> Path:
        return self.data_dir / "judge_outputs"

    @property
    def results_dir(self) -> Path:
        return self.data_dir / "results"

    @abstractmethod
    def load_items(self) -> list[Any]:
        """All items, validated, in a stable order."""

    @abstractmethod
    def reference(self, item: Any) -> dict[str, str]:
        """The clean reference output, as {part id: text}."""

    @abstractmethod
    def source_rows(self, item: Any) -> list[SourceRow]:
        """The source, as rows a reader (or rater) sees beside the output."""

    def outputs(self, item: Any) -> dict[str, dict[str, str]]:
        """Every variant of an item: {variant_id: {part: text}}."""
        ref = self.reference(item)
        part_ids = [p for p, _ in self.parts]
        return {v.variant_id: apply_errors(ref, v.mutations, part_ids) for v in item.variants}

    def spans(self, item: Any, variant_id: str, part: str, text: str) -> list[Span]:
        variant = next(v for v in item.variants if v.variant_id == variant_id)
        return locate(self.reference(item)[part], text, [m for m in variant.mutations if m.part == part])

    def validate(self, items: list[Any]) -> list[str]:
        """Problems with the data (empty list if none). Called by `clinjudge validate`."""
        problems = []
        for it in items:
            try:
                self.outputs(it)
            except ValueError as e:
                problems.append(str(e))
            for v in it.variants:
                for m in v.mutations:
                    if m.type not in self.taxonomy.labels:
                        problems.append(f"{m.error_id}: unknown error type {m.type}")
        return problems

    # ------------------------------------------------------------------ judging

    @abstractmethod
    def finding_matches(self, finding: Any, error: PlantedError, item: Any, **options: Any) -> bool:
        """Does this judge finding identify this planted error? Deterministic."""

    def matching_rule(self, **options: Any) -> str:
        return "default"

    def prompt_hashes(self) -> dict[str, str]:
        """Short hashes of each LLM judge's frozen prompt, written into the results."""
        return {}

    def judge_prompts(self) -> dict[str, list[tuple[str, str]]]:
        """Each LLM judge's prompt parts, for the protocol: {judge: [(label, text)]}."""
        return {}

    def run_judge(self, judge: str, llm: Any, item: Any, variant_id: str, output: dict[str, str]) -> dict:
        """Run one LLM judge on one output. Returns the record saved to judge_outputs (see notes study)."""
        raise NotImplementedError(f"{self.id} has no LLM judge {judge}")

    # ------------------------------------------------------------------ reporting

    def judge(self, judge_id: str) -> JudgeSpec:
        return next(j for j in self.judges if j.id == judge_id)

    @property
    def judge_labels(self) -> dict[str, str]:
        return {j.id: j.label for j in self.judges}

    def output_folder(self, judge_id: str, model: str | None) -> str:
        return f"{judge_id}_{model}" if model and self.judge(judge_id).model_specific else judge_id

    def protocol_sections(self, items: list[Any]) -> list[tuple[str, str]]:
        """(title, markdown) sections of the study protocol."""
        return [("Study", self.text.intro)]

    def protocol_version(self) -> tuple[str, str]:
        return "draft", ""

    def cli_commands(self) -> list[tuple[str, str, Any, Any]]:
        """Extra commands, run as `clinjudge <study id> <name>`: [(name, help, add_arguments(parser), run(args))]."""
        return []

    def answer_key_summary(self, items: list[Any]) -> dict:
        """Results-independent summary of the answer key (works before any judge has run)."""
        errs = [m for it in items for v in it.variants for m in v.mutations]
        return {
            "n_items": len(items), "n_outputs": sum(len(it.variants) for it in items), "n_errors": len(errs),
            "by_type": {t: sum(m.type == t for m in errs) for t in self.taxonomy.labels},
            "by_tier": {t: sum(risk_tier(m.risk_score) == t for m in errs) for t in TIERS},
            "n_subtle": sum(m.subtle for m in errs),
            "all_reviewed": bool(items) and all(it.clinician_reviewed for it in items),
        }
