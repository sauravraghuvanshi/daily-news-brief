"""The private podcast link.

Podcast apps can't sign in with Microsoft, so this path is outside the sign-in. A long secret in
the address protects it instead. Anything wrong with the address answers "not found", so nobody
can tell a wrong link from an old one.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, Response

from ..audio.feed import EPISODES, READS, feed
from ..profile import load
from ..security.keys import podcast_token_ok
from ..settings import ROOT, settings
from ..store import blobs, library, tables
from ..store import reads as shelf
from .ranges import send_file

router = APIRouter(prefix="/podcast")
HIDDEN = {"X-Robots-Tag": "noindex, nofollow", "Referrer-Policy": "no-referrer"}
FILES = {
    "mp3": ("audio.mp3", "audio/mpeg"),
    "vtt": ("transcript.vtt", "text/vtt"),
    "json": ("chapters.json", "application/json+chapters"),
}


def allow(token: str) -> None:
    if not podcast_token_ok(token, library.state(blobs())["link_version"]):
        raise HTTPException(404, "Not found")


@router.api_route("/{token}/feed.xml", methods=["GET", "HEAD"])
def podcast_feed(token: str) -> Response:
    allow(token)
    profile = load(blobs())
    if profile is None:
        raise HTTPException(404, "Not found")
    ready = [e for e in library.index(blobs()) if e["seconds"]][:EPISODES]
    editions = [full for e in ready if (full := library.edition(blobs(), e["id"])) and full.get("audio")]
    base = f"{settings().base_url}/podcast/{token}"
    reads = shelf.podcasts(tables(), READS)
    text = feed(base, profile["reader"]["first_name"], editions, profile["reader"]["language"], reads)
    return Response(
        text, media_type="application/rss+xml", headers={**HIDDEN, "Cache-Control": "private, max-age=300"}
    )


@router.api_route("/{token}/cover.png", methods=["GET", "HEAD"])
def cover(token: str) -> FileResponse:
    allow(token)
    return FileResponse(ROOT / "app" / "audio" / "cover.png", media_type="image/png", headers=HIDDEN)


@router.api_route("/{token}/{name}", methods=["GET", "HEAD"])
def episode_file(token: str, name: str, request: Request) -> Response:
    allow(token)
    own, _, ending = name.rpartition(".")
    if ending not in FILES:
        raise HTTPException(404, "Not found")
    if own.startswith("read-"):
        read_id = own.removeprefix("read-")
        folder = shelf.folder(read_id) if shelf.find(blobs(), tables(), read_id) else ""
    else:
        folder = f"editions/{own}" if library.edition(blobs(), own) else ""
    if not folder:
        raise HTTPException(404, "Not found")
    file, kind = FILES[ending]
    reply = send_file(blobs(), f"{folder}/{file}", kind, request)
    reply.headers.update(HIDDEN)
    return reply
