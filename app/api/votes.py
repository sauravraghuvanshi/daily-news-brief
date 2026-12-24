"""Votes, saved links and what the app has learned from them."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ..news.dates import iso
from ..news.score import Taste
from ..profile import Profile, load, save
from ..profile import sources as active_sources
from ..security.signin import Person, owner, reader
from ..settings import config
from ..store import blobs, library, tables

router = APIRouter(prefix="/api")
Reader = Annotated[Person, Depends(reader)]
Owner = Annotated[Person, Depends(owner)]


class Vote(BaseModel):
    story: str = Field(max_length=60)
    vote: str = Field(pattern="^(like|dislike|skip|replay)$")
    reason: str = Field(default="", pattern="^(|not_for_me|already_knew|too_basic|distrust_source)$")
    source: str = Field(default="app", pattern="^(app|talk)$")


class Save(BaseModel):
    story: str = Field(max_length=60)


class TasteEdit(BaseModel):
    key: str = Field(max_length=200)
    action: str = Field(pattern="^(pause|resume|delete)$")


class Answer(BaseModel):
    accept: bool


def find_story(story_id: str) -> dict[str, Any]:
    edition_id = story_id.rsplit("-", 1)[0]
    story = tables().get("stories", edition_id, story_id)
    if story is None:
        raise HTTPException(404, "That story isn't here any more.")
    return story


def needs_profile() -> Profile:
    profile = load(blobs())
    if profile is None:
        raise HTTPException(409, "Set up your brief first.")
    return profile


def cast(story_id: str, vote: str, reason: str = "", source: str = "app") -> dict[str, Any]:
    """Save a vote with the features it teaches. A new vote on a story replaces the old one."""
    story = find_story(story_id)
    first = next((s for s in story["sources"]), {"publisher": ""})
    row = {
        "story": story_id,
        "vote": vote,
        "reason": reason if vote == "dislike" else "",
        "from": source,
        "at": iso(datetime.now(UTC)),
        "headline": story["headline"],
        "features": {
            "topic": story["topic"],
            "company": story.get("company", ""),
            "kind": story["kind"],
            "source": first["publisher"],
        },
    }
    # Skips and replays are kept apart, so they never overwrite a real vote.
    key = story_id if vote in ("like", "dislike") else f"{story_id}-{vote}"
    tables().put("votes", "vote", key, row)
    return row


@router.post("/votes")
def vote(asked: Vote, who: Owner) -> dict[str, Any]:
    if asked.vote in ("skip", "replay") and not needs_profile()["learning"]["learn_from_skips"]:
        return {"ok": True, "counted": False}
    cast(asked.story, asked.vote, asked.reason, asked.source)
    return {"ok": True, "counted": True}


@router.delete("/votes/{story_id}")
def undo_vote(story_id: str, who: Owner) -> dict[str, bool]:
    row = tables().get("votes", "vote", story_id)
    if row:
        tables().put("votes", "vote", story_id, {**row, "undone": True})
    return {"ok": True}


# --- Saved links ---------------------------------------------------------------------------------


@router.get("/saved")
def saved(who: Reader) -> dict[str, Any]:
    rows = sorted(tables().rows("saved", "saved"), key=lambda r: r["at"], reverse=True)
    return {"items": rows, "text": "\n\n".join(f"{r['title']}\n{r['url']}" for r in rows)}


@router.post("/saved")
def keep(asked: Save, who: Owner) -> dict[str, bool]:
    story = find_story(asked.story)
    first = story["sources"][0]
    row = {"story": asked.story, "edition": story["edition"], "title": story["headline"], "url": first["url"],
           "publisher": first["publisher"], "at": iso(datetime.now(UTC))}  # fmt: skip
    tables().put("saved", "saved", asked.story, row)
    return {"ok": True}


@router.delete("/saved/{story_id}")
def forget(story_id: str, who: Owner) -> dict[str, bool]:
    tables().delete("saved", "saved", story_id)
    return {"ok": True}


# --- My taste ------------------------------------------------------------------------------------


@router.get("/taste")
def my_taste(who: Reader) -> dict[str, Any]:
    profile = needs_profile()
    memory = library.state(blobs())
    votes = tables().rows("votes", "vote")
    learned = Taste(votes, memory["taste"], profile, datetime.now(UTC)).sentences(profile)
    hidden = set(memory["taste"]["deleted"])
    health = {r["id"]: r for r in tables().rows("sources", "source")}
    own = {s["id"] for s in profile["sources"]["added"]}
    rows = []
    for source in active_sources(profile):
        seen = health.get(source["id"], {})
        rows.append(
            {
                "id": source["id"], "name": source["name"], "topics": source.get("topics") or [source["topic"]],
                "layer": source["layer"],
                "url": source.get("page") or source["url"], "own": source["id"] in own, "ok": seen.get("ok", True),
                "newest": seen.get("newest", ""), "failed_days": seen.get("failed_days", 0), "problem": seen.get("problem", ""),
            }
        )  # fmt: skip
    shared = {s["id"]: s["name"] for s in config("sources")["sources"]}
    removed = [{"id": i, "name": shared[i]} for i in profile["sources"]["removed"] if i in shared]
    return {
        "learned": [item for item in learned if item["key"] not in hidden],
        "suggestions": memory["suggestions"],
        "topics": profile["topics"],
        "sources": rows,
        "removed": removed,
        "votes_needed": profile["learning"]["votes_needed"],
    }


@router.patch("/taste")
def edit_taste(asked: TasteEdit, who: Owner) -> dict[str, bool]:
    now = library.state(blobs())["taste"]
    paused, deleted = set(now["paused"]), set(now["deleted"])
    if asked.action == "resume":
        paused.discard(asked.key)
    elif asked.action == "pause":
        paused.add(asked.key)
    else:
        # Undo every vote that taught this, so it can be learned afresh later.
        feature, _, name = asked.key.partition("|")
        for row in tables().rows("votes", "vote"):
            if row["features"].get(feature) == name and not row.get("undone"):
                features = {**row["features"], feature: ""}
                suffix = "" if row["vote"] in ("like", "dislike") else f"-{row['vote']}"
                tables().put("votes", "vote", row["story"] + suffix, {**row, "features": features})
        paused.discard(asked.key)
    library.remember(blobs(), taste={"paused": sorted(paused), "deleted": sorted(deleted)})
    return {"ok": True}


@router.post("/suggestions/{suggestion_id}")
def answer_suggestion(suggestion_id: str, asked: Answer, who: Owner) -> dict[str, bool]:
    """Nothing changes until the reader says yes."""
    waiting = library.state(blobs())["suggestions"]
    found = next((s for s in waiting if s["id"] == suggestion_id), None)
    if found is None:
        raise HTTPException(404, "That suggestion has gone.")
    if asked.accept:
        save(blobs(), apply(needs_profile(), found))
    library.remember(blobs(), suggestions=[s for s in waiting if s["id"] != suggestion_id])
    return {"ok": True}


def apply(profile: Profile, suggestion: dict[str, Any]) -> Profile:
    change, target = suggestion["change"], suggestion["target"]
    if change == "drop_source":
        ids = [s["id"] for s in active_sources(profile) if s["name"].lower() == target.lower()]
        profile["sources"]["removed"] = sorted({*profile["sources"]["removed"], *ids})
        return profile
    for item in profile["topics"]:
        follow = item.get("follow", [])
        if change == "unfollow":
            item["follow"] = [n for n in follow if n.lower() != target.lower()]
        elif target.lower() in (item["id"], item["name"].lower()) and change in ("more", "less"):
            low, high = item["stories"]
            step = 1 if change == "more" else -1
            item["stories"] = [max(0, low + (step if step < 0 else 0)), min(5, max(0, high + step))]
    if change == "follow" and profile["topics"]:
        votes = [
            v
            for v in tables().rows("votes", "vote")
            if v["features"].get("company", "").lower() == target.lower()
        ]
        home = votes[-1]["features"]["topic"] if votes else profile["topics"][0]["id"]
        for item in profile["topics"]:
            if item["id"] == home and target not in item.get("follow", []):
                item["follow"] = [*item.get("follow", []), target]
    return profile
