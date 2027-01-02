"""Weekly reads: the lists, likes that last for good, and podcasts made on request."""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response

from ..jobs.scheduler import Scheduler
from ..profile import Profile, load, zone
from ..security.signin import Person, owner, reader
from ..settings import config
from ..store import blobs, tables
from ..store import reads as shelf
from ..usage import Usage
from .ranges import send_file

router = APIRouter(prefix="/api/reads")
Reader = Annotated[Person, Depends(reader)]
Owner = Annotated[Person, Depends(owner)]
PAGE = 10
DAYS = {"mon": "Monday", "tue": "Tuesday", "wed": "Wednesday", "thu": "Thursday", "fri": "Friday", "sat": "Saturday", "sun": "Sunday"}  # fmt: skip


def _profile() -> Profile:
    profile = load(blobs())
    if profile is None:
        raise HTTPException(409, "Set up your brief first.")
    return profile


def _read(wanted: str) -> shelf.Read:
    found = shelf.find(blobs(), tables(), wanted)
    if found is None:
        raise HTTPException(404, "That read isn't here any more.")
    return found


def _clock(request: Request) -> Scheduler:
    return request.app.state.clock


def _podcast(read_id: str, clock: Scheduler) -> dict[str, Any] | None:
    """A read's podcast. If the app restarted while making it, nobody is making it any more."""
    made = shelf.podcast(tables(), read_id)
    if made and made["state"] == "making" and read_id not in clock.reads:
        return {**made, "state": "failed", "now": "", "problem": "It stopped part of the way. Try again."}
    return made


def _shown(reads: list[shelf.Read], liked: set[str], clock: Scheduler) -> list[dict[str, Any]]:
    """Reads as the page needs them, each with its podcast if there is one."""
    hidden = ("part", "liked_at", "read", "bytes")
    rows = []
    for one in reads:
        made = _podcast(one["id"], clock)
        podcast = {k: v for k, v in made.items() if k not in hidden} if made else None
        facts = {k: v for k, v in one.items() if k not in hidden}
        rows.append({**facts, "liked": one["id"] in liked, "podcast": podcast})
    return rows


@router.get("")
def reads(
    request: Request, who: Reader, week: str = "", liked: bool = False, page: int = 1
) -> dict[str, Any]:
    """One week's list, the latest unless another is asked for, or the reads the reader likes."""
    # Asked first. A list is saved before its search ends, so when this is empty the list is complete.
    finding = shelf.finding(blobs())
    rules, weeks = config("reads"), shelf.index(blobs())["weeks"]
    mine = shelf.liked(tables())
    pages = max(1, -(-len(mine) // PAGE)) if liked else 1
    page = min(max(1, page), pages)
    day = week if week in weeks else next(iter(weeks), "")
    listed = mine[(page - 1) * PAGE : page * PAGE] if liked else shelf.week(blobs(), day)
    return {
        "week": "" if liked else day,
        "weeks": weeks,
        "day": DAYS[rules["day"]],
        "groups": [{k: g.get(k, "") for k in ("id", "name", "short", "note")} for g in rules["groups"]],
        "reads": _shown(listed, {r["id"] for r in mine}, _clock(request)),
        "page": page,
        "pages": pages,
        "total": len(mine) if liked else len(listed),
        "finding": finding,
    }


@router.get("/weeks")
def weeks(who: Reader, page: int = 1) -> dict[str, Any]:
    """Every list that's still kept, newest first, with the first title from each of its groups."""
    kept = shelf.index(blobs())["weeks"]
    pages = max(1, -(-len(kept) // PAGE))
    page = min(max(1, page), pages)
    liked = {r["id"] for r in shelf.liked(tables())}
    made = {p["id"] for p in shelf.podcasts(tables())}
    groups = [g["id"] for g in config("reads")["groups"]]
    rows = []
    for day in kept[(page - 1) * PAGE : page * PAGE]:
        listed = shelf.week(blobs(), day)
        first = {r["group"]: r["title"] for r in reversed(listed)}
        ids = {r["id"] for r in listed}
        rows.append({"week": day, "titles": [first[g] for g in groups if g in first], "reads": len(ids),
                     "podcasts": len(ids & made), "liked": len(ids & liked)})  # fmt: skip
    return {"items": rows, "page": page, "pages": pages, "total": len(kept)}


@router.post("/find")
async def find(request: Request, who: Owner) -> dict[str, bool]:
    """Make today's list now, instead of waiting for its day. The page offers it while there is none.

    When there is one, this fills any place in it that's still empty.
    """
    today = datetime.now(zone(_profile())).date()
    have = shelf.week(blobs(), today.isoformat())
    if have and not any(shelf.gaps(have)):
        raise HTTPException(409, "Today's list is here already.")
    if not shelf.finding(blobs()):
        shelf.set_finding(blobs(), "Getting started")
        _clock(request).start_reads()
    return {"ok": True}


@router.post("/{read_id}/like")
def like(read_id: str, who: Owner) -> dict[str, bool]:
    shelf.like(tables(), _read(read_id))
    return {"ok": True}


@router.delete("/{read_id}/like")
def unlike(read_id: str, who: Owner) -> dict[str, bool]:
    shelf.unlike(tables(), read_id)
    return {"ok": True}


@router.post("/{read_id}/podcast")
async def make_podcast(read_id: str, request: Request, who: Owner) -> dict[str, Any]:
    """Make a podcast of one read. It only ever happens when the owner asks."""
    _read(read_id)
    made = _podcast(read_id, _clock(request))
    if made is None or made["state"] == "failed":
        # Adding up a month of costs takes a moment, and other pages shouldn't wait for it.
        if refusal := await asyncio.to_thread(Usage(tables(), _profile()).refusal, "reads"):
            raise HTTPException(429, refusal)
        shelf.set_podcast(tables(), read_id, state="making", now="Waiting for its turn")
        _clock(request).start_reads(read_id)
    return {"ok": True}


@router.api_route("/{read_id}/audio.mp3", methods=["GET", "HEAD"])
def audio(read_id: str, request: Request, who: Reader) -> Response:
    _read(read_id)
    return send_file(blobs(), f"{shelf.folder(read_id)}/audio.mp3", "audio/mpeg", request)
