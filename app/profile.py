"""The reader's profile: who they are, what they follow and when they want it.

It's one small document. The setup screen writes it, Settings edits it, and it can be exported
and imported as a file. Every save keeps the version before it.
"""

from __future__ import annotations

import copy
from datetime import UTC, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import jsonschema
import yaml

from .agents.client import schema
from .settings import ROOT, config
from .store.blobs import Blobs, read_json, write_json

NAME = "profile/profile.json"
Profile = dict[str, Any]
DAY_NAMES = {"mon": "Monday", "tue": "Tuesday", "wed": "Wednesday", "thu": "Thursday", "fri": "Friday", "sat": "Saturday", "sun": "Sunday"}  # fmt: skip
DAYS = tuple(DAY_NAMES)


class BadProfile(ValueError):
    """The profile has a mistake. The message says where."""


def example() -> Profile:
    """The neutral profile in the repo. It also fills in anything a newer version added."""
    return yaml.safe_load((ROOT / "profile.example.yaml").read_text(encoding="utf-8"))


def fill(profile: Profile) -> Profile:
    """Add settings that are missing, without touching anything the reader chose."""
    base = example()
    full = copy.deepcopy(profile)
    for part in ("schedule", "edition", "alerts", "learning", "talk", "limits", "voices", "sources"):
        full[part] = {**base[part], **(full.get(part) or {})}
    full.setdefault("version", 1)
    full.setdefault("services", [])
    return full


def check(profile: Profile) -> Profile:
    try:
        jsonschema.validate(profile, schema("profile"))
        ZoneInfo(profile["reader"]["timezone"])
    except jsonschema.ValidationError as problem:
        where = " > ".join(str(p) for p in problem.absolute_path) or "the top level"
        raise BadProfile(f"{where}: {problem.message[:200]}") from None
    except (KeyError, ValueError) as problem:
        raise BadProfile(f"reader > timezone: {problem}") from None
    names = [t["id"] for t in profile["topics"]]
    if len(names) != len(set(names)):
        raise BadProfile("topics: two topics have the same ID")
    return profile


def load(blobs: Blobs) -> Profile | None:
    """The saved profile, or None when this copy hasn't been set up yet."""
    saved = read_json(blobs, NAME)
    return fill(saved) if saved else None


def save(blobs: Blobs, profile: Profile) -> Profile:
    full = check(fill(profile))
    before = blobs.read(NAME)
    if before:
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")
        blobs.write(f"profile/versions/{stamp}.json", before, "application/json")
    write_json(blobs, NAME, full)
    return full


# --- Reading it --------------------------------------------------------------------------------


def zone(profile: Profile) -> ZoneInfo:
    return ZoneInfo(profile["reader"]["timezone"])


def clock(text: str) -> time:
    hour, minute = text.split(":")
    return time(int(hour), int(minute))


def at(profile: Profile, day: Any, text: str) -> datetime:
    """A time of day in the reader's zone, on a given date."""
    return datetime.combine(day, clock(text), zone(profile))


def topic(profile: Profile, topic_id: str) -> dict[str, Any]:
    return next((t for t in profile["topics"] if t["id"] == topic_id), {"id": topic_id, "name": topic_id})


def followed(profile: Profile) -> set[str]:
    names = {n for t in profile["topics"] for n in t.get("follow", [])}
    return names | {s["name"] for s in profile["services"]}


def sources(profile: Profile) -> list[dict[str, Any]]:
    """The shared list, with the reader's own additions and without what they removed."""
    own = profile["sources"]
    removed = set(own.get("removed", []))
    known = {t["id"] for t in profile["topics"]}
    shared = [s for s in config("sources")["sources"] if s["id"] not in removed]
    # A copy that doesn't follow Indian politics shouldn't read Indian politics.
    wanted = [s for s in shared if s["topic"] in known or s["topic"] == "discussion"]
    return wanted + [s for s in own.get("added", []) if s["id"] not in removed]


def describe(profile: Profile) -> str:
    """The reader and their topics, in the form the prompts expect."""
    lines = [
        f"Reader: {profile['reader']['role'].strip()}",
        f"A story is useful when: {profile['reader']['useful_when'].strip()}",
        "Topics:",
    ]
    for t in profile["topics"]:
        low, high = t["stories"]
        follow = f" Follows: {', '.join(t['follow'])}." if t.get("follow") else ""
        note = f" Note: {t['note']}" if t.get("note") else ""
        lines.append(f"- {t['id']} ({t['name']}), {low} to {high} stories.{follow}{note}")
    services = ", ".join(s["name"] for s in profile["services"])
    lines.append(f"Services the reader depends on: {services or 'none listed'}")
    return "\n".join(lines)


def edition_days(profile: Profile) -> set[int]:
    return {DAYS.index(d) for d in profile["schedule"]["edition_days"]}


def comes(profile: Profile) -> str:
    """When the brief is ready, in words: "every day by 8:30 am". Nothing while it's paused."""
    days = sorted(edition_days(profile))
    if not days:
        return ""
    names = [DAY_NAMES[DAYS[d]] for d in days]
    often = f"on {' and '.join(filter(None, (', '.join(names[:-1]), names[-1])))}"
    if len(days) == 7:
        often = "every day"
    elif days == [0, 1, 2, 3, 4]:
        often = "every weekday"
    ready = clock(profile["schedule"]["ready_by"])
    return f"{often} by {ready.hour % 12 or 12}:{ready:%M} {'am' if ready.hour < 12 else 'pm'}"


def last_edition_day(profile: Profile, day: Any) -> Any:
    """The scheduled edition before this day, so Monday looks back to Friday."""
    wanted = edition_days(profile) or set(range(7))
    back = day - timedelta(days=1)
    while back.weekday() not in wanted:
        back -= timedelta(days=1)
    return back
