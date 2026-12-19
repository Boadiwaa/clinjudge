"""Flet web app entry point: routing, layout chrome, theme, resize handling.

Run locally:  clinjudge serve   (serves http://localhost:8080; --study picks the study shown first)
"""
from __future__ import annotations

import logging
import os
import traceback
from urllib.parse import parse_qsl

import flet as ft
from starlette.requests import Request

from ..core import registry
from . import components as C
from . import theme, usage
from .data import load, studies_with_data
from .pages import about, explorer, overview, protocol, rate, scorecard

log = logging.getLogger("clinjudge.app")

PAGES = {
    "/": overview.build,
    "/explorer": explorer.build,
    "/scorecard": scorecard.build,
    "/rate": rate.build,
    "/protocol": protocol.build,
    "/about": about.build,
}
MAX_W = 1240


def build_page_body(ctx: C.Ctx, route: str) -> ft.Control:
    """Build one page's body; any exception becomes a friendly error card (no stack traces to users)."""
    try:
        return PAGES.get(route, _not_found)(ctx)
    except Exception:  # noqa: BLE001
        log.error("page %s failed:\n%s", route, traceback.format_exc())
        return C.card(ft.Column([
            C.h2("Something went wrong on this page", ctx),
            C.body("The error has been logged. Try another page, or reload.", ctx, muted=True),
        ]), ctx)


def _not_found(ctx: C.Ctx) -> ft.Control:
    return C.card(ft.Column([C.h2("Page not found", ctx),
                             C.link("Go to the overview", ctx, lambda e: ctx.go("/"))]), ctx)


def study_choices() -> list[tuple[str, str]]:
    return [(sid, registry.get(sid).title) for sid in studies_with_data()]


def main(page: ft.Page) -> None:
    page.title = C.APP_NAME
    page.theme_mode = ft.ThemeMode.SYSTEM
    page.padding = 0
    page.spacing = 0
    page.scroll = ft.ScrollMode.AUTO
    theme.apply(page, ASSETS)
    choices = study_choices()
    default = os.environ.get("CLINJUDGE_STUDY") or (registry.DEFAULT if registry.DEFAULT in dict(choices)
                                                    else (choices[0][0] if choices else registry.DEFAULT))
    last = {"w": None}
    state: dict = {"study": default}

    def set_study(sid: str) -> None:
        if sid != state.get("study"):
            state.clear()
            state["study"] = sid
            go("/")

    def go(route: str) -> None:
        page.run_task(page.push_route, route)

    def render() -> None:
        route, _, qs = (page.route or "/").partition("?")
        query = dict(parse_qsl(qs))
        if query.get("study") in dict(choices) and query["study"] != state.get("study"):  # shared links name a study
            keep = query["study"]
            state.clear()
            state["study"] = keep
        w = page.width or 1200
        last["w"] = w
        ctx = C.Ctx(page=page, data=load(state["study"]), p=theme.palette(page), narrow=w < C.NARROW, go=go,
                    rerender=render, query=query, state=state, after=[], studies=choices, on_study=set_study)
        page.bgcolor = ctx.p.bg
        if "visit" not in state:
            state["visit"] = usage.new_visit()
            usage.log_event(state["visit"], "visit", phone=ctx.narrow)
        if state.get("last_route") != page.route:  # resizes and re-renders on the same page are not new views
            state["last_route"] = page.route
            usage.log_event(state["visit"], "page", route=page.route or "/", phone=ctx.narrow)
        side = 16 if ctx.narrow else 40
        inner = min(MAX_W, w - 2 * side)
        content = ft.Row([ft.Container(build_page_body(ctx, route), width=inner)],
                         alignment=ft.MainAxisAlignment.CENTER)
        nav_route = route if route in PAGES else ""
        page.controls = [ft.Column([
            C.header(ctx, nav_route),
            ft.Container(content, padding=ft.Padding.symmetric(horizontal=side, vertical=24 if ctx.narrow else 40)),
            C.footer(ctx),
        ], spacing=0, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)]
        page.update()
        for fn in ctx.after:
            try:
                fn()
            except Exception:  # noqa: BLE001
                log.warning("post-render hook failed:\n%s", traceback.format_exc())

    def on_resize(e) -> None:
        w = page.width or 1200
        if last["w"] is None or abs(w - last["w"]) > 24 or (w < C.NARROW) != (last["w"] < C.NARROW):
            render()

    page.on_route_change = lambda e: render()
    page.on_resize = on_resize
    page.on_platform_brightness_change = lambda e: render()
    render()


