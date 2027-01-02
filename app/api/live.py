"""Talk to the brief.

The browser sends its connection offer here, and the app starts the session with its own identity,
so no key or token ever reaches the browser. Sound goes straight between the browser and Foundry.
When the voice needs a fact or an action, it hands the work to this app.

The limits are kept here too: silence, minutes in a session and minutes in a day.
"""

from __future__ import annotations

import asyncio
import json
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Annotated, Any

import websockets
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ..agents.client import RESOURCE_SCOPE, Foundry, ModelFailed, prompt
from ..profile import Profile, topic, zone
from ..security.signin import Pace, Person, owner
from ..settings import config, settings
from ..store import blobs, library, tables
from ..telemetry import log
from ..usage import Usage
from .ask import answer
from .votes import cast, keep, needs_profile

router = APIRouter(prefix="/api/live")
Owner = Annotated[Person, Depends(owner)]
starts = Pace(6, 300)


class Offer(BaseModel):
    sdp: str = Field(min_length=20, max_length=60_000)
    edition: str = Field(default="", max_length=20)


class Work(BaseModel):
    said: str = Field(max_length=1000)
    before: list[str] = Field(default_factory=list, max_length=12)
    playing: str = Field(default="", max_length=60)


@dataclass
class Session:
    id: str
    profile: Profile
    edition: dict[str, Any]
    started: float = field(default_factory=time.monotonic)
    active: float = field(default_factory=time.monotonic)
    pending: dict[str, Any] | None = None
    over: bool = False


SESSIONS: dict[str, Session] = {}
_watchers: set[asyncio.Task[None]] = set()


def minutes_today(usage: Usage) -> float:
    return sum(r.get("minutes", 0) for r in tables().rows("usage", usage.today()) if r["step"] == "talk")


@router.post("/session")
async def start(offer: Offer, who: Owner) -> dict[str, Any]:
    starts.check(who.id)
    profile = needs_profile()
    usage = Usage(tables(), profile, "talk")
    left = profile["talk"]["minutes_per_day"] - minutes_today(usage)
    if left < 0.5:
        raise HTTPException(429, "You've used today's talk time. It starts again tomorrow.")
    if why := usage.refusal("talk"):
        raise HTTPException(429, why)
    latest = library.newest(library.index(blobs()))
    edition = library.edition(blobs(), offer.edition or (latest["id"] if latest else ""))
    if edition is None:
        raise HTTPException(409, "There's no edition to talk about yet.")
    listed = "\n".join(f"{s['position']}. {s['headline']}" for s in edition["stories"])
    today = datetime.now(UTC).astimezone(zone(profile))
    instructions = (
        f"{prompt('talk')[1]}\n\nReader's first name: {profile['reader']['first_name']}. Today: {today:%A, %d %B}.\n"
        f"Is anything down? {edition['status']['text']}\nStories:\n{listed}"
    )
    ai = Foundry(usage, waits=(1,))
    try:
        session_id, sdp = await ai.live_session(offer.sdp, instructions, "marin")
    except ModelFailed as problem:
        log.warning("TALK_FAILED %s", problem)
        raise HTTPException(503, "Talk couldn't start. Try again in a minute.") from None
    finally:
        await ai.close()
    session = SESSIONS[session_id] = Session(session_id, profile, edition)
    most = min(left, profile["talk"]["minutes_per_session"])
    task = asyncio.create_task(watch(session, usage, most * 60, profile["talk"]["silence_seconds"]))
    _watchers.add(task)
    task.add_done_callback(_watchers.discard)
    return {
        "id": session_id,
        "sdp": sdp,
        "minutes": round(most, 1),
        "silence_seconds": profile["talk"]["silence_seconds"],
    }


async def watch(session: Session, usage: Usage, most: float, silence: float) -> None:
    """Follow a session from the server, end it on time, and record what it used."""
    host = settings().foundry_endpoint.replace("https://", "").replace(".cognitiveservices.", ".openai.")
    url = f"wss://{host}/openai/v1/live/sessions/{session.id}/attach"
    ai = Foundry(usage)
    seconds, closing = 0.0, 0.0
    try:
        headers = {"Authorization": f"Bearer {await ai.token(RESOURCE_SCOPE)}"}
        async with websockets.connect(url, additional_headers=headers, max_size=None) as line:
            while True:
                now = time.monotonic()
                if not closing and (
                    session.over or now - session.started > most or now - session.active > silence
                ):
                    await line.send(json.dumps({"type": "session.close"}))
                    closing = now
                if closing and now - closing > 15:
                    break
                try:
                    event = json.loads(await asyncio.wait_for(line.recv(), 2))
                except TimeoutError:
                    continue
                if event["type"].endswith("transcript.delta"):
                    session.active = time.monotonic()
                if event["type"] == "session.closed":
                    seconds = float((event.get("usage") or {}).get("seconds", 0))
                    break
    except (websockets.WebSocketException, OSError) as problem:
        log.info("TALK_LINE_CLOSED %s", type(problem).__name__)
    finally:
        await ai.close()
        SESSIONS.pop(session.id, None)
        minutes = (seconds or time.monotonic() - session.started) / 60
        usage.add(
            "talk", minutes * config("prices")["per_talk_minute"], model="gpt-live", minutes=round(minutes, 2)
        )
        log.info("TALK_ENDED minutes=%.1f", minutes)


