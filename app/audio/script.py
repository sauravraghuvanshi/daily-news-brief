"""Turn an approved edition into a two-host script, then check the script again.

Rewriting can change a fact, so every line is compared with the approved story it came from. A
story whose lines still fail after one correction is read out from its approved text instead.
"""

from __future__ import annotations

import json
import re
from datetime import date
from typing import Any

from ..agents.client import Foundry, ModelFailed
from ..news import facts, markets
from ..news.check import sentences
from ..news.dates import parse_stamp
from ..settings import config
from ..telemetry import log, step

MOST_WORDS = 40
TRIES = 3
# Greetings and goodbyes state no fact, so there is nothing to check.
MANNERS = re.compile(
    r"\b(?:good morning|goodbye|parked|drive safely|you're done|let's start|that's (?:all|it))\b", re.I
)
# How the markets part must end when it gives anyone's view on a share.
OWN_VIEW = re.compile(
    r"\bnot (?:our |ours|the brief's )?advice\b|\b(?:their|analysts['’]) own views?\b", re.I
)
Line = dict[str, Any]
SUPPORTED = "Every fact in the line is in the approved text, or follows directly from its numbers."
UNSUPPORTED = "The line adds a fact, changes one, or says something the approved text doesn't."


def approved_text(story: dict[str, Any]) -> str:
    """Everything a line about this story may rely on."""
    parts = [story["headline"], story["summary"], story["one_line"], story["why_it_matters"]]
    parts += [c["text"] for c in story["claims"]]
    parts += [story.get("what_changed") or "", story.get("what_to_watch") or ""]
    day = parse_stamp(story["happened_at"])
    parts += [f"Status: {story['status']}. Date: {spoken_date(day.date()) if day else story['happened_at']}."]
    parts += [s["publisher"] for s in story["sources"]]
    if story.get("release"):
        parts.append(json.dumps(story["release"], ensure_ascii=False))
    if story.get("outage"):
        parts.append(json.dumps(story["outage"], ensure_ascii=False))
    return "\n".join(p for p in parts if p)


def spoken_date(day: date) -> str:
    return f"{day:%A}, {day.day} {day:%B %Y}"


def frame_text(edition: dict[str, Any], first_name: str) -> str:
    """What the opening and the close may rely on."""
    parts = [
        f"Listener: {first_name}. Date: {spoken_date(date.fromisoformat(edition['date']))}.",
        f"Stories: {len(edition['stories'])}.",
        f"Is anything down? {edition['status']['text']} Checked at {edition['status']['spoken_time']}.",
        "One to remember:",
        *(approved_text(s) for s in edition["stories"] if s["id"] == edition["remember"]["story"]),
        *(f"Correction: {c['sentence']}" for c in edition["corrections"]),
    ]
    if edition.get("missed"):
        parts.append(f"Last week we missed: {edition['missed']['text']}")
    parts += [s["one_line"] for s in edition["stories"]]
    return "\n".join(parts)


def order_of(edition: dict[str, Any]) -> list[str]:
    """The parts of an episode, in the order they're heard."""
    about_markets = ["markets"] if edition.get("markets") or edition.get("calls") else []
    return ["open", *(s["id"] for s in edition["stories"]), *about_markets, "close"]


def markets_text(edition: dict[str, Any]) -> str:
    """What the markets part may rely on. The podcast has time for the first few shares."""
    most = config("markets")["calls"]["spoken"]
    return markets.as_text({**edition, "calls": (edition.get("calls") or [])[:most]})


def target_words(profile: dict[str, Any], pace: int, weekly: bool, stories: int) -> tuple[int, int]:
    """How many words to aim for, and the most allowed."""
    minutes = profile["edition"]["audio_minutes"]
    if weekly:
        return round(minutes["weekly_most"] * 0.75 * pace), round(minutes["weekly_most"] * 0.95 * pace)
    middle = (minutes["target_low"] + minutes["target_high"]) / 2
    # A quiet day has fewer stories. Never pad.
    share = min(1.0, (stories + 1.5) / 11.5)
    return round(middle * pace * share), round(minutes["most"] * 0.95 * pace)