def write_protocols(assets_dir: str) -> None:
    """Regenerate each study's downloadable protocol so it always matches the running code and data."""
    from ..core.protocol import markdown

    for sid, _ in study_choices():
        try:
            os.makedirs(assets_dir, exist_ok=True)
            d = load(sid)
            with open(os.path.join(assets_dir, f"protocol_{sid}.md"), "w") as f:
                f.write(markdown(d.study, d.items))
        except OSError:
            log.warning("could not write protocol_%s.md:\n%s", sid, traceback.format_exc())


ASSETS = os.path.join(os.path.dirname(__file__), "assets")
STATIC_SUFFIXES = (".wasm", ".js", ".mjs", ".otf", ".ttf", ".png", ".json", ".symbols")


API_DOC_PATHS = ("/openapi.json", "/docs", "/docs/oauth2-redirect", "/redoc")


def _drop_api_docs(app) -> None:
    """Remove FastAPI's auto-generated docs from the app and from Flet's mounted inner app."""
    router = getattr(app, "router", None)
    if router is None:
        return
    router.routes[:] = [r for r in router.routes if getattr(r, "path", None) not in API_DOC_PATHS]
    for r in router.routes:
        if hasattr(r, "app") and r.app is not app:
            _drop_api_docs(r.app)


def asgi_app():
    """Flet's web server as an ASGI app, with gzip and caching added.

    The Flet web client is about 11 MB uncompressed (an 8.5 MB WebAssembly bundle plus fonts) and Flet
    serves it without compression, which makes the first visit on a phone slow (DECISIONS D-19).
    """
    import base64
    import hmac

    from starlette.middleware.gzip import GZipMiddleware
    from starlette.responses import PlainTextResponse, Response

    write_protocols(ASSETS)
    app = ft.run(main, export_asgi_app=True, assets_dir=ASSETS)

    @app.middleware("http")
    async def cache_static(request, call_next):
        response = await call_next(request)
        if request.url.path.endswith(STATIC_SUFFIXES) and response.status_code == 200:
            response.headers.setdefault("Cache-Control", "public, max-age=86400")
        if request.url.path.startswith("/protocol_") and request.url.path.endswith(".md") \
                and response.status_code == 200:
            usage.log_event("-", "download", route=request.url.path)
        return response

    def owner_only(request: Request, filename: str, make) -> Response:
        """Owner-only export. HTTP Basic auth (any username, password = OWNER_CODE), so the secret
        never appears in a URL. Disabled when OWNER_CODE is unset."""
        expected = os.environ.get("OWNER_CODE", "")
        if not expected:
            return PlainTextResponse("Export is disabled (OWNER_CODE not set).", status_code=404)
        auth = request.headers.get("authorization", "")
        ok = False
        if auth.startswith("Basic "):
            try:
                _, _, pw = base64.b64decode(auth[6:]).decode().partition(":")
                ok = hmac.compare_digest(pw, expected)
            except (ValueError, UnicodeDecodeError):
                ok = False
        if not ok:
            return PlainTextResponse("Authentication required.", status_code=401,
                                     headers={"WWW-Authenticate": 'Basic realm="owner export"'})
        return Response(make(), media_type="application/zip",
                        headers={"Content-Disposition": f"attachment; filename={filename}",
                                 "Cache-Control": "no-store"})

    @app.get("/export/ratings/{study_id}.zip")
    async def export_ratings(request: Request, study_id: str):
        from ..core.ratings import export_zip

        if study_id not in registry.available():
            return PlainTextResponse("Unknown study.", status_code=404)
        return owner_only(request, f"ratings_{study_id}.zip", lambda: export_zip(study_id))

    @app.get("/export/usage.zip")
    async def export_usage(request: Request):
        return owner_only(request, "clinjudge_usage.zip", usage.export_zip)

    # Flet mounts a catch-all static handler first; move our routes ahead of it so they are reachable,
    # and drop FastAPI's auto-generated API docs, which this app doesn't need to expose
    ours = [r for r in app.router.routes if getattr(r, "path", "").startswith("/export/")]
    app.router.routes[:] = ours + [r for r in app.router.routes if r not in ours]
    _drop_api_docs(app)
    app.add_middleware(GZipMiddleware, minimum_size=1024, compresslevel=6)
    return app


def run() -> None:
    import uvicorn

    uvicorn.run(asgi_app(), host=os.environ.get("HOST", "0.0.0.0"), port=int(os.environ.get("PORT", "8080")),
                proxy_headers=True, forwarded_allow_ips="*", log_level="warning")


if __name__ == "__main__":
    run()
