"""Editions: today's, past ones, their audio, and where the reader stopped."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from ..jobs.scheduler import KEEP_TRYING, Scheduler, due_editions
from ..jobs.status_check import StatusDesk
from ..news.dates import iso, parse_stamp
from ..profile import Profile, load, zone
from ..security.signin import Person, owner, reader
from ..store import blobs, library, tables
from ..store.blobs import read_json
from .ranges import send_file

router = APIRouter(prefix="/api")
Reader = Annotated[Person, Depends(reader)]
Owner = Annotated[Person, Depends(owner)]
PAGE = 10


class Position(BaseModel):
    seconds: float = Field(ge=0, le=7200)


class Build(BaseModel):
    kind: str = Field(default="daily", pattern="^(daily|weekly)$")
    day: date | None = None


def marks(stories: list[dict[str, Any]]) -> dict[str, Any]:
    """The reader's votes on these stories, and which of them are saved."""
    ids = {s["id"] for s in stories}
    votes = {
        v["story"]: v for v in tables().rows("votes", "vote") if v["story"] in ids and not v.get("undone")
    }
    saved = {s["story"] for s in tables().rows("saved", "saved")}
    return {
        "votes": {
            k: {"vote": v["vote"], "reason": v.get("reason", "")}
            for k, v in votes.items()
            if v["vote"] in ("like", "dislike")
        },
        "saved": sorted(ids & saved),
    }


def whole(edition: dict[str, Any], entries: list[dict[str, Any]]) -> dict[str, Any]:
    """An edition as its page needs it: the reader's marks and place, and what else came out that day."""
    return {
        "edition": edition,
        **marks(edition["stories"]),
        "position": library.state(blobs())["position"].get(edition["id"], 0),
        "also": [e for e in entries if e["date"] == edition["date"] and e["id"] != edition["id"]],
    }


def newest_day(entries: list[dict[str, Any]], today: date) -> str:
    """The last day that has an edition. Today's screen shows it."""
    return next((e["date"] for e in entries if e["date"] <= today.isoformat()), "")


def catch_up(profile: Profile, today: date) -> dict[str, Any] | None:
    """After two or more unopened editions, offer the five stories that mattered. Never a pile."""
    opened = library.state(blobs())["opened"]
    missed: list[dict[str, Any]] = []
    for entry in library.index(blobs()):
        if entry["kind"] != "daily" or entry["date"] >= today.isoformat():
            continue
        if entry["id"] in opened or len(missed) == 10:
            break
        missed.append(entry)
    if len(missed) < 2 or not opened:
        return None
    stories: list[dict[str, Any]] = []
    for entry in missed:
        full = library.edition(blobs(), entry["id"])
        stories += [{**s, "edition": entry["id"]} for s in full["stories"]] if full else []
    stories.sort(key=lambda s: (bool(s.get("always")), s["score"].get("total", 0)), reverse=True)
    keep = ("id", "edition", "headline", "one_line")
    return {
        "from": missed[-1]["date"],
        "to": missed[0]["date"],
        "stories": [{k: s[k] for k in keep} for s in stories[:5]],
    }


def progress(run: str) -> dict[str, Any] | None:
    state = read_json(blobs(), f"runs/{run}/state.json")
    if not state:
        return None
    return {k: state.get(k, "") for k in ("id", "status", "now", "started", "saved")} | {
        "done": len(state["steps"])
    }


@router.get("/today")
def today(request: Request, who: Reader) -> dict[str, Any]:
    profile = load(blobs())
    if profile is None:
        return {"state": "setup", "edition": None}
    now = datetime.now(UTC)
    local = now.astimezone(zone(profile)).date()
    entries = library.index(blobs())
    # A day can have two. The brief comes first, and its page points to the weekly review.
    day = newest_day(entries, local)
    latest = min((e for e in entries if e["date"] == day), key=lambda e: e["kind"], default=None)
    edition = library.edition(blobs(), latest["id"]) if latest else None
    desk = StatusDesk(request.app.state.clock.fetcher, tables(), profile)
    rows = desk.rows()
    checked = min((r["checked"] for r in rows if r["checked"] and not r["stale"]), default="")
    answer: dict[str, Any] = {
        "state": "ready",
        "edition": None,
        "status": {
            "text": desk.sentence(rows, now) if rows else "",
            "checked": checked,
            "level": rows[0]["level"] if rows else "none",
        },
        "expected": None,
        "expects": "",
        "building": None,
        "notice": "",
        "catch_up": catch_up(profile, local) if who.owner else None,
        **(whole(edition, entries) if edition else {"votes": {}, "saved": [], "position": 0, "also": []}),
    }
    for kind, ready in due_editions(profile, local):
        name = local.isoformat() if kind == "daily" else f"{local.isoformat()}-{kind}"
        if any(e["id"] == name for e in entries):
            continue
        answer["expected"], answer["expects"] = iso(ready), kind
        building = progress(name)
        if now < ready:
            answer["state"] = "building" if building and building["status"] == "running" else "waiting"
        elif now < ready + KEEP_TRYING:
            answer["state"], answer["notice"] = (
                "late",
                "Today's edition is running late. This is the last one.",
            )
        else:
            answer["state"], answer["notice"] = (
                "failed",
                "Today's edition didn't finish. This is the last one.",
            )
        answer["building"] = building
    for run in ("active",):
        active = [
            a for a in read_json(blobs(), f"runs/{run}.json", []) if not a.get("over") and not a["scheduled"]
        ]
        if active and not any(e["id"] == active[0]["id"] for e in entries):
            answer["expects"] = active[0]["kind"]
            answer["state"], answer["building"] = (
                "building",
                progress(active[0]["id"]) or {"now": "Getting ready", "done": 0},
            )
    if edition is None and answer["state"] == "ready":
        answer["state"] = "none"
    return answer


