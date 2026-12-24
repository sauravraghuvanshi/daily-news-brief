"""How the markets closed, and what named analysts say about shares.

The brief reports other people's views on a share. It never gives one. So a view gets in only when an
article names who holds it, the article supports every part of it, and it's from the last few days.
"""

from __future__ import annotations

import asyncio
import re
from collections.abc import Iterable
from datetime import datetime, time, timedelta
from itertools import zip_longest
from typing import TYPE_CHECKING, Any
from zoneinfo import ZoneInfo

from ..agents.client import ModelFailed, documents
from ..profile import topic
from ..settings import config
from ..store.models import Item
from ..telemetry import log, step
from . import facts
from .check import NOT_REPORTED, REPORTED, Source, in_sources, supported
from .dates import parse_stamp

if TYPE_CHECKING:
    from .write import Newsroom

Found = dict[str, Any]
REPORTS_TAKE = timedelta(hours=1)  # from the end of a session to the first reports on it
SHORT_DAY = timedelta(hours=3)  # New York stops at 13:00 before some holidays
CLOSED = re.compile(r"\bclos|(?<!-)\bend(?:s|ed)?\b|settl|finish|\bwrap", re.I)
MOVED = re.compile(
    r"gain|fall|fell|drop|slip|\bris|\brose|surg|tumbl|rall|snap|shed|higher|lower|jump|sink|slid|record|flat|slump|"
    r"\btank|plung|crash|climb|soar|declin|advanc|\bup\b|\bdown\b",
    re.I,
)
AMOUNT = re.compile(r"\d[\d,.]*\s?(?:points?|pts|%|per ?cent)", re.I)
RUNNING = re.compile(r"\blive\b|highlights|updates", re.I)  # a page that lists figures from all day
SIDES = {
    "buy": "{by} recommends buying {stock}, or rates it buy, add, accumulate, overweight, outperform or a top pick.",
    "sell": "{by} recommends selling {stock}, or rates it sell, reduce, underweight or underperform.",
    "hold": "{by} rates {stock} hold, neutral, equal weight or market perform.",
    "watch": "{by} names {stock} as a share to watch, or gives a view on where its price could go.",
}
NOBODY = re.compile(
    r"(?:the |some |many |most |several |market |stock |wall street |street )*"
    r"(?:analysts?|brokers?|brokerages?|experts?|traders?|investors?|firms?|reports?|articles?|authors?|sources?)",
    re.I,
)
VAGUE_DAY = re.compile(r"\b(?:today|yesterday|tomorrow|recently)\b", re.I)
LEGAL_NAME = re.compile(r"\b(?:ltd|limited|inc|incorporated|corp|corporation|company|co|plc|the)\b\.?", re.I)


def followed(room: Newsroom) -> list[Found]:
    """The markets this reader asked for, from the names they follow."""
    names = " | ".join(topic(room.profile, "markets").get("follow", []))
    return [e for e in config("markets")["exchanges"] if re.search(e["follow"], names, re.I)]


# --- The close -----------------------------------------------------------------------------------


def last_close(exchange: Found, until: datetime) -> datetime:
    """When this market last finished a session that has been reported on."""
    zone = ZoneInfo(exchange["zone"])
    local = until.astimezone(zone)
    hour, minute = (int(part) for part in exchange["closes"].split(":"))
    close = datetime.combine(local.date(), time(hour, minute), zone)
    while close.weekday() > 4 or close + REPORTS_TAKE > local:
        close -= timedelta(days=1)
    return close


def on_the_close(items: list[Item], exchange: Found, close: datetime) -> list[Item]:
    """Reports on this session, the most useful first: about the close, and soon after it."""
    names, others = re.compile(exchange["titles"], re.I), re.compile(exchange["not_titles"], re.I)
    found = []
    for item in items:
        when = parse_stamp(item.published)
        if (
            item.topic != "markets"
            or when is None
            or not names.search(item.title)
            or others.search(item.title)
        ):
            continue
        closed, moved = bool(CLOSED.search(item.title)), bool(MOVED.search(item.title))
        in_time = when.date() >= close.date() if item.day_only else when >= close - SHORT_DAY
        if in_time and (closed or moved):
            fit = 2 * closed + moved + bool(AMOUNT.search(item.title))
            early = when < close and not item.day_only
            found.append(((early, bool(RUNNING.search(item.title)), -fit, when), item))
    return [item for _, item in sorted(found, key=lambda pair: pair[0])]


