# Add your own study

This walks through `src/clinjudge/studies/example/study.py`, a complete study in about 100 lines. Read it side
by side with this page. When you're done you'll have a study that validates, runs a judge, scores and shows up
in `clinjudge studies`.

The example: a patient says what medicines they take, and an AI writes a one-line summary. We plant errors in
the summary (a dose changed, a drug swapped, an allergy dropped) and test a simple rule-based judge.

```bash
clinjudge validate --study example
clinjudge judge --study example --judge X0
clinjudge score --study example
```

```
study=example status=complete judges=['X0'] errors=4 high=3
  X0: 2/3 = 0.6667 (0.2077-0.9385)
```

The rule caught the tenfold dose and the swapped drug, and missed the dropped allergy: it only looks at what is
in the summary, so it cannot see what is missing. That is the kind of finding the toolkit exists to surface.

## 1. The answer key

A planted error replaces exactly one occurrence of `original_text` with `mutated_text` in one *part* of the
output. An empty `mutated_text` is an omission. Every error carries `seeded_severity` and `seeded_likelihood`
(1–5 each, giving the risk tier), a rationale, a plain-English description and a `subtle` flag (true when the
output still reads as plausible and only the source gives the error away).

Subclass `PlantedError` and say which part the error is in and which source rows prove it:

```python
class Error(PlantedError):
    @property
    def part(self) -> str:
        return "summary"           # this study's output has one part

    @property
    def evidence_refs(self) -> list:
        return ["said"]            # the source row the Explorer highlights
```

`Variant` holds a variant id (ending `_clean`, `_a`, `_b`, ...) and its errors. Your item model needs
`item_id`, `title`, `clinician_reviewed`, `variants` and a `group` property; everything else is yours (here,
`said` and `summary`).

Item files are the source of truth. Keep them in JSON, review them with a clinician, and set
`clinician_reviewed` only when that has happened; the app and the protocol say "draft" until then.

## 2. Findings

A finding is what a judge returns. The core needs `type`, `severity` and `likelihood` (both optional); add the
fields your matching rule uses. Here, `span`: the words the judge quoted.

## 3. Judges

Two kinds, scored identically:

- **Deterministic**: a function. `run_judge` returns `{"output": {"findings": [...]}}`. The example's X0 is a
  regular expression for doses and drug names that the patient never said.
- **LLM**: a prompt and a model. See `studies/lab_explanations/judges.py`: build the prompt, call
  `core.jsonutil.call_validated(llm, system, user, JudgeOutput, json_schema)` (one call, one retry, then a
  recorded parse failure), and return the record with the prompt hash. The `llm` client caches every response,
  counts calls against a hard cap, and works with a local OpenAI-compatible server or the Anthropic API.

Declare judges with `JudgeSpec`. Deterministic judges set `model_specific=False` so their outputs are filed
once, not per model. If a judge runs in another tool (as the Decode My Labs checks do, in JavaScript), import
its results as findings instead; see `studies/lab_explanations/app_checks.py`.

`comparisons` lists the pairs of judges to compare with McNemar's test.

## 4. The matching rule

`finding_matches(finding, error, item)` decides, without an LLM, whether a finding identifies a planted error.
This is the most important design choice in a study, so write it down in the protocol and test it:

- The example: an omission is found only by a finding that quotes nothing and names the type; anything else
  is found if the quote overlaps the changed text (rapidfuzz partial ratio ≥ 70).
- Clinical notes: overlap with the changed text, or (for omissions) with the transcript turns that prove the
  missing fact. A literal variant is reported as a sensitivity analysis.
- Lab explanations: overlap with the changed *words* only (explanations are one paragraph, so the whole
  sentence would credit quotes of neighbouring text), plus numbers and units the change introduced.

Two rules of thumb: a judge must point at the error, not just near it; and run a perfect fake judge through
your rule (see `tests/test_lab_explanations.py`) to prove it can score 100%.

## 5. The study class

```python
class ExampleStudy(Study):
    id = "example"
    title = "Example: medicine summaries"
    taxonomy = Taxonomy(labels=TYPES)
    parts = [("summary", "Summary")]
    groups = {"all": "All"}
    judges = [JudgeSpec("X0", "X0 Words check", kind="deterministic", model_specific=False)]
    finding_model = Finding
    text = StudyText(item_noun="example", output_noun="summary", source_title="What the patient said", ...)

    def load_items(self): ...
    def reference(self, item): return {"summary": item.summary}
    def source_rows(self, item): return [SourceRow("said", "Patient", item.said)]
    def finding_matches(self, finding, error, item, **_): ...
    def run_judge(self, judge, llm, item, variant_id, output): ...

STUDY = ExampleStudy()
```

`StudyText` holds the wording the web app and protocol use ("case" or "scenario", "note" or "explanation").
Optional methods: `validate` (extra data checks), `protocol_sections`, `judge_prompts`, `prompt_hashes`,
`error_table`, and `cli_commands` for study-specific commands (`clinjudge <study> <command>`).

## 6. Register it

Inside clinjudge, add it to `BUILTIN` in `core/registry.py`. From your own package, use an entry point:

```toml
[project.entry-points."clinjudge.studies"]
discharge_letters = "my_package.study:STUDY"
```

Data go in `<data root>/<study id>/` (`items/`, `judge_outputs/`, `results/`); the data root is `$CLINJUDGE_DATA`
or `./data`. The example overrides `data_dir` so its items ship inside the package.

## 7. Checklist before you report results

- [ ] Every item validates (`clinjudge validate`), and every planted error is locatable in its variant.
- [ ] A perfect fake judge scores 100% through your matching rule.
- [ ] A clinician has reviewed the items and the grades; `clinician_reviewed` is set.
- [ ] LLM prompts are frozen before the scored run; their hashes are in `metrics.json`.
- [ ] The protocol states the matching rule, the sample size and the limitations.
- [ ] Any change to a published number is recorded, with a new golden folder in `tests/golden/`.