@router.post("/{session_id}/end")
def end(session_id: str, who: Owner) -> dict[str, bool]:
    if session := SESSIONS.get(session_id):
        session.over = True
    return {"ok": True}


# --- The work behind the voice -------------------------------------------------------------------


@router.post("/{session_id}/work")
async def work(session_id: str, asked: Work, who: Owner) -> dict[str, Any]:
    """Do what the reader asked, and return what the voice should say."""
    session = SESSIONS.get(session_id)
    if session is None:
        raise HTTPException(404, "This talk has ended.")
    session.active = time.monotonic()
    stories = session.edition["stories"]
    listed = [f"{s['position']}. [{s['topic']}] {s['headline']}" for s in stories]
    playing = next((s["position"] for s in stories if s["id"] == asked.playing), 0)
    waiting = session.pending["words"] if session.pending else "nothing"
    facts = (
        f"Stories:\n{chr(10).join(listed)}\nPlaying now: story {playing or 'none'}\nWaiting for a yes to: {waiting}\n"
        f"Earlier: {asked.before[-6:]}\nThe reader just said: {asked.said}"
    )
    ai = Foundry(Usage(tables(), session.profile, "talk"), waits=(1,))
    try:
        wish = await ai.ask("talk-intent", facts)
    except ModelFailed:
        return {"say": "Sorry, I couldn't do that just now. Try once more.", "links": [], "action": None}
    finally:
        await ai.close()
    story = next((s for s in stories if s["position"] == wish["story"]), None)
    if story is None and wish["intent"] in ("more", "like", "dislike", "save"):
        story = next((s for s in stories if s["position"] == playing), None)
    return await act(session, wish, story, asked.said)


async def act(
    session: Session, wish: dict[str, Any], story: dict[str, Any] | None, said: str
) -> dict[str, Any]:
    intent = wish["intent"]
    pending, session.pending = session.pending, None
    if intent == "yes" and pending:
        cast(pending["story"], pending["vote"], pending["reason"], "talk")
        return _say("Done.", {"type": "voted", "story": pending["story"], "vote": pending["vote"]})
    if intent == "no" and pending:
        return _say("Okay, I've left it as it was.")
    if intent in ("like", "dislike"):
        if story is None:
            return _say("Which story do you mean? You can give me its number.")
        words = f"{intent} story {story['position']}, {story['headline']}"
        session.pending = {"story": story["id"], "vote": intent, "reason": wish["reason"], "words": words}
        return _say(f"Shall I mark this as one you {intent}: {story['headline']}?")
    if intent == "save":
        if story is None:
            return _say("Which story should I save?")
        from .votes import Save

        keep(Save(story=story["id"]), Person("talk", "", "", True))
        return _say(f"Saved story {story['position']}.", {"type": "saved", "story": story["id"]})
    if intent == "play" and story:
        return _say(f"Playing story {story['position']}.", {"type": "play", "story": story["id"]})
    moves = {
        "next": "Next story.",
        "previous": "Going back one.",
        "pause": "Paused.",
        "resume": "Carrying on.",
    }
    if intent in moves:
        return _say(moves[intent], {"type": intent})
    if intent == "skip_topic":
        name = topic(session.profile, wish["topic"])["name"]
        return _say(
            f"Okay, I'll skip {name} in this episode.", {"type": "skip_topic", "topic": wish["topic"]}
        )
    if intent == "stop":
        session.over = True
        return _say("Goodbye.", {"type": "stop"})
    full = story and tables().get("stories", session.edition["id"], story["id"])
    found = await answer(wish["question"] or said, session.profile, spoken=True, story=full)
    return {"say": found["answer"], "links": found["links"], "action": None}


def _say(words: str, action: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"say": words, "links": [], "action": action}