async def closes(room: Newsroom, items: list[Item]) -> list[Found]:
    """How each market the reader follows closed, and why, from articles that say so."""
    found = await asyncio.gather(*(_close(room, e, items) for e in followed(room)))
    return [one for one in found if one]


async def _close(room: Newsroom, exchange: Found, items: list[Item]) -> Found | None:
    close = last_close(exchange, room.until)
    sources = await room.open_reports(on_the_close(items, exchange, close)[:10], [], 4)
    if not sources:
        return None
    for number, source in enumerate(sources, 1):
        source.id = f"s{number}"
    by_id = {s.id: s for s in sources}
    texts = [s.brief("close closed ended index points percent " + exchange["place"], 5000) for s in sources]
    day = f"{close:%A}, {close.day} {close:%B}"
    try:
        answer = await room.ai.ask(
            "market",
            f"Market: {exchange['place']}\nDay: {day} {close:%Y}\nIndices: {', '.join(exchange['indices'])}\n{documents(texts)}",
        )
        indices = await _checked_indices(room, answer["indices"], by_id, exchange["indices"], day)
        why = answer["why"].strip()
        reason = by_id.get(answer["why_source"])
        if not indices:
            return None
        if why and (reason is None or not await _holds(room, {"why": why}, reason)):
            log.info("MARKET_WHY dropped place=%s", exchange["place"])
            why, reason = "", None
    except ModelFailed as problem:
        log.warning("MARKET_FAILED %s: %s", exchange["place"], problem)
        return None
    used = {i.pop("source"): None for i in indices} | ({reason.id: None} if reason and why else {})
    return {
        "place": exchange["place"],
        "as_of": f"Close on {day}",
        "indices": indices,
        "why": why,
        "sources": [{"publisher": by_id[i].publisher, "url": by_id[i].url} for i in used],
    }


async def _checked_indices(
    room: Newsroom, given: list[Found], by_id: dict[str, Source], wanted: list[str], day: str
) -> list[Found]:
    """Keep an index only when an article gives both figures for that day's close.

    Two articles may give the same index. The first that passes is used.
    """
    known = {w.lower(): w for w in wanted}
    kept: list[Found] = []
    for index in given:
        name, source = known.get(index["name"].lower()), by_id.get(index["source"])
        if not name or not source or not index["level"] or not index["change"]:
            continue
        said = f"{name} closed at {index['level']}, {index['change']}."
        if in_sources(said, [source], numbers_only=True):
            log.info("MARKET_LINE dropped index=%s: its figures aren't in the source", name)
            continue
        kept.append({"name": name, "level": index["level"], "change": index["change"], "source": source.id})
    mark = config("scoring")["checks"]["support_pass_mark"]
    sure: dict[str, Found] = {}
    for source in by_id.values():
        own = {
            str(n): f"On {day}, {k['name']} closed at {k['level']}, {k['change']}."
            for n, k in enumerate(kept)
            if k["source"] == source.id
        }
        for n, chance in (await supported(room.ai, own, [source])).items() if own else ():
            index = kept[int(n)]
            if chance >= mark:
                sure.setdefault(index["name"], index)
            else:
                log.info("MARKET_LINE dropped index=%s chance=%.2f: not the close", index["name"], chance)
    return sorted(sure.values(), key=lambda i: wanted.index(i["name"]))


async def _holds(room: Newsroom, claims: dict[str, str], source: Source) -> bool:
    """True when code and the claim check both find everything in the source."""
    for text in claims.values():
        if (found := in_sources(text, [source])) or VAGUE_DAY.search(text):
            log.info("MARKET_CLAIM dropped: %s", (found or ["it gives no date"])[0][:120])
            return False
    mark = config("scoring")["checks"]["support_pass_mark"]
    chances = await supported(room.ai, claims, [source], REPORTED, NOT_REPORTED)
    log.info("MARKET_CLAIM chances=%s", [round(c, 2) for c in chances.values()])
    return all(chance >= mark for chance in chances.values())


# --- Views on shares -----------------------------------------------------------------------------


