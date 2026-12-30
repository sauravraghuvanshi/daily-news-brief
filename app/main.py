"""The web app: pages, API, podcast link and the clock that builds editions."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from starlette.middleware.gzip import GZipMiddleware
from starlette.types import ASGIApp, Receive, Scope, Send

from . import telemetry
from .api import ask, edition, live, podcast, profile, reads, status, voices, votes
from .jobs.scheduler import Scheduler
from .settings import ROOT, settings
from .store import blobs, tables

STATIC = ROOT / "app" / "static"

# Nothing loads from anywhere else: no outside scripts, fonts, images or analytics.
POLICY = "; ".join(
    [
        "default-src 'self'",
        "script-src 'self'",
        "style-src 'self'",
        "img-src 'self' data:",
        "media-src 'self' blob:",
        "connect-src 'self'",
        "worker-src 'self'",
        "manifest-src 'self'",
        "object-src 'none'",
        "base-uri 'none'",
        "frame-ancestors 'none'",
        "form-action 'self'",
    ]
)
HEADERS = {
    "Content-Security-Policy": POLICY,
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    # Other sites learn nothing. The sign-in layer in front of the app needs to see our own address.
    "Referrer-Policy": "same-origin",
    "Permissions-Policy": "camera=(), geolocation=(), payment=(), microphone=(self)",
    "Strict-Transport-Security": "max-age=31536000",
    "Cross-Origin-Opener-Policy": "same-origin",
}


class Compress:
    """Smaller pages and data. Sound and images are small already, and players ask for exact bytes."""

    def __init__(self, app: ASGIApp) -> None:
        self.app, self.zipped = app, GZipMiddleware(app, minimum_size=1000)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        exact = scope["type"] != "http" or scope["path"].endswith((".mp3", ".png", ".woff2", "/api/data"))
        await (self.app if exact else self.zipped)(scope, receive, send)


@asynccontextmanager
async def life(app: FastAPI) -> AsyncIterator[None]:
    telemetry.start()
    clock = app.state.clock = Scheduler(blobs(), tables())
    # On a laptop the clock stays off, so opening the app doesn't start spending.
    tasks = (
        [asyncio.create_task(clock.run()), asyncio.create_task(status.self_test())]
        if settings().in_azure
        else []
    )
    yield
    for task in tasks:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


app = FastAPI(title="Daily News Brief", lifespan=life, docs_url=None, redoc_url=None, openapi_url=None)
for part in (edition, votes, reads, profile, ask, live, status, voices, podcast):
    app.include_router(part.router)


app.add_middleware(Compress)


@app.middleware("http")
async def guard(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
    reply = await call_next(request)
    for name, value in HEADERS.items():
        reply.headers.setdefault(name, value)
    if request.url.path.startswith("/api/"):
        reply.headers.setdefault("Cache-Control", "no-store")
    return reply


@app.exception_handler(HTTPException)
async def plain_words(request: Request, problem: HTTPException) -> JSONResponse:
    return JSONResponse({"message": problem.detail}, problem.status_code)


@app.exception_handler(RequestValidationError)
async def bad_input(request: Request, problem: RequestValidationError) -> JSONResponse:
    first = problem.errors()[0]
    where = str(first["loc"][-1]).replace("_", " ")
    return JSONResponse({"message": f"Check {where}: {first['msg'].lower()}."}, 422)


@app.exception_handler(Exception)
async def unexpected(request: Request, problem: Exception) -> JSONResponse:
    telemetry.log.exception("REQUEST_FAILED %s", request.url.path.split("/podcast/")[0] or "/podcast")
    return JSONResponse({"message": "Something went wrong on our side. Try again in a minute."}, 500)


@app.get("/{path:path}", include_in_schema=False)
def page(path: str) -> Response:
    """Serve the built web app. Any address that isn't a file opens the app itself."""
    if path.startswith(("api/", "podcast/", ".auth/")):
        raise HTTPException(404, "Not found")
    file = (STATIC / path).resolve()
    if path and STATIC.resolve() in file.parents and file.is_file():
        keep = path.startswith("assets/")  # their names change with their content
        headers = {"Cache-Control": "public, max-age=31536000, immutable" if keep else "no-cache"}
        return FileResponse(file, headers=headers)
    index = STATIC / "index.html"
    if not index.is_file():
        return JSONResponse({"message": "The web pages aren't built. Run scripts/build_web.py."}, 503)
    return FileResponse(index, headers={"Cache-Control": "no-cache"})
