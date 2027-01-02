"""Weekly reads: each week's list, the ones the reader likes, and their podcasts.

A list is one file, named by the day it was made, and it stays a year. A read the reader likes is
copied to its own row, which nothing deletes, so it outlives its list. A read's ID starts with its
list's day, so either can be found from the ID alone.
"""

from __future__ import annotations

import re
from collections import Counter
from datetime import UTC, date, datetime, timedelta
from typing import Any

from ..news.dates import iso, parse_stamp
from ..settings import config
from .blobs import Blobs, read_json, write_json
from .models import clean_url, short_id
from .tables import Tables

INDEX = "reads/index.json"
FINDING = "runs/reads.json"  # how far the search for a new list has got
TABLE = "reads"
SEEN = 3000  # addresses to remember, so a read never comes back in a later week
STUCK = timedelta(minutes=10)  # no step of the search takes this long, so it must have stopped
Read = dict[str, Any]


def read_id(day: date, url: str) -> str:
    return f"{day.isoformat()}-{short_id(clean_url(url))[:8]}"


def index(blobs: Blobs) -> dict[str, Any]:
    """The days that have a list, newest first, and every address listed so far."""
    return {"weeks": [], "seen": [], **read_json(blobs, INDEX, {})}


def week(blobs: Blobs, day: str) -> list[Read]:
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", day):
        return []
    return read_json(blobs, f"reads/{day}.json", [])


def publish(blobs: Blobs, day: date, reads: list[Read]) -> None:
    """Save a list, and only then point to it, so nobody ever sees half of one."""
    write_json(blobs, f"reads/{day.isoformat()}.json", reads)
    known = index(blobs)
    weeks = sorted({*known["weeks"], day.isoformat()}, reverse=True)
    seen = [*known["seen"], *(short_id(clean_url(r["url"])) for r in reads)]
    write_json(blobs, INDEX, {"weeks": weeks, "seen": list(dict.fromkeys(seen))[-SEEN:]})


def site(source: dict[str, Any]) -> str:
    """Whose site a source is. Blogs with one owner count as one site."""
    return str(source.get("owner", source["name"]))


def gaps(have: list[Read]) -> tuple[dict[str, int], set[str]]:
    """What a list still lacks: empty places by group, and sites that always get one but have none."""
    groups = config("reads")["groups"]
    sources = [s for g in groups for s in g["sources"]]
    whose = {s["name"]: site(s) for s in sources}
    missing = {site(s) for s in sources if s.get("always")} - {whose.get(r["publisher"], "") for r in have}
    if len(have) >= sum(g["places"] for g in groups):
        return {}, missing
    taken = Counter(r["group"] for r in have)
    return {g["id"]: g["places"] - taken[g["id"]] for g in groups if g["places"] > taken[g["id"]]}, missing


def find(blobs: Blobs, tables: Tables, wanted: str) -> Read | None:
    if not re.fullmatch(r"\d{4}-\d\d-\d\d-[0-9a-f]{8}", wanted):
        return None
    liked = tables.get(TABLE, "liked", wanted)
    return liked or next((r for r in week(blobs, wanted[:10]) if r["id"] == wanted), None)


def set_finding(blobs: Blobs, words: str, status: str = "running") -> None:
    write_json(blobs, FINDING, {"status": status, "now": words, "saved": iso(datetime.now(UTC))})


def finding(blobs: Blobs) -> str:
    """What the search for a new list is doing, or nothing when there isn't one."""
    state = read_json(blobs, FINDING) or {"status": "", "saved": ""}
    saved = parse_stamp(state["saved"])
    running = state["status"] == "running" and saved and datetime.now(UTC) - saved < STUCK
    return state["now"] if running else ""


# --- Reads the reader likes ------------------------------------------------------------------------


def like(tables: Tables, read: Read) -> None:
    now = iso(datetime.now(UTC))
    tables.put(TABLE, "liked", read["id"], {**read, "part": "liked", "liked_at": now})


def unlike(tables: Tables, wanted: str) -> None:
    tables.delete(TABLE, "liked", wanted)


def liked(tables: Tables) -> list[Read]:
    """Every read the reader likes, latest first."""
    return sorted(tables.rows(TABLE, "liked"), key=lambda r: r["liked_at"], reverse=True)


# --- Podcasts of reads -----------------------------------------------------------------------------


def podcast(tables: Tables, wanted: str) -> dict[str, Any] | None:
    """A read's podcast. Its state is "making", "ready" or "failed"."""
    return tables.get(TABLE, "podcast", wanted)


def set_podcast(tables: Tables, wanted: str, **facts: Any) -> None:
    row = {"id": wanted, "part": "podcast", "now": "", "problem": "", **facts}
    tables.put(TABLE, "podcast", wanted, row)


def podcasts(tables: Tables, most: int | None = None) -> list[dict[str, Any]]:
    """Finished podcasts, newest first. All of them, unless "most" says how many."""
    ready = [r for r in tables.rows(TABLE, "podcast") if r["state"] == "ready"]
    return sorted(ready, key=lambda r: r["ready_at"], reverse=True)[:most]


def folder(wanted: str) -> str:
    return f"reads/{wanted}"


# --- Clearing up -----------------------------------------------------------------------------------


def forget_old(blobs: Blobs, tables: Tables, today: date) -> None:
    """Drop lists older than a year, and the podcasts of any read in them that wasn't liked."""
    oldest = (today - timedelta(days=config("reads")["kept_days"])).isoformat()
    known = index(blobs)
    old = [w for w in known["weeks"] if w < oldest]
    if old:
        write_json(blobs, INDEX, {**known, "weeks": [w for w in known["weeks"] if w >= oldest]})
        for day in old:
            blobs.delete(f"reads/{day}.json")
    safe = {r["id"] for r in tables.rows(TABLE, "liked")}
    for row in tables.rows(TABLE, "podcast"):
        if row["id"][:10] < oldest and row["id"] not in safe:
            for name in blobs.list(folder(row["id"]) + "/"):
                blobs.delete(name)
            tables.delete(TABLE, "podcast", row["id"])
