"""Compare voices: the same minute recorded with each pair, and the reader's own sample beside them."""

from __future__ import annotations

import asyncio
import re
from typing import Annotated, Any
from xml.sax.saxutils import escape

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response

from ..agents.client import Foundry, ModelFailed
from ..audio import voice
from ..audio.script import say
from ..profile import Profile
from ..security.signin import Pace, Person, owner
from ..settings import config
from ..store import blobs, tables
from ..store.blobs import read_json, write_json
from ..usage import Usage
from .ranges import send_file
from .votes import needs_profile

router = APIRouter(prefix="/api/voices")
Owner = Annotated[Person, Depends(owner)]
FOLDER = "profile/voices"
MINE_LIMIT = 25_000_000
record_pace = Pace(3, 3600)

# The sample episode's own opening, one story and its ending, so every pair reads the same words.
SAMPLE = [
    ("host", "Good morning, {name}. This is your Daily News Brief for Wednesday, the twenty-third of December."),
    ("guest", "Ten stories, under ten minutes, and then you're done."),
    ("host", "Let's start with the question you'd ask first. Is anything down?"),
    ("guest", "Not on the big AI services. OpenAI, Claude and GitHub all showed normal service this evening."),
    ("host", "Here's one for your unit economics talk. Sarvam AI's numbers are out for the year to March."),
    ("guest", "Forty-five crore rupees of revenue from operations. And three hundred and forty crore spent on computing and infrastructure."),
    ("host", "So the computing bill is more than seven times the revenue."),
    ("guest", "Right. And the net loss was three hundred and sixty-six crore, even with a government grant of about a hundred and four crore."),
    ("host", "That's all ten. If you remember only one, make it the Claude change. Check your JSON before you switch."),
    ("guest", "And once you've parked, like or dislike the stories in the app. That tells us what to bring you next."),
    ("host", "Drive safely, {name}."),
]  # fmt: skip


def lines(profile: Profile) -> list[tuple[str, str]]:
    name = profile["reader"]["first_name"]
    return [(speaker, text.format(name=name)) for speaker, text in SAMPLE]


@router.get("/samples")
def samples(who: Owner) -> dict[str, Any]:
    profile = needs_profile()
    known = read_json(blobs(), f"{FOLDER}/index.json", {})
    chosen = voice.pair(profile["voices"]["pair"])["id"]
    pairs = config("models")["voices"]["pairs"]
    return {
        "script": "\n".join(text for _, text in lines(profile)),
        "items": [
            {
                "id": k,
                "label": pairs[k]["label"],
                "url": f"/api/voices/samples/{k}.mp3",
                "chosen": k == chosen,
                **known[k],
            }
            for k in pairs
            if k in known
        ],
        "missing": sum(k not in known for k in pairs),
        "mine": "/api/voices/samples/mine.mp3" if blobs().stat(f"{FOLDER}/mine.mp3") else None,
    }


@router.post("/samples")
async def record(who: Owner) -> dict[str, Any]:
    """Record the same minute with each pair that has no sample yet. A pair that fails is left out."""
    from ..audio import mix  # slow to load, so only when it's needed

    def tidy(wav: bytes) -> tuple[bytes, float]:
        audio = mix.level(mix.tighten(mix.read_wav(wav)))
        return mix.encode(audio), len(audio) / mix.RATE

    record_pace.check(who.id)
    profile = needs_profile()
    script = lines(profile)
    count = sum(len(text.split()) for _, text in script)
    known: dict[str, Any] = read_json(blobs(), f"{FOLDER}/index.json", {})
    waiting = [name for name in config("models")["voices"]["pairs"] if name not in known]
    ai = Foundry(Usage(tables(), profile, "voices"))
    few = asyncio.Semaphore(3)

    async def one(name: str) -> dict[str, Any] | None:
        voices = voice.pair(name)
        turns = [(voices[speaker], escape(say(text))) for speaker, text in script]
        async with few:
            try:
                mp3, seconds = await asyncio.to_thread(tidy, await ai.speak(turns, voices["family"]))
            except (ModelFailed, ValueError):
                return None
        blobs().write(f"{FOLDER}/{name}.mp3", mp3, "audio/mpeg")
        return {"seconds": round(seconds, 1), "words_per_minute": round(count / seconds * 60)}

    try:
        made = dict(zip(waiting, await asyncio.gather(*map(one, waiting)), strict=True))
    finally:
        await ai.close()
    if waiting and not any(made.values()):
        raise HTTPException(503, "No voice answered. Try again in a few minutes.")
    write_json(
        blobs(), f"{FOLDER}/index.json", known | {name: facts for name, facts in made.items() if facts}
    )
    return samples(who)


@router.put("/samples/mine")
async def add_mine(request: Request, who: Owner) -> dict[str, Any]:
    data = await request.body()
    if len(data) > MINE_LIMIT:
        raise HTTPException(413, "That file is over 25 MB.")
    if not (data[:3] == b"ID3" or data[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2")):
        raise HTTPException(422, "That isn't an MP3 file.")
    blobs().write(f"{FOLDER}/mine.mp3", data, "audio/mpeg")
    return samples(who)


@router.api_route("/samples/{name}.mp3", methods=["GET", "HEAD"])
def play(name: str, request: Request, who: Owner) -> Response:
    if not re.fullmatch(r"[a-z0-9-]{2,20}", name):
        raise HTTPException(404, "Not found")
    return send_file(blobs(), f"{FOLDER}/{name}.mp3", "audio/mpeg", request)
