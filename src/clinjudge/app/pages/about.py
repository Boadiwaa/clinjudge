"""About page: first person, Paulina's voice. ABOUT, PRIVACY and NEXT were reviewed by Paulina on 2026-10-29
for Judge the Judge v1.0; TOOLKIT is a draft for her to rewrite (REVIEW_QUEUE)."""
from __future__ import annotations

import flet as ft

from .. import components as C

GITHUB = "https://github.com/Boadiwaa"

ABOUT = [
    "I'm Paulina Mensah, a medical doctor and an engineer. I build software for clinical settings, and I care "
    "about what happens when it meets real patients.",
    "AI scribes are arriving fast, and their safety claims depend on automated judges that read notes no human "
    "has time to check. I've seen this pattern before: in earlier work with colleagues on large language models "
    "for emergency medical help, models rated their own first-aid answers 10–19% higher than clinicians did. "
    "So before trusting a judge's safety numbers, I wanted to measure the judge itself.",
    "This project is small on purpose: 24 synthetic consultations, 174 planted errors, three judge designs, "
    "honest confidence intervals, and a way for clinicians to check the answer key. It is independent, and it "
    "doesn't test any company's product.",
]

TOOLKIT = [  # draft
    "This site now runs on clinjudge, an open-source Python toolkit that grew out of that study. Each study "
    "plugs in its own source, outputs, error types and judges; planted errors, matching, statistics, blinded "
    "clinician rating and this site are shared.",
    "Two studies have data so far: AI-style notes written from consultations, and explanations of lab results "
    "that a small on-device model writes for patients in Decode My Labs, where the app's own rule-based checks "
    "are measured as a judge alongside LLM judges. Use the study picker at the top of the page to switch.",
]

PRIVACY = ("This site counts anonymous usage so I can see how it is used: which pages are viewed, whether the "
           "screen is phone-sized, and challenge scores. It sets no cookies and stores no IP addresses or other "
           "personal data; each visit gets a random id that is never linked to you. Clinician ratings in rater mode "
           "are stored separately and only with the initials and role raters enter.")

NEXT = [
    ("Post-market surveillance with judges",
     "Run judges continuously over production notes, with drift monitoring on flag rates and error-type mix, so a "
     "change in the scribe or the judge shows up as a signal rather than a surprise."),
    ("Periodic clinician re-calibration",
     "Have clinicians rate a fresh random sample of notes every quarter, and re-estimate judge sensitivity and "
     "agreement each time."),
    ("Retire judges that drift",
     "Set agreement thresholds in advance, and retire or retrain a judge whose agreement with clinicians drops "
     "below them."),
    ("Multilingual extension",
     "Seed the same errors into translated consultations to test whether judge sensitivity holds across languages, "
     "including languages under-served by today's models."),
]


def build(ctx: C.Ctx) -> ft.Control:
    links = ft.Row([
        ft.OutlinedButton("GitHub · Boadiwaa", icon=ft.Icons.CODE, url=GITHUB,
                          style=ft.ButtonStyle(color=ctx.p.text, side=ft.BorderSide(1, ctx.p.border))),
    ], wrap=True, spacing=10, run_spacing=10)
    nxt = ft.ResponsiveRow([
        C.card(ft.Column([C.h3(t, ctx), C.body(b, ctx, size=14, muted=True)], spacing=8), ctx, padding=20,
               col={"xs": 12, "md": 6}) for t, b in NEXT
    ], spacing=16, run_spacing=16)
    return ft.Column([
        C.eyebrow("About", ctx), C.h1("Why I built this", ctx) if not ctx.narrow else C.h2("Why I built this", ctx),
        C.card(ft.Column([C.body(p, ctx, size=16) for p in ABOUT] + [links], spacing=14), ctx, padding=28),
        C.card(ft.Column([C.h3("The toolkit", ctx)] + [C.body(p, ctx, size=15) for p in TOOLKIT], spacing=10), ctx,
               padding=24),
        C.h2("What I'd do next with production data", ctx), nxt,
        C.card(ft.Column([C.h3("Privacy", ctx), C.body(PRIVACY, ctx, size=14, muted=True)], spacing=8), ctx,
               padding=20),
    ], spacing=16)