async def write_script(
    ai: Foundry, edition: dict[str, Any], profile: dict[str, Any], pace: int
) -> list[Line]:
    weekly = edition["kind"] == "weekly"
    aim, most = target_words(profile, pace, weekly, len(edition["stories"]))
    name = profile["reader"]["first_name"]
    stories = [
        {
            "id": s["id"], "headline": s["headline"], "summary": s["summary"], "why_it_matters": s["why_it_matters"],
            "status": s["status"], "claims": [c["text"] for c in s["claims"]], "release": s.get("release"),
            "what_changed": s.get("what_changed", ""), "what_to_watch": s.get("what_to_watch", ""),
        }
        for s in edition["stories"]
    ]  # fmt: skip
    base = "\n".join(
        [
            f"Kind: {'weekly review' if weekly else 'daily brief'}",
            f"Aim for about {aim} words in all, and never more than {most}.",
            frame_text(edition, name),
            f"Approved stories, in order:\n{json.dumps(stories, ensure_ascii=False)}",
            *([f"Approved markets:\n{markets_text(edition)}"] if "markets" in order_of(edition) else []),
        ]
    )
    lines: list[Line] = []
    problems: dict[int, str] = {}
    with step("script", stories=len(stories)):
        for attempt in range(TRIES):
            message = base
            if problems:
                listed = [f'"{lines[n]["text"]}" ({why})' for n, why in list(problems.items())[:15] if n >= 0]
                listed += [why for n, why in problems.items() if n < 0]
                message += (
                    f"\n\nLast script:\n{json.dumps(lines, ensure_ascii=False)}\n\nfix:\n- "
                    + "\n- ".join(listed)
                )
            try:
                fresh = tidy((await ai.agent("scriptwriter", message))["lines"], edition)
                lines = keep_good(lines, fresh, problems) if problems else fresh
            except ModelFailed as failed:
                log.warning("SCRIPT_FAILED %s", failed)
                break
            problems = await check_script(ai, lines, edition, name, most)
            if not problems:
                return lines
            first = next(iter(problems.items()))
            log.info("SCRIPT_CHECK attempt=%d problems=%d first=%s", attempt + 1, len(problems), first)
    return repair(lines, problems, edition, name)


def keep_good(old: list[Line], fresh: list[Line], problems: dict[int, str]) -> list[Line]:
    """Take the new version only of parts that had a problem. The rest already passed."""
    if any(number < 0 for number in problems):
        return fresh
    bad = {old[number]["story"] for number in problems}
    order = list(dict.fromkeys(line["story"] for line in fresh))
    return [x for part in order for x in (fresh if part in bad else old) if x["story"] == part]


def tidy(lines: list[Line], edition: dict[str, Any]) -> list[Line]:
    """Put lines in story order, and join two short turns by the same speaker."""
    order = order_of(edition)
    kept = [line for line in lines if line["story"] in order and line["text"].strip()]
    kept.sort(key=lambda line: order.index(line["story"]))
    joined: list[Line] = []
    for line in kept:
        line = {**line, "text": re.sub(r"\s+", " ", line["text"]).strip()}
        last = joined[-1] if joined else None
        if last and last["story"] == line["story"] and last["speaker"] == line["speaker"]:
            if len((last["text"] + " " + line["text"]).split()) <= MOST_WORDS:
                last["text"] += " " + line["text"]
                last["claims"] = last["claims"] + line["claims"]
                continue
        joined.append(line)
    return joined


async def check_script(
    ai: Foundry, lines: list[Line], edition: dict[str, Any], name: str, most: int
) -> dict[int, str]:
    """Problems by line number. Problems with the whole script use numbers below zero."""
    problems: dict[int, str] = {}
    texts = {s["id"]: approved_text(s) for s in edition["stories"]}
    texts["open"] = texts["close"] = frame_text(edition, name)
    if "markets" in order_of(edition):
        texts["markets"] = markets_text(edition)
    missing = [story for story in texts if not any(line["story"] == story for line in lines)]
    if missing:
        problems[-1] = f"These parts are missing: {', '.join(missing)}."
    total = sum(len(line["text"].split()) for line in lines)
    if total > most:
        problems[-2] = f"The script has {total} words. Keep it under {most}."
    if edition.get("calls") and "markets" not in missing:
        last = max(n for n, line in enumerate(lines) if line["story"] == "markets")
        if not OWN_VIEW.search(lines[last]["text"]):
            problems[last] = "the markets must end by saying these are the analysts' own views, not advice"
    questions: dict[str, dict[str, str]] = {}
    for number, line in enumerate(lines):
        text, approved = line["text"], texts[line["story"]]
        if len(text.split()) > MOST_WORDS + 4:
            problems[number] = f"over {MOST_WORDS} words"
        elif re.search(r"https?:|www\.|\w\.(?:com|ai|org|in|io)\b", text) and "Z.ai" not in text:
            problems[number] = "reads out a web address"
        elif found := numbers_not_in(text, approved):
            problems[number] = found
        elif facts.made_up_quotes(text, approved):
            problems[number] = "quotes something the approved story doesn't"
        elif MANNERS.search(text) or OWN_VIEW.search(text) or not states_something(text, line["speaker"]):
            continue
        else:
            questions.setdefault(line["story"], {})[str(number)] = (
                f"Is everything this line states supported by the approved text? Line: {text}"
            )
    for story, asked in questions.items():
        keys = list(asked)
        for start in range(0, len(keys), 10):
            part = {k: asked[k] for k in keys[start : start + 10]}
            for key, chance in (
                await ai.yes_or_no({"approved": texts[story]}, part, SUPPORTED, UNSUPPORTED)
            ).items():
                # The host reacts, which sounds less certain without being wrong.
                mark = 0.25 if lines[int(key)]["speaker"] == "host" or story in ("open", "close") else 0.55
                if chance < mark:
                    problems[int(key)] = "says something the approved story doesn't"
    return problems