def about_shares(items: list[Item]) -> list[Item]:
    """Items whose title says they carry a view on a share."""
    rules = config("markets")["calls"]
    words, skip = re.compile(rules["words"], re.I), re.compile(rules["skip"], re.I)
    found = {
        i.id: i for i in items if i.topic == "markets" and words.search(i.title) and not skip.search(i.title)
    }
    return list(found.values())


async def calls(room: Newsroom, items: list[Item], earlier: list[Found]) -> list[Found]:
    """What named brokers, banks and analysts said about shares since the last edition."""
    markets = [e["place"] for e in followed(room)]
    likely = about_shares(items)
    if not markets or not likely:
        return []
    with step("calls", items=len(likely)) as span:
        picked = await _pick(room, likely, config("markets")["calls"]["read"])
        opened = await asyncio.gather(*(room.open_reports([i], [], 1) for i in picked))
        read = await asyncio.gather(*(_read(room, s) for one in opened for s in one))
        # One view from each article before a second from any, so one broker's list doesn't fill the day.
        found = [c for row in zip_longest(*read) for c in row if c and c["place"] in markets]
        span.set_attribute("found", len(found))
        return choose(found, topic(room.profile, "markets").get("follow", []), earlier)


async def _pick(room: Newsroom, items: list[Item], most: int) -> list[Item]:
    """A small model finds the articles worth opening."""
    follow = ", ".join(topic(room.profile, "markets").get("follow", []))
    rows = [
        {"n": n, "from": i.publisher, "at": i.published[:16], "title": i.title, "text": i.text[:160]}
        for n, i in enumerate(items)
    ]
    try:
        answer = await room.ai.ask(
            "picks", f"Edition: {room.day}\nMost: {most}\nReader follows: {follow}\n{documents(rows)}"
        )
    except ModelFailed as problem:
        log.warning("PICKS_FAILED %s", problem)
        return items[:most]
    numbers = dict.fromkeys(n for n in answer["picks"] if 0 <= n < len(items))
    return [items[n] for n in numbers][:most]


async def _read(room: Newsroom, source: Source) -> list[Found]:
    """Every view in one article that passes its checks."""
    source.id = "s1"
    text = source.brief("buy sell hold target price rating upgrade downgrade analyst brokerage stock", 8000)
    try:
        answer = await room.ai.ask("calls", f"Edition: {room.day}\n{documents([text])}")
        kept = await asyncio.gather(*(_checked(room, c, source) for c in answer["calls"][:6]))
    except ModelFailed as problem:
        log.warning("CALLS_FAILED %s: %s", source.publisher, problem)
        return []
    return [c for c in kept if c]


async def _checked(room: Newsroom, call: Found, source: Source) -> Found | None:
    follow = topic(room.profile, "markets").get("follow", [])
    if not call["large"] and not any(_names(f, call["stock"]) for f in follow):
        return None  # a small company is worth the time only when the reader asked for it
    problem = wrong_with(call, source, room.until)
    if not problem:
        asked = {"said": call["said"], "side": SIDES[call["side"]].format(by=call["by"], stock=call["stock"])}
        asked |= {"why": call["why"]} if call["why"] else {}
        chances = await supported(room.ai, asked, [source], REPORTED, NOT_REPORTED)
        mark = config("scoring")["checks"]["support_pass_mark"]
        # The reason is put in fresh words, so it may score a little lower without being wrong.
        if chances["said"] < mark or min(chances["side"], chances.get("why", 1.0)) < mark - 0.15:
            problem = (
                f"the source may not support it ({', '.join(f'{k} {v:.2f}' for k, v in chances.items())})"
            )
    if problem:
        log.info("CALL_DROPPED %s on %s: %s", source.publisher, call["stock"], problem[:120])
        return None
    when = parse_stamp(call["said_on"]) or parse_stamp(source.published)
    return {
        **{k: call[k] for k in ("stock", "place", "side", "by", "said", "why")},
        "said_on": when.date().isoformat() if when else "",
        "publisher": source.publisher,
        "url": source.url,
    }


