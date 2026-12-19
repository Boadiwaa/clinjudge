# Source of the lab-explanations study

`talkinglabs_p11_selection.json` is the export the TalkingLabs bridge
(`src/clinjudge/studies/lab_explanations/bridge/talkinglabs.mjs export`) produced from the Decode My Labs
repository on 19 Dec 2026, reduced to the 24 scenarios used here:

- the scenario inputs from `evals/scenarios.json` (synthetic; no patient data),
- what the app gave the model (range text, trend with dates, clinical notes) and the app's own reading of
  the result (side of the range, size of the gap), computed by the app's code,
- Gemma 4 E2B's English explanation from run 1 of `evals/results/scenarios_2026-12-01_p11.json`, with the
  closing safety sentence removed by the app's own `withoutSafetyPhrase`.

SHA-256 of the file: `066c9c6abc57759c1c0970a288c184398262cb0f06aaa1f830462e4d5c4eb60b`.

The selection was made so that every reference explanation passes all of the app's checks today (run with
the TalkingLabs working folder of 19 Dec 2026), and to cover far-outside results, trends, results in range,
no range, clinical notes (a medicine caution, the Ghanaian white cell note) and a typed instruction.

`clinjudge lab_explanations build --selection <this file>` turns it into `../items/` using the planted
errors in `authoring.py`. The item files are the source of truth from then on.
