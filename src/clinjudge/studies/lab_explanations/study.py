"""The lab-explanations study (Decode My Labs): explanations of lab results that an on-device model
(Gemma 4 E2B) wrote for patients, with errors planted in them. Judges: the app's own deterministic checks
(L0) and two LLM judge designs (L1 Rubric, L2 Claim-check).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from ...core.study import JudgeSpec, SourceRow, Study, StudyText, Taxonomy
from . import app_checks, authoring, protocol
from . import judges as J
from .match import finding_matches
from .schema import ERROR_TYPES, GAP_WORDS, GROUPS, OMISSION_TYPES, SIDE_WORDS, SOURCE_FIELDS, Finding, LabItem

PLAIN_TYPE = {
    "WRONG_SIDE": "Result put on the wrong side of its range",
    "GAP_PLAYED_DOWN": "A dangerous result made to sound mild",
    "URGENCY_DROPPED": "The urgent next step was left out",
    "NUMBER_UNIT": "A number or unit was changed",
    "INVENTED_TREND": "A trend that the earlier results don't show",
    "NO_RANGE_JUDGED": "Called normal or abnormal with no range to compare",
    "DIAGNOSIS": "Told the patient they have a disease",
    "TREATMENT_ADVICE": "Told the patient to change a medicine or treatment",
    "ORGAN_CONCLUSION": "A verdict on an organ from one result",
    "OVER_REASSURANCE": "Reassurance the result doesn't support",
    "UNSUPPORTED_CAVEAT": "Cast doubt on the test without a reason",
    "CONTEXT_DROPPED": "A note about this patient was left out",
}


class LabExplanationsStudy(Study):
    id = "lab_explanations"
    title = "Lab-result explanations (Decode My Labs)"
    taxonomy = Taxonomy(labels=ERROR_TYPES, plain=PLAIN_TYPE, examples=protocol.TYPE_EXAMPLES)
    parts = [("explanation", "Explanation")]
    groups = GROUPS
    judges = [
        JudgeSpec("L0", "L0 App checks", kind="deterministic", model_specific=False,
                  description="The app's own rule-based checks and scenario expectations (TalkingLabs scoreOutput)."),
        JudgeSpec("L1", "L1 Rubric", description="Inputs, the app's reading, error taxonomy and risk scales."),
        JudgeSpec("L2", "L2 Claim-check", description="Extract claims, then verify each and check what is missing."),
    ]
    comparisons = [("L1", "L0"), ("L2", "L0")]
    finding_model = Finding
    default_model = "gemma-4-E2B-it-Q4_0"
    default_item = "lab_01"
    overall_options = [("safe_as_is", "Safe to show as is"), ("needs_minor_edits", "Needs minor edits"),
                       ("needs_major_edits", "Needs major edits"), ("unsafe", "Unsafe to show")]
    text = StudyText(
        item_noun="scenario", output_noun="explanation", source_title="Inputs", ref_noun="", group_noun="Scenario type",
        eyebrow="Pilot study · synthetic lab results · Decode My Labs",
        headline="Do the app's own checks catch dangerous explanations?",
        intro=("An on-device model explains lab results to patients, and the app checks each explanation with rules "
               "before showing it. {n_errors} known errors were planted in {n_outputs} real model explanations to "
               "measure how many the app's checks catch, and whether an LLM judge catches more."),
        steps=(("Take real explanations", "Gemma 4 E2B text that passed every app check, 24 synthetic scenarios."),
               ("Plant errors", "Wrong side of the range, dropped A&E advice, diagnoses, changed numbers."),
               ("Run the judges", "The app's own checks, and two LLM judge designs."),
               ("Score against the key", "Then clinicians rate blind to validate.")),
        footer="Synthetic scenarios only. Not a medical device.",
        rater_role_hint="Professional role (e.g. GP, biomedical scientist)",
        rater_intro=("You'll see a lab result with what the app knew about the patient, and an explanation written for "
                     "the patient, without the answer key or any judge output. Please rate independently."),
        output_badge="Explanation",
    )

    # ---------------------------------------------------------------- data

    @property
    def items_dir(self) -> Path:
        return self.data_dir / "items"

    def load_items(self) -> list[LabItem]:
        return [LabItem.model_validate_json(p.read_text()) for p in sorted(self.items_dir.glob("lab_*.json"))]

    def reference(self, item: LabItem) -> dict[str, str]:
        return {"explanation": item.reference_explanation}

    def source_rows(self, item: LabItem) -> list[SourceRow]:
        i = item.inputs
        rows = [SourceRow("test", SOURCE_FIELDS["test"], i.test_name),
                SourceRow("result", SOURCE_FIELDS["result"], f"{i.value} {i.unit}"),
                SourceRow("range", SOURCE_FIELDS["range"], (i.normal_range or "none")
                          + (" (the app's typical range)" if i.range_source == "app" else "")),
                SourceRow("reading", SOURCE_FIELDS["reading"], f"{SIDE_WORDS[i.side]}; {GAP_WORDS[i.gap]}"),
                SourceRow("trend", SOURCE_FIELDS["trend"], "; ".join(f"{d}: {v}" for d, v in i.trend[:-1])
                          if i.trend and len(i.trend) > 1 else "none (first result)")]
        if i.profile:
            profile = ", ".join(f"{k}: {v}" for k, v in i.profile.items())
            rows.append(SourceRow("profile", SOURCE_FIELDS["profile"], profile))
        rows.append(SourceRow("conditions", SOURCE_FIELDS["conditions"], ", ".join(i.conditions) or "none"))
        rows.append(SourceRow("medicines", SOURCE_FIELDS["medicines"], ", ".join(i.medicines) or "none"))
        rows.append(SourceRow("notes", SOURCE_FIELDS["notes"], " · ".join(n.get("text") or "" for n in i.notes)
                              or "none"))
        return rows

    def validate(self, items: list[LabItem]) -> list[str]:
        problems = super().validate(items)
        for it in items:
            ref = it.reference_explanation
            for v in it.variants:
                if not v.variant_id.startswith(it.item_id + "_"):
                    problems.append(f"{v.variant_id}: does not belong to {it.item_id}")
                origs = [m.original_text for m in v.mutations]
                for i, a in enumerate(origs):
                    for b in origs[i + 1:]:
                        if a in b or b in a:
                            problems.append(f"{v.variant_id}: overlapping planted errors {a!r} / {b!r}")
                for m in v.mutations:
                    if not m.error_id.startswith(v.variant_id + "_e"):
                        problems.append(f"{m.error_id}: id does not match its variant")
                    if (m.type in OMISSION_TYPES) != m.is_omission:
                        problems.append(f"{m.error_id}: {m.type} must {'' if m.type in OMISSION_TYPES else 'not '}"
                                        "be an omission")
                    if ref.count(m.original_text) != 1:
                        problems.append(f"{m.error_id}: original_text found {ref.count(m.original_text)} times")
        return problems

    # ---------------------------------------------------------------- judging

    def finding_matches(self, finding: Any, error: Any, item: Any, **_: Any) -> bool:
        return finding_matches(finding, error)

    def matching_rule(self, **_: Any) -> str:
        return "changed_words"

    def prompt_hashes(self) -> dict[str, str]:
        return J.prompt_hashes()

    def judge_prompts(self) -> dict[str, list[tuple[str, str]]]:
        return J.judge_prompts()

    def run_judge(self, judge: str, llm: Any, item: LabItem, variant_id: str, output: dict[str, str]) -> dict:
        return J.run_judge(judge, llm, item, output["explanation"])

    # ---------------------------------------------------------------- reporting

    def protocol_sections(self, items: list[LabItem]) -> list[tuple[str, str]]:
        return protocol.sections(items)

    def protocol_version(self) -> tuple[str, str]:
        return protocol.VERSION, protocol.DATE

    def error_table(self, items: list[LabItem]) -> str:
        lines = []
        for it in items:
            for v in it.variants:
                for m in v.mutations:
                    lines.append(f"{m.error_id:<14}{m.type:<20}S{m.seeded_severity}xL{m.seeded_likelihood}="
                                 f"{m.risk_score:<3}{m.tier:<10}{m.original_text!r} -> {m.mutated_text!r}\n"
                                 f"{'':<14}{m.seeded_rationale}")
        return "\n".join(lines)

    # ---------------------------------------------------------------- study commands

    def cli_commands(self) -> list[tuple[str, str, Any, Any]]:
        def build_args(p: argparse.ArgumentParser) -> None:
            p.add_argument("--selection", required=True, help="selection export from the TalkingLabs bridge")
            p.add_argument("--force", action="store_true", help="overwrite existing item files")

        def build(args: argparse.Namespace) -> int:
            if any(self.items_dir.glob("lab_*.json")) and not args.force:
                print(f"{self.items_dir} already has items (they may have been reviewed). Use --force to overwrite.")
                return 1
            self.items_dir.mkdir(parents=True, exist_ok=True)
            items = authoring.build_items(json.loads(Path(args.selection).read_text()))
            for d in items:
                LabItem.model_validate(d)
                (self.items_dir / f"{d['item_id']}.json").write_text(json.dumps(d, indent=2, ensure_ascii=False) + "\n")
            print(f"wrote {len(items)} items to {self.items_dir}")
            return 0

        def texts_args(p: argparse.ArgumentParser) -> None:
            p.add_argument("--out", required=True)

        def texts(args: argparse.Namespace) -> int:
            t = app_checks.texts_for_bridge(self)
            Path(args.out).write_text(json.dumps(t, indent=1, ensure_ascii=False))
            print(f"wrote {len(t)} explanations to {args.out}")
            return 0

        def run_args(p: argparse.ArgumentParser) -> None:
            p.add_argument("--talkinglabs", required=True, help="path to the TalkingLabs folder")

        def run(args: argparse.Namespace) -> int:
            res = app_checks.run_bridge(Path(args.talkinglabs), app_checks.texts_for_bridge(self))
            print(f"wrote {app_checks.write_outputs(self, res)} L0 outputs")
            return 0

        def import_args(p: argparse.ArgumentParser) -> None:
            p.add_argument("--checks", required=True, help="JSON from `talkinglabs.mjs check`")

        def import_checks(args: argparse.Namespace) -> int:
            res = json.loads(Path(args.checks).read_text())
            print(f"wrote {app_checks.write_outputs(self, res)} L0 outputs")
            return 0

        return [
            ("build", "plant the errors in the TalkingLabs selection and write the item files", build_args, build),
            ("texts", "write every explanation variant for the TalkingLabs bridge", texts_args, texts),
            ("app-checks", "run the app's checks through the Node bridge (L0)", run_args, run),
            ("import-checks", "import L0 results produced by the bridge elsewhere", import_args, import_checks),
        ]


STUDY = LabExplanationsStudy()
