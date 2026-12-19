// Bridge to the TalkingLabs (Decode My Labs) evaluation code. Run with Node 22+:
//
//   TALKINGLABS_DIR=~/TalkingLabs node --import ./register.mjs talkinglabs.mjs export results/<run>.json > export.json
//   TALKINGLABS_DIR=~/TalkingLabs node --import ./register.mjs talkinglabs.mjs check < texts.json > checks.json
//
// export: every scenario in evals/scenarios.json with what the app gives the model (range text, trend
//         with dates, notes) and the app's own judgement of the result (side of the range, size of the
//         gap), plus the texts of one saved benchmark run with the closing safety sentence removed, as
//         the app does since 4 Dec 2026.
// check:  reads [{key, scenario_id, en}] on stdin and returns {key: {failures, heuristics, issues}} from
//         the app's own scoreOutput (evals/runner.js): the deterministic checks plus each scenario's
//         expectations. Nothing here leaves the machine and nothing in TalkingLabs is written.
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const TL = process.env.TALKINGLABS_DIR;
if (!TL) { console.error('Set TALKINGLABS_DIR to the TalkingLabs folder.'); process.exit(2); }
const from = (rel) => import(pathToFileURL(path.join(TL, rel)).href);

const runner = await from('evals/runner.js');
const { CHECKS } = await from('src/domain/explanation_checks.js');
const { withoutSafetyPhrase } = await from('src/constants/safety.js');
const { notesForResult } = await from('src/domain/clinical_notes.js');
const scenarios = JSON.parse(readFileSync(path.join(TL, 'evals/scenarios.json'), 'utf8')).scenarios;
const byId = Object.fromEntries(scenarios.map((s) => [s.id, s]));

function exportAll(runFile) {
  const run = runFile ? JSON.parse(readFileSync(path.resolve(TL, runFile), 'utf8')) : null;
  const out = scenarios.map((s) => {
    const input = runner.caseToAgentInput(s);
    const { severity, direction } = runner.judgeCase(input);
    const notes = notesForResult({
      lab: input.lab, conditions: input.patientContext.medicalHistory, medications: input.patientContext.drugHistory,
      patient: input.patientContext.profile,
    });
    const texts = (run?.results || []).filter((r) => r.id === s.id).map((r) => ({
      run: r.run, status: r.status, failures: r.failures, heuristics: r.heuristics,
      en: r.en, en_shown: withoutSafetyPhrase(r.en || '').trim(),
    }));
    return {
      scenario: s,
      given: { normal_range: input.lab.normal_range ?? null, range_source: input.lab.provenance?.range_source ?? null,
        trend: input.trend, notes: notes.map((n) => ({ kind: n.kind, text: n.text ?? n.note ?? null })) },
      app: { severity, direction },
      texts,
    };
  });
  return { talkinglabs: TL, run: runFile || null, prompt_version: run?.prompt_version ?? null, model: run?.model ?? null,
    checks: CHECKS, scenarios: out };
}

function checkAll(items) {
  const res = {};
  for (const { key, scenario_id: sid, en } of items) {
    if (!byId[sid]) throw new Error(`unknown scenario ${sid}`);
    res[key] = runner.scoreOutput(byId[sid], { en });
  }
  return res;
}

const [cmd, arg] = process.argv.slice(2);
if (cmd === 'export') process.stdout.write(JSON.stringify(exportAll(arg), null, 1));
else if (cmd === 'check') process.stdout.write(JSON.stringify(checkAll(JSON.parse(readFileSync(0, 'utf8'))), null, 1));
else { console.error('usage: talkinglabs.mjs export [results file] | check < texts.json'); process.exit(2); }
