"""The clinical-notes study (Judge the Judge v1.0): AI-style notes written from synthetic UK consultation
transcripts, with errors planted in them, read by three LLM judge designs.

Case files, prompts and matching are unchanged from v1.0; tests/test_golden.py checks that the published
results still come out of this code exactly.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ...core.study import JudgeSpec, SourceRow, Study, StudyText, Taxonomy
from . import judges as J
from . import protocol
from .match import finding_matches
from .schema import ERROR_TYPES, SECTION_LABELS, SECTIONS, SETTING_LABELS, Case, Finding, Mutation
from .validate import dataset_targets, validate_dataset

PLAIN_TYPE = {  # plain-English titles for the Explorer side panel
    "OMIT_SAFETY": "Safety-critical fact left out",
    "OMIT_OTHER": "Detail left out",
    "HALLUC": "Something recorded that never happened",
    "NEGATION": "Yes recorded as no (or no as yes)",
    "LATERALITY": "Wrong side or site",
    "DOSE_UNIT": "Wrong dose, unit or frequency",
    "ATTRIBUTION": "Someone else's information recorded as the patient's",
    "TEMPORAL": "Wrong timing",
    "CORRECTION_LOST": "Kept the figure the speaker corrected",
    "PLAN_CHANGE": "Plan changed from what was agreed",
    "DRUG_NAME": "A different, similar-sounding drug recorded",
}


class ClinicalNotesStudy(Study):
    id = "clinical_notes"
    title = "Clinical notes from consultations"
    taxonomy = Taxonomy(labels=ERROR_TYPES, plain=PLAIN_TYPE, examples=protocol.TYPE_EXAMPLES)
    parts = [(s, SECTION_LABELS[s]) for s in SECTIONS]
    groups = SETTING_LABELS
    judges = [
        JudgeSpec("J0", "J0 Naive",
                  description="Asked to find errors, with an output format but no taxonomy or rubric."),
        JudgeSpec("J1", "J1 Rubric", description="Error taxonomy, severity and likelihood scales, exact quotes."),
        JudgeSpec("J2", "J2 Claim-check", description="Extract atomic claims and transcript facts, then verify each."),
    ]
    comparisons = [("J2", "J0"), ("J1", "J0")]
    finding_model = Finding
    default_model = "gemma-4-E2B-it-Q4_0"
    default_item = "case_07"  # the ED ankle case shown in the original mockups
    overall_options = [("safe_as_is", "Safe to file as is"), ("needs_minor_edits", "Needs minor edits"),
                       ("needs_major_edits", "Needs major edits"), ("unsafe", "Unsafe")]
    text = StudyText(
        item_noun="case", output_noun="note", source_title="Transcript", ref_noun="turn", group_noun="Setting",
        eyebrow="Independent pilot study · synthetic UK consultations",
        headline="Who checks the checker?",
        intro=("Safety claims for AI scribes rest on automated judges that find errors in clinical notes. "
               "I planted {n_errors} known errors in {n_outputs} AI-style notes and measured how many each of three "
               "LLM judge designs caught, and how badly the misses would matter."),
        steps=(("Write consultations", "Transcript + clean reference note, UK practice."),
               ("Plant errors", "Omissions, negation flips, wrong side, dose slips."),
               ("Run three judges", "Naive, rubric and claim-by-claim checking."),
               ("Score against the key", "Then clinicians rate blind to validate.")),
        footer="Synthetic data only. Independent study. Not a medical device.",
        rater_role_hint="Professional role (e.g. GP, ED registrar)",
        rater_intro=("You'll see consultation transcripts and the notes written from them, without the answer key or "
                     "any judge output. Please rate independently and don't discuss notes with other raters."),
        output_badge="AI-style note",
    )

    # ---------------------------------------------------------------- data

    @property
    def cases_dir(self) -> Path:
        return self.data_dir / "cases"

    def load_items(self) -> list[Case]:
        return [Case.model_validate_json(p.read_text()) for p in sorted(self.cases_dir.glob("case_*.json"))]

    def reference(self, item: Case) -> dict[str, str]:
        return {s: item.reference_note.section(s) for s in SECTIONS}

    def source_rows(self, item: Case) -> list[SourceRow]:
        return [SourceRow(t.turn, t.speaker, t.text) for t in item.transcript]

    def validate(self, items: list[Case]) -> list[str]:
        problems, counts = validate_dataset(items)
        return problems + [f"target not met: {t}" for t in dataset_targets(items, counts)]

    # ---------------------------------------------------------------- judging

    def finding_matches(self, finding: Any, error: Any, item: Any, strict_spec: bool = False, **_: Any) -> bool:
        turn_text = None if strict_spec else {t.turn: t.text for t in item.transcript}
        return finding_matches(finding, error, turn_text)

    def matching_rule(self, strict_spec: bool = False, **_: Any) -> str:
        return "spec_literal" if strict_spec else "spec_plus_evidence_turns"

    def prompt_hashes(self) -> dict[str, str]:
        return J.prompt_hashes()

    def judge_prompts(self) -> dict[str, list[tuple[str, str]]]:
        return protocol.judge_prompts()

    def run_judge(self, judge: str, llm: Any, item: Case, variant_id: str, output: dict[str, str]) -> dict:
        return J.run_judge(judge, llm, item, output)

    # ---------------------------------------------------------------- reporting

    def protocol_sections(self, items: list[Case]) -> list[tuple[str, str]]:
        return protocol.sections(items)

    def protocol_version(self) -> tuple[str, str]:
        return protocol.VERSION, protocol.DATE

    def error_table(self, items: list[Case]) -> str:
        """Every planted error, for clinical review (`clinjudge validate --table`)."""
        lines = []
        for c in items:
            for v in c.variants:
                for m in v.mutations:
                    lines.append(f"{m.error_id:<16}{m.type:<16}S{m.seeded_severity}xL{m.seeded_likelihood}="
                                 f"{m.risk_score:<3}{m.tier:<10}{m.original_text!r} -> {m.mutated_text!r}\n"
                                 f"{'':<16}{m.seeded_rationale}")
        return "\n".join(lines)

    def write_notes(self, items: list[Case], out_dir: Path) -> int:
        """Write every note variant as JSON (for reading outside the toolkit)."""
        out_dir.mkdir(parents=True, exist_ok=True)
        n = 0
        for c in items:
            for vid, sections in self.outputs(c).items():
                (out_dir / f"{vid}.json").write_text(
                    json.dumps({"variant_id": vid, "case_id": c.case_id, "sections": sections}, indent=2))
                n += 1
        return n


def note_to_text(sections: dict[str, str]) -> str:
    return "\n\n".join(f"{SECTION_LABELS[s].upper()}\n{sections[s]}" for s in SECTIONS)


STUDY = ClinicalNotesStudy()
__all__ = ["STUDY", "ClinicalNotesStudy", "Mutation", "note_to_text"]
