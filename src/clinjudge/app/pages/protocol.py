"""Protocol page: the study's pre-registered-style protocol, with judge prompts in collapsible blocks."""
from __future__ import annotations

import flet as ft

from .. import components as C

# ?section=<key> shows that section first, highlighted. (Flet's page.scroll_to(scroll_key=...) runs but does not
# move the web client to a control nested this deep, so a deep link reorders instead of scrolling.)


def section_key(title: str) -> str:
    if title.lower().startswith("external validity"):
        return "external-validity"
    return title.lower().split(" (")[0].replace(" ", "-").replace(":", "")


def _md(text: str, ctx: C.Ctx) -> ft.Markdown:
    return ft.Markdown(text, selectable=True, extension_set=ft.MarkdownExtensionSet.GITHUB_WEB,
                       md_style_sheet=ft.MarkdownStyleSheet(
                           p_text_style=ft.TextStyle(size=15, color=ctx.p.text),
                           code_text_style=ft.TextStyle(size=13, font_family="monospace"),
                           table_body_text_style=ft.TextStyle(size=14, color=ctx.p.text),
                           table_head_text_style=ft.TextStyle(size=14, weight=ft.FontWeight.W_700, color=ctx.p.text),
                       ))


def build(ctx: C.Ctx) -> ft.Control:
    study = ctx.study
    secs = study.protocol_sections(ctx.data.items)
    version, date = study.protocol_version()
    items: list[ft.Control] = [
        ft.ResponsiveRow([ft.Column([C.eyebrow(f"Protocol · {study.title}", ctx),
                                     C.h1("How the study works", ctx) if not ctx.narrow
                                     else C.h2("How the study works", ctx),
                                     C.body(f"Version {version}" + (f" · {date}" if date else ""), ctx, size=14,
                                            muted=True)],
                          spacing=6, col={"xs": 12, "md": 8}),
                ft.OutlinedButton("Download protocol (Markdown)", icon=ft.Icons.DOWNLOAD,
                                  url=f"/protocol_{study.id}.md",
                                  style=ft.ButtonStyle(color=ctx.p.text, side=ft.BorderSide(1, ctx.p.border),
                                                       shape=ft.RoundedRectangleBorder(radius=10)),
                                  col={"xs": 12, "md": 4})],
                         vertical_alignment=ft.CrossAxisAlignment.END),
    ]
    target = ctx.query.get("section")
    linked = [t for t, _ in secs if section_key(t) == target]
    if linked:
        secs = sorted(secs, key=lambda tb: tb[0] != linked[0])  # stable: linked section first, rest in order
    for title, body in secs:
        block = [C.h2(title, ctx, size=20), _md(body, ctx)]
        if title == "Judges":
            for j, parts in study.judge_prompts().items():
                block.append(ft.ExpansionTile(
                    title=ft.Text(f"Full prompt · {ctx.data.judges.get(j, j)}", size=15, weight=ft.FontWeight.W_600,
                                  color=ctx.p.text),
                    controls=[ft.Container(ft.Column([ft.Column([C.eyebrow(label, ctx, ctx.p.text_muted),
                                                                 C.mono(text, ctx, 12, selectable=True)], spacing=6)
                                                      for label, text in parts], spacing=14),
                                           bgcolor=ctx.p.surface_alt, border_radius=10, padding=14)],
                    collapsed_shape=ft.RoundedRectangleBorder(radius=10), shape=ft.RoundedRectangleBorder(radius=10),
                    bgcolor=ctx.p.surface, collapsed_bgcolor=ctx.p.surface,
                ))
        if linked and title == linked[0]:
            card = C.card(ft.Column(block, spacing=10), ctx)
            card.border = ft.Border.all(2, ctx.p.accent)
            items.append(card)
            items.append(C.body("Full protocol", ctx, size=13, muted=True, weight=ft.FontWeight.W_600))
            continue
        items.append(C.card(ft.Column(block, spacing=10), ctx))
    return ft.Column(items, spacing=16)
