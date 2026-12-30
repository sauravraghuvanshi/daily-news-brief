"""Record a script, listen back, and record again anything that came out wrong."""

from __future__ import annotations

import asyncio
from collections import Counter
from collections.abc import Awaitable
from typing import TYPE_CHECKING, Any
from xml.sax.saxutils import escape

from ..agents.client import Foundry, ModelFailed
from ..news import facts
from ..settings import config
from ..telemetry import log, step
from .script import OWN_VIEW, Line, say

if TYPE_CHECKING:
    from . import mix

MOST_DIFFERENT = 0.05
TRIES = 2
PACE = {"hd": 185, "mai": 160}  # words a minute, measured for each voice family


class NoVoice(Exception):
    """No voice could record this episode."""


def pair(name: str) -> dict[str, str]:
    voices = config("models")["voices"]
    chosen = name if name in voices["pairs"] else voices["default"]
    return {"id": chosen, **voices["pairs"][chosen]}


def backup_for(name: str) -> dict[str, str]:
    """A pair from the other voice family, so one family failing can't silence the brief."""
    voices = config("models")["voices"]
    family = pair(name)["family"]
    other = voices["backup"] if voices["pairs"][voices["backup"]]["family"] != family else voices["default"]
    return pair(other)


def first_difference(script: str, heard: str) -> str:
    """A few words around the first mismatch, to help find a name the voices get wrong."""
    a, b = facts.spoken(script), facts.spoken(heard)
    for number, (left, right) in enumerate(zip(a, b, strict=False)):
        if left != right:
            return f"{' '.join(a[number : number + 4])} / {' '.join(b[number : number + 4])}"
    return ""


def compare(script: str, heard: str) -> tuple[float, list[str]]:
    """The share of words that differ, and any number in the script that wasn't heard.

    A listener may write "340 crore" or "300 and 40 crore" for the same sound, so a number counts as
    heard when either reading has it.
    """
    plain, other = _compare(script, heard), _compare(script, facts.as_heard(heard))
    return min(plain[0], other[0]), [number for number in plain[1] if number in other[1]]


def _compare(script: str, heard: str) -> tuple[float, list[str]]:
    skip = {word for name in config("pronunciation")["names"] for word in facts.spoken(name)}
    skip |= {word for sounds in config("pronunciation")["names"].values() for word in facts.spoken(sounds)}
    a = [w for w in facts.spoken(script) if w not in skip]
    b = [w for w in facts.spoken(heard) if w not in skip]
    row = list(range(len(b) + 1))
    for i, left in enumerate(a, 1):
        before, row[0] = row[0], i
        for j, right in enumerate(b, 1):
            before, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, before + (left != right))
    # Small words such as "one" are often misheard and never matter. Real amounts must be there. The
    # digits in a product's name aren't one, and a name can be misheard.
    firm = {f"{x.value:.6g}" for x in facts.amounts(facts.without_versions(script)) if not x.soft}
    said = Counter(
        w for w in a if w.startswith("#") and w.lstrip("#").rstrip("abcdefghijklmnopqrstuvwxyz%") in firm
    )
    got = Counter(w for w in b if w.startswith("#"))
    # A currency can be heard in another place in the sentence, so compare the values alone.
    plain = Counter(w.strip("#abcdefghijklmnopqrstuvwxyz%") for w in got.elements())
    missing = [w for w in said if w.lstrip("#").rstrip("abcdefghijklmnopqrstuvwxyz%") not in plain]
    return row[-1] / max(1, len(a)), missing


async def record_story(ai: Foundry, story: str, lines: list[Line], voices: dict[str, str]) -> mix.Part | None:
    """Record one story and check it by ear. None means it never came out right."""
    from . import mix  # slow to load, and the pages don't need it

    turns = [(voices[line["speaker"]], escape(say(line["text"]))) for line in lines]
    script = " ".join(say(line["text"]) for line in lines)
    # In a few short lines, one name heard differently is already a large share.
    count = len(script.split())
    good, fair = max(MOST_DIFFERENT, 3 / count), max(0.12, 5 / count)
    for attempt in range(1, TRIES + 1):
        audio = mix.tighten(mix.read_wav(await ai.speak(turns, voices["family"])))
        seconds = len(audio) / mix.RATE
        try:
            heard = await ai.transcribe(mix.encode(audio), seconds)
        except ModelFailed as problem:
            log.warning("LISTEN_FAILED %s: keeping the recording unchecked", problem)
            return mix.Part(story, "", audio, lines)
        different, missing = compare(script, heard)
        if different < good and not missing:
            return mix.Part(story, "", audio, lines)
        log.info(
            "RECORDING_CHECK story=%s attempt=%d different=%.3f missing=%s first=%s",
            story,
            attempt,
            different,
            missing[:4],
            first_difference(script, heard),
        )
        if attempt == TRIES or not ai.usage.allows("re_recording"):
            # Names can be misheard. Without a wrong number, a small gap isn't a wrong recording.
            return mix.Part(story, "", audio, lines) if different < fair and not missing else None
    return None


async def record_markets(ai: Foundry, lines: list[Line], voices: dict[str, str]) -> mix.Part | None:
    """Record the markets a subject at a time, because figures are easily misread.

    A subject that never comes out right is left out and the rest still play. If the line that says
    whose views they are is lost, nothing plays.
    """
    from . import mix

    subjects: list[list[Line]] = []
    for line in lines:
        if line["speaker"] == "host" or not subjects:
            subjects.append([])
        subjects[-1].append(line)
    takes = [
        t for t in await asyncio.gather(*(record_story(ai, "markets", s, voices) for s in subjects)) if t
    ]
    told = [line for take in takes for line in take.lines]
    if not told or (any(map(own_view, lines)) and (len(takes) < 2 or not any(map(own_view, told)))):
        return None
    return mix.join(takes)


def own_view(line: Line) -> bool:
    return bool(OWN_VIEW.search(line["text"]))


def _record_part(
    ai: Foundry, part: str, lines: list[Line], voices: dict[str, str]
) -> Awaitable[mix.Part | None]:
    return record_markets(ai, lines, voices) if part == "markets" else record_story(ai, part, lines, voices)


async def record(
    ai: Foundry, script: list[Line], voice_pair: str
) -> tuple[list[mix.Part], dict[str, str], list[str]]:
    """Record every story. Returns the parts, the voices used and the stories left out."""
    from . import mix

    stories = list(dict.fromkeys(line["story"] for line in script))
    for voices in (pair(voice_pair), backup_for(voice_pair)):
        with step("record", stories=len(stories), voices=voices["id"]):
            results = await asyncio.gather(
                *(_record_part(ai, s, [x for x in script if x["story"] == s], voices) for s in stories),
                return_exceptions=True,
            )
        failed = [r for r in results if isinstance(r, BaseException)]
        if failed:
            log.warning("VOICES_FAILED %s: %s", voices["id"], failed[0])
            continue
        parts = [r for r in results if isinstance(r, mix.Part)]
        left_out = [s for s, r in zip(stories, results, strict=True) if r is None]
        if len(parts) >= max(2, len(stories) // 2):
            return parts, voices, left_out
    raise NoVoice("neither pair of voices could record this episode")


def names_of(voices: dict[str, Any]) -> dict[str, str]:
    """Speaker names for the transcript, from voice names such as en-US-Ava:DragonHD."""
    return {role: voices[role].split(":")[0].split("-")[-1] for role in ("host", "guest")}