def states_something(text: str, speaker: str) -> bool:
    """A question, or a short line that only names the subject, has nothing to check."""
    if any(not amount.soft for amount in facts.amounts(facts.without_dates(text))):
        return True
    return not text.endswith("?") and (speaker == "guest" or len(text.split()) > 12)


def numbers_not_in(text: str, approved: str) -> str:
    for amount in facts.not_given(text, approved):
        # "Six point two" in a model's name is a version, not an amount.
        name = not amount.unit and any(v.endswith(f"{amount.value:g}") for v in facts.versions(approved))
        if not name:
            return f"the number {amount.value:g} {amount.unit} isn't in the approved story".replace("  ", " ")
    return ""


def repair(lines: list[Line], problems: dict[int, str], edition: dict[str, Any], name: str) -> list[Line]:
    """Replace any story that still has a bad line with a plain reading of its approved text."""
    bad = {lines[n]["story"] for n in problems if n >= 0}
    have = {line["story"] for line in lines}
    result: list[Line] = []
    for story in order_of(edition):
        if story in have and story not in bad:
            result += [line for line in lines if line["story"] == story]
        elif story in ("open", "close"):
            result += plain_frame(story, edition, name)
        elif story == "markets":
            result += plain_markets(edition)
        else:
            result += plain_story(next(s for s in edition["stories"] if s["id"] == story))
    if bad:
        log.info("SCRIPT_REPAIRED stories=%d", len(bad))
    return result


def _line(story: str, speaker: str, text: str) -> Line:
    return {"story": story, "speaker": speaker, "text": text, "claims": []}


def plain_story(story: dict[str, Any]) -> list[Line]:
    first = _line(story["id"], "host", f"Next: {story['headline'].rstrip('.')}.")
    return [first, *_turns(story["id"], [*sentences(story["summary"]), story["why_it_matters"]])]


def _turns(part: str, said: list[str]) -> list[Line]:
    """The guest reads these sentences, in turns that aren't too long."""
    lines: list[Line] = []
    turn = ""
    for sentence in said:
        if turn and len((turn + " " + sentence).split()) > MOST_WORDS:
            lines.append(_line(part, "guest", turn))
            turn = ""
        turn = f"{turn} {sentence}".strip()
    return [*lines, _line(part, "guest", turn)] if turn else lines


def plain_markets(edition: dict[str, Any]) -> list[Line]:
    lines = [_line("markets", "host", "Now the markets.")]
    for market in edition.get("markets") or []:
        figures = [f"{i['name']} closed at {i['level']}, {i['change']}." for i in market["indices"]]
        lines += _turns("markets", [*figures, market["why"]])
    calls = (edition.get("calls") or [])[: config("markets")["calls"]["spoken"]]
    if calls:
        lines.append(_line("markets", "host", "And the stocks to watch?"))
        lines += [line for c in calls for line in _turns("markets", [c["said"], c["why"]])]
        lines.append(
            _line("markets", "host", "Those are the analysts' own views, not advice from this brief.")
        )
    return lines


def plain_frame(part: str, edition: dict[str, Any], name: str) -> list[Line]:
    count = len(edition["stories"])
    if part == "open":
        day = spoken_date(date.fromisoformat(edition["date"]))
        title = "weekly review" if edition["kind"] == "weekly" else "Daily News Brief"
        return [
            _line("open", "host", f"Good morning, {name}. This is your {title} for {day}."),
            _line("open", "guest", f"{count} {'story' if count == 1 else 'stories'}, and then you're done."),
            _line("open", "host", "First, is anything down?"),
            _line(
                "open",
                "guest",
                f"{edition['status']['text']} That was at {edition['status']['spoken_time']}.",
            ),
        ]
    return [
        _line("close", "host", f"That's all. If you remember one thing: {edition['remember']['text']}"),
        _line("close", "guest", "Once you've parked, like or dislike the stories in the app."),
        _line("close", "host", f"Drive safely, {name}."),
    ]


def say(text: str) -> str:
    """How to write a line so the voices pronounce names correctly."""
    for name, sounds in config("pronunciation")["names"].items():
        text = re.sub(rf"(?<![\w-]){re.escape(name)}(?![\w-])", sounds, text)
    return text
