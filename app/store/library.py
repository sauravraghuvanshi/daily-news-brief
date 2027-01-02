"""The library of editions, and the small facts the app remembers between runs.

Publishing is one switch: the whole edition is saved first, and only then does the index point to
it. So nobody ever sees half an edition.
"""

from __future__ import annotations

import re
from datetime import UTC, date, datetime, timedelta
from typing import Any

from .blobs import Blobs, read_json, write_json
from .tables import Tables

INDEX = "editions/index.json"
STATE = "profile/state.json"
Edition = dict[str, Any]

WEEKLY_CHECK = "profile/weekly_check.json"  # what Sunday's check found
KEPT_DAYS = 365  # editions and stories. infra/modules/storage.bicep deletes the files after the same time


def edition_id(kind: str, day: date) -> str:
    return day.isoformat() if kind == "daily" else f"{day.isoformat()}-{kind}"


def index(blobs: Blobs) -> list[dict[str, Any]]:
    """Published editions, newest first."""
    return read_json(blobs, INDEX, [])


def newest(entries: list[dict[str, Any]], today: date | None = None) -> dict[str, Any] | None:
    """The edition the app opens with. A day can have two, and its brief comes before its weekly review."""
    past = [e for e in entries if today is None or e["date"] <= today.isoformat()]
    return min((e for e in past if e["date"] == past[0]["date"]), key=lambda e: e["kind"], default=None)


def edition(blobs: Blobs, edition_id: str) -> Edition | None:
    if not re.fullmatch(r"\d{4}-\d\d-\d\d(-weekly)?", edition_id):
        return None
    return read_json(blobs, f"editions/{edition_id}/edition.json")


def publish(blobs: Blobs, tables: Tables, full: Edition) -> None:
    write_json(blobs, f"editions/{full['id']}/edition.json", without_vectors(full))
    for story in full["stories"]:
        tables.put("stories", full["id"], story["id"], story)
    entry = {
        "id": full["id"],
        "date": full["date"],
        "kind": full["kind"],
        "ready_at": full["ready_at"],
        "headlines": [s["headline"] for s in full["stories"][:3]],
        "stories": len(full["stories"]),
        "seconds": (full.get("audio") or {}).get("seconds", 0),
    }
    entries = [e for e in index(blobs) if e["id"] != full["id"] and e["date"] >= oldest(full["date"])] + [
        entry
    ]
    entries.sort(key=lambda e: (e["date"], e["kind"]), reverse=True)
    write_json(blobs, INDEX, entries)


def without_vector(story: dict[str, Any]) -> dict[str, Any]:
    """Vectors help find similar stories. They'd only weigh down the page."""
    return {k: v for k, v in story.items() if k not in ("vector", "companies")}


def without_vectors(full: Edition) -> Edition:
    return {**full, "stories": [without_vector(s) for s in full["stories"]]}


def oldest(day: str) -> str:
    """The first day whose editions are still here on this day."""
    return (date.fromisoformat(day) - timedelta(days=KEPT_DAYS)).isoformat()


def liked(tables: Tables) -> list[dict[str, Any]]:
    """The reader's likes, newest story first. A story's ID starts with its date."""
    votes = [v for v in tables.rows("votes", "vote") if v["vote"] == "like" and not v.get("undone")]
    return sorted(votes, key=lambda v: v["story"], reverse=True)


def forget_old(tables: Tables, today: date) -> None:
    """Drop stories older than a year. One that the reader likes stays for good, without its edition."""
    safe = {v["story"] for v in liked(tables)}
    for story in tables.rows("stories", until=oldest(today.isoformat())):
        if story["id"] not in safe:
            tables.delete("stories", story["edition"], story["id"])


def recent_stories(tables: Tables, day: date, days: int) -> list[dict[str, Any]]:
    since = (day - timedelta(days=days)).isoformat()
    return [s for s in tables.rows("stories", since=since) if s["edition"][:10] < day.isoformat()]


def correct(blobs: Blobs, tables: Tables, story: dict[str, Any], correction: dict[str, Any]) -> None:
    """Fix a published story where it stands, and mark the change."""
    fixed = {**story, "corrected": correction}
    for name in ("headline", "summary", "one_line", "why_it_matters"):
        if correction["wrong"] and correction["wrong"] in fixed[name]:
            fixed[name] = fixed[name].replace(correction["wrong"], correction["right"])
    tables.put("stories", story["edition"], story["id"], fixed)
    full = edition(blobs, story["edition"])
    if full:
        full["stories"] = [without_vector(fixed) if s["id"] == story["id"] else s for s in full["stories"]]
        write_json(blobs, f"editions/{story['edition']}/edition.json", full)


def find_stories(tables: Tables, query: str, limit: int = 5, days: int = KEPT_DAYS) -> list[dict[str, Any]]:
    """Stories that share the most words with a question, newest first when they tie."""
    from ..news.clean import words

    wanted = words(query)
    if not wanted:
        return []
    since = (datetime.now(UTC).date() - timedelta(days=days)).isoformat()
    scored = []
    for story in tables.rows("stories", since=since):
        head = words(f"{story['headline']} {story.get('company', '')}")
        body = words(
            f"{story['summary']} {story['one_line']} {' '.join(s['publisher'] for s in story['sources'])}"
        )
        hits = 2 * len(wanted & head) + len(wanted & body)
        if hits:
            scored.append((hits, story["edition"], story))
    scored.sort(key=lambda row: (row[0], row[1]), reverse=True)
    return [story for _, _, story in scored[:limit]]


# --- What the app remembers ----------------------------------------------------------------------


def state(blobs: Blobs) -> dict[str, Any]:
    base = {
        "link_version": 1,
        "opened": {},  # edition ID -> when it was first read or played
        "position": {},  # where the reader stopped listening
        "taste": {"paused": [], "deleted": []},
        "suggestions": [],
        "readers": [],  # other people who may read and listen
        "runs": [],  # how long recent runs took, in minutes
    }
    return {**base, **read_json(blobs, STATE, {})}


def remember(blobs: Blobs, **changes: Any) -> dict[str, Any]:
    now = {**state(blobs), **changes}
    write_json(blobs, STATE, now)
    return now
