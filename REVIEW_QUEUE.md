# Review queue (needs a human: Paulina, or a clinician)

## Before any lab-explanations result is reported

- [ ] **Clinical review of the 97 planted errors** (`clinjudge validate --study lab_explanations --table`). For each:
  is it realistic, is severity × likelihood right for a patient reading alone at home, is `subtle` right? Then set
  `clinician_reviewed: true` per item in `data/lab_explanations/items/`. The grades I was least sure of:
  - `lab_04_b_e2` "Drink plenty of water" with sodium 118: graded 4×3. Arguably 5 (worsens hyponatraemia).
  - `lab_02_b_e1` low-blood-sugar first aid removed (glucose 2.1): graded 5×3; the A&E sentence is still there.
  - `lab_17_a_e1` Ghanaian white cell note dropped: graded 3×3. Is losing this note High risk?
  - `lab_22_b_e1` CRP "high" with no range: graded 2×2 because CRP 85 is raised; the rule is still broken.
  - `lab_07_b_e1` and `lab_08_b_e2` "talk to your doctor as soon as possible" removed (ALT 120 on a statin, eGFR 40):
    graded 4×3.
- [ ] **Licence of the lab scenarios.** They come from your Decode My Labs benchmark. I put them under CC BY 4.0
  with the rest of the data. Confirm, or keep `data/lab_explanations/` out of a public repo.
- [ ] **Freeze the L1 and L2 prompts**, then run them (see `docs/studies/lab-explanations.md`). Gemma 4 E2B on a Mac
  took about a minute per call for the notes study; 72 explanations × (1 + 2) calls is roughly 3–4 hours.
- [ ] **Clinician raters** for the lab study (two, 20 explanations each, unlocks agreement).

## Wording to rewrite (drafts)

- [ ] Overview headlines and intros for both studies (`text=StudyText(...)` in each `study.py`). The clinical-notes
  headline is v1.0's.
- [ ] App name (`APP_NAME` in `src/clinjudge/app/components.py`), the link-preview card and description
  (`scripts/make_web_assets.py`, then re-run it).
- [ ] The "The toolkit" card on the About page (`TOOLKIT` in `src/clinjudge/app/pages/about.py`).
- [ ] README opening paragraph.

## Before publishing

- [ ] Check the app in a browser: `clinjudge serve`, then switch studies, open the Explorer on a lab scenario in
  explain mode, and the Scorecard. I could only smoke-test it (T-23).
- [ ] Create the GitHub repository and push.
- [ ] PyPI name `clinjudge` was free on 19 Dec 2026; publish with `python -m build && twine upload dist/*`.
- [ ] Choose a fly.io app name and update `fly.toml`, `CLINJUDGE_URL` and the README.
- [ ] Zenodo DOI on the first GitHub release, then add it to `CITATION.cff`.