@router.get("/editions")
def editions(
    who: Reader, page: int = 1, q: str = "", liked: bool = False, past: bool = False
) -> dict[str, Any]:
    """Editions, newest first. "past" leaves out the newest day, which has a place of its own."""
    if liked:
        return _liked(page)
    entries = library.index(blobs())
    if q.strip():
        found = library.find_stories(tables(), q[:200], limit=40)
        rows = [
            {
                "id": s["edition"],
                "story": s["id"],
                "date": s["edition"][:10],
                "headline": s["headline"],
                "one_line": s["one_line"],
            }
            for s in found
        ]
    else:
        profile = load(blobs())
        newest = newest_day(entries, datetime.now(zone(profile) if profile else UTC).date())
        rows = [e for e in entries if not past or e["date"] < newest]
    return _page(rows, page)


def _page(rows: list[dict[str, Any]], page: int) -> dict[str, Any]:
    pages = max(1, -(-len(rows) // PAGE))
    page = min(max(1, page), pages)
    return {
        "items": rows[(page - 1) * PAGE : page * PAGE],
        "page": page,
        "pages": pages,
        "total": len(rows),
    }


def _liked(page: int) -> dict[str, Any]:
    """The stories the reader likes, each in full, because it outlives its edition."""
    found = _page(library.liked(tables()), page)
    kept = [tables().get("stories", v["story"].rsplit("-", 1)[0], v["story"]) for v in found["items"]]
    stories = [library.without_vector(s) for s in kept if s]
    here = {e["id"] for e in library.index(blobs())}
    return {**found, "items": [{**s, "here": s["edition"] in here} for s in stories], **marks(stories)}


def _edition(edition_id: str) -> dict[str, Any]:
    full = library.edition(blobs(), edition_id)
    if full is None:
        raise HTTPException(404, "There's no edition with that date.")
    return full


@router.get("/editions/{edition_id}")
def one_edition(edition_id: str, who: Reader) -> dict[str, Any]:
    return {"state": "ready", **whole(_edition(edition_id), library.index(blobs()))}


@router.api_route("/editions/{edition_id}/audio.mp3", methods=["GET", "HEAD"])
def audio(edition_id: str, request: Request, who: Reader) -> Response:
    _edition(edition_id)
    return send_file(blobs(), f"editions/{edition_id}/audio.mp3", "audio/mpeg", request)


@router.post("/editions/{edition_id}/opened")
def opened(edition_id: str, who: Owner) -> dict[str, bool]:
    _edition(edition_id)
    now = library.state(blobs())
    if edition_id not in now["opened"]:
        recent = dict(sorted({**now["opened"], edition_id: iso(datetime.now(UTC))}.items())[-60:])
        library.remember(blobs(), opened=recent)
    return {"ok": True}


@router.post("/editions/{edition_id}/position")
def position(edition_id: str, place: Position, who: Owner) -> dict[str, bool]:
    _edition(edition_id)
    now = library.state(blobs())
    recent = dict(sorted({**now["position"], edition_id: round(place.seconds, 1)}.items())[-30:])
    library.remember(blobs(), position=recent)
    return {"ok": True}


@router.post("/build")
async def build(wanted: Build, request: Request, who: Owner) -> dict[str, str]:
    """Build an edition now. Setup uses this for the first one."""
    profile = load(blobs())
    if profile is None:
        raise HTTPException(409, "Set up your brief first.")
    local = datetime.now(zone(profile)).date()
    day = wanted.day or local
    if not local - timedelta(days=7) <= day <= local + timedelta(days=1):
        raise HTTPException(400, "Choose a day from the last week.")
    clock: Scheduler = request.app.state.clock
    return {"id": await clock.build_now(wanted.kind, day)}


@router.get("/progress/{run}")
def run_progress(run: str, who: Reader) -> dict[str, Any]:
    state = progress(run) if parse_stamp(run[:10]) else None
    return state or {"id": run, "status": "waiting", "now": "Getting ready", "done": 0}