def wrong_with(call: Found, source: Source, until: datetime) -> str:
    """What code alone can find wrong with a view, or nothing."""
    aims = "target" in call["said"].lower() and any(a.unit for a in facts.amounts(call["said"]))
    if not call["stock"] or not (call["why"] or aims):
        return "it gives neither a reason nor a target price"
    who = [w for w in re.findall(r"[^\W\d_][\w.&'’-]*", call["by"]) if w[0].isupper()]
    if not who or NOBODY.fullmatch(call["by"]):
        return "nobody is named"
    company = re.findall(r"[^\W\d_][\w.&'’-]*", call["stock"])
    if unknown := [w for w in [*who, *company] if not facts.name_known(w, source.known)]:
        return f"{unknown[0]} isn't in the source"
    own = [w for w in who if w not in company] or who  # "Example Securities" on "Example Motors"
    if not any(re.search(rf"\b{re.escape(w)}", call["said"]) for w in own):
        return "it doesn't say whose view it is"
    said = f"{call['said']} {call['why']}"
    if VAGUE_DAY.search(said):
        return "it gives no date"
    if found := in_sources(said, [source]):
        return found[0]
    when = parse_stamp(call["said_on"]) or parse_stamp(source.published)
    edge = until - timedelta(days=config("markets")["calls"]["old_after_days"])
    return "it's too old" if when is None or when < edge else ""


def share(name: str) -> str:
    """One spelling for a company, so "Infosys Ltd" and "Infosys" are the same share."""
    return re.sub(r"[^a-z0-9]", "", LEGAL_NAME.sub(" ", name.lower()))


def choose(found: list[Found], follow: list[str], earlier: list[Found]) -> list[Found]:
    """Shares the reader names come first, then a fair share for each market. A reason beats a bare target."""
    rules = config("markets")["calls"]
    told = {(share(c["stock"]), share(c["by"]), c["side"]) for c in earlier}
    fresh: dict[str, Found] = {}
    for call in sorted(found, key=lambda c: not c["why"]):
        if (share(call["stock"]), share(call["by"]), call["side"]) not in told:
            fresh.setdefault(share(call["stock"]), call)
    named = [c for c in fresh.values() if any(_names(f, c["stock"]) for f in follow)]
    rest = [c for c in fresh.values() if c not in named]
    first: list[Found] = []
    for call in rest:
        if sum(c["place"] == call["place"] for c in [*named, *first]) < rules["each_market"]:
            first.append(call)
    kept = [*named, *first, *(c for c in rest if c not in first)][: rules["most"]]
    return sorted(kept, key=lambda c: c not in named)


def _names(followed_name: str, stock: str) -> bool:
    """Whether a name on the reader's list is this company."""
    return bool(
        re.search(rf"\b{re.escape(stock)}\b", followed_name, re.I)
        or re.fullmatch(rf"{re.escape(followed_name)}\b.*", stock, re.I)
    )


# --- In words ------------------------------------------------------------------------------------

LABEL = {"buy": "Buy", "sell": "Sell", "hold": "Hold", "watch": "Watch"}


def close_text(market: Found) -> str:
    lines = [f"{i['name']} closed at {i['level']}, {i['change']}." for i in market["indices"]]
    return " ".join([*lines, market["why"]]).strip()


ASKED = re.compile(
    r"\b(?:shares?|stocks?|markets?|sensex|nifty|nasdaq|s&p|dow|invest\w*|buy|sell|analysts?|brokers?|targets?)\b",
    re.I,
)


def for_question(question: str, editions: Iterable[Found]) -> Found | None:
    """What the newest edition with market news says, when a question is about shares."""
    for edition in editions:
        markets, calls = edition.get("markets") or [], edition.get("calls") or []
        if not markets and not calls:
            continue
        if not ASKED.search(question) and not any(_names(question, c["stock"]) for c in calls):
            return None
        links = [s for m in markets for s in m["sources"]]
        links += [{"publisher": c["publisher"], "url": c["url"], "about": c["stock"]} for c in calls]
        return {"edition": edition["id"], "markets_and_analysts": as_text(edition), "sources": links}
    return None


def as_text(edition: Found) -> str:
    """Everything the brief says about the markets, for the podcast script and for Ask."""
    lines = [f"{m['place']}. {m['as_of']}. {close_text(m)}" for m in edition.get("markets") or []]
    lines += [
        " ".join(
            [
                f"{c['stock']} ({c['place']}). {LABEL[c['side']]}, says {c['by']}, {c['said_on']}.",
                c["said"],
                c["why"],
                f"Reported by {c['publisher']}.",
            ]
        )
        for c in edition.get("calls") or []
    ]
    return "\n".join(lines)
