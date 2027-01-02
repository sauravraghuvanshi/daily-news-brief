"""Weekly reads: the best of what leaders and builders wrote, and a podcast of one when asked.

    python -m app.jobs.reads                     find this week's reads, and save the list
    python -m app.jobs.reads --podcast <a read>  make a podcast of one

None of this touches the daily brief. A day has one list, so running it again only fills the places
that are still empty.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from typing import Any
from urllib.parse import urlsplit

from .. import telemetry
from ..agents.client import Foundry, ModelFailed, documents
from ..audio import mix, script, voice
from ..news import clean, facts
from ..news.check import ADVICE, NOT_REPORTED, REPORTED, Source, in_sources, sentences, supported
from ..news.collect import AT_ONCE, is_social
from ..news.dates import MONTHS, iso, parse_stamp
from ..news.sources import open_source, read, tidy
from ..profile import Profile, load, zone
from ..security.fetch_guard import Blocked, Fetcher, FetchFailed
from ..settings import ROOT, config
from ..store import blobs as open_blobs
from ..store import reads as shelf
from ..store import tables as open_tables
from ..store.blobs import Blobs, write_json
from ..store.models import clean_url, short_id, without_tracking
from ..store.tables import Tables
from ..telemetry import log, step
from ..usage import Usage

LETTERS = 90_000  # of one piece, for its podcast: about 15,000 words
SUM_UP = 60_000  # and to sum it up
UNDATED = 3  # pieces without a day to open, for a source that doesn't set "look_at"
TRIES = 3
# What newsletters show in place of the rest of a paid piece. They don't always mark it for machines.
PAID = re.compile(
    r"this post is for paid subscribers|already a paid subscriber|7-day free trial|"
    r"subscribe to (?:continue|keep) reading|upgrade to paid to",
    re.I,
)
# How a feed ends an article that it doesn't carry in full.
CUT = re.compile(
    r"(?:read more|continue reading|read the (?:full|rest)\b.{0,30}|…|\.\.\.)(?: on .{2,40})?\W*$", re.I
)
_MONTH_YEAR = re.compile(r"\b(" + "|".join(MONTHS) + r")[a-z]*\.?\s+(20\d\d)\b", re.I)


@dataclass
class Piece:
    """Something that could go on the list, before anyone has read it."""

    group: str
    publisher: str
    who: str
    url: str
    title: str
    about: str
    published: str = ""  # a day, or only a month, such as "2026-12"
    owner: str = ""  # who runs the site, when that isn't the publisher's name
    body: str = ""  # the whole text, when the site's feed carries it
    part: str = ""  # which of its group's subjects it's about, when the group has any

    @property
    def key(self) -> str:
        return short_id(clean_url(self.url))

    @property
    def site(self) -> str:
        return self.owner or self.publisher


@dataclass
class Text:
    """A piece that has been opened."""

    title: str
    body: str
    published: str
    author: str = ""
    words: int = field(init=False)

    def __post_init__(self) -> None:
        self.words = len(self.body.split())


class CannotRead(Exception):
    """This piece can't be used. The message says why."""


class Closed(CannotRead):
    """The page didn't open. The site's own feed may still carry the text."""


_COLUMN = re.compile(r"^[^|]{3,30}\s\|\s(?=.{30})")  # "Smart Talk | " before the title itself
_CARD = re.compile(r"^\d/\d\s+(?=[A-Z])")  # "3/7 " on the third of seven cards
_SPEECH = re.compile(r"\s+[-–—|]\s+(?=(?:\w+\s){0,2}(?:address|speech|remarks|keynote|lecture)\b)", re.I)


def short_title(title: str) -> str:
    """Leave out a column's name, a card's number, and the speaker and event that central banks add."""
    title = _CARD.sub("", _COLUMN.sub("", title))
    first = _SPEECH.split(title, maxsplit=1)[0].strip()
    return first if len(first.split()) >= 3 else title


def same_title(title: str) -> str:
    """One spelling for a title, to tell when two pieces are the same."""
    return re.sub(r"\W+", "", short_title(title).lower())


def month_in(text: str) -> str:
    """Some sites give only a month: "December 2026" becomes "2026-12"."""
    found = _MONTH_YEAR.search(text)
    return f"{found[2]}-{MONTHS[found[1][:3].lower()]:02d}" if found else ""


def latest(published: str, now: datetime) -> datetime | None:
    """The latest moment a date can mean. A month alone can mean its last day."""
    if re.fullmatch(r"\d{4}-\d\d", published):
        year, month = int(published[:4]), int(published[5:])
        after = datetime(year + month // 12, month % 12 + 1, 1, tzinfo=UTC)
        return min(now, after - timedelta(days=1))
    return parse_stamp(published)


def own_part(url: str) -> str:
    """The class that marks a page's own text, on a site that puts other pieces beside it."""
    where = urlsplit(url)
    for source in (s for g in config("reads")["groups"] for s in g["sources"] if "inside" in s):
        if urlsplit(source["url"]).netloc == where.netloc and re.search(source.get("match", ""), where.path):
            return str(source["inside"])
    return ""


async def open_piece(fetcher: Fetcher, url: str) -> Text:
    try:
        page = await fetcher.get(url)
        found = await asyncio.to_thread(clean.article, page, own_part(url))
    except (Blocked, FetchFailed, ValueError) as problem:
        raise Closed(str(problem)) from None
    if PAID.search(found.text) or (len(found.text) < 6000 and PAID.search(page.text)):
        raise CannotRead("the rest of it is for paying subscribers")
    return Text(found.title, found.text, found.published, found.author)


def whole(text: str) -> str:
    """The text of an article in a feed, or nothing when the feed holds only its opening."""
    enough = len(text.split()) >= config("reads")["least_words"]
    return text if enough and not CUT.search(text[-160:]) and not PAID.search(text) else ""


async def open_in_feed(fetcher: Fetcher, read_: shelf.Read) -> Text | None:
    """The same article from its publisher's own feed, for a page that keeps programs out."""
    sources = [s for g in config("reads")["groups"] for s in g["sources"]]
    now = datetime.now(UTC)
    for source in sources:
        if source["name"] != read_["publisher"] or source["kind"] != "feed":
            continue
        try:
            page = await open_source(fetcher, source, now)
            items = await asyncio.to_thread(read, {**source, "layer": "official", "keep": LETTERS}, page, now)
        except (Blocked, FetchFailed, ValueError):
            continue
        for item in items:
            if without_tracking(item.url) == read_["url"] and whole(item.text):
                return Text(item.title, item.text, item.published)
    return None


class Finder:
    """Finds one week's reads."""

    def __init__(self, profile: Profile, blobs: Blobs, tables: Tables, fetcher: Fetcher, ai: Foundry) -> None:
        self.profile, self.blobs, self.tables = profile, blobs, tables
        self.fetcher, self.ai = fetcher, ai
        self.rules = config("reads")
        self.now = datetime.now(UTC)
        self.since = self.now - timedelta(days=self.rules["days"])
        known = shelf.index(blobs)
        self.seen = set(known["seen"])
        # A site can move to new addresses. The titles of the lists that are as recent catch its old pieces.
        recent = [w for w in known["weeks"] if w >= self.since.date().isoformat()]
        self.told = {(r["publisher"], same_title(r["title"])) for w in recent for r in shelf.week(blobs, w)}
        self.have: list[shelf.Read] = []
        self.picked: list[Piece] = []  # best first, before any limit on one site
        self.short, self.missing = shelf.gaps([])

    async def run(self, day: date) -> list[shelf.Read]:
        """Make the day's list. If there is one already, only fill the places in it that are empty."""
        self.have = shelf.week(self.blobs, day.isoformat())
        self.short, self.missing = shelf.gaps(self.have)
        if not self.short and not self.missing:
            shelf.set_finding(self.blobs, "", "done")
            log.info("The list for %s is full already.", day)
            return []
        with step("weekly_reads"):
            shelf.set_finding(self.blobs, "Looking through the blogs")
            pieces = await self.collect()
            shelf.set_finding(self.blobs, "Searching for letters, speeches and outlooks")
            pieces += await self.search(pieces)
            shelf.set_finding(self.blobs, f"Choosing from {len(pieces)} pieces")
            queues = await self.choose(pieces)
            shelf.set_finding(self.blobs, "Reading and checking each one")
            reads = await self.fill(queues, pieces, day)
        listed = [*self.have, *reads]
        if reads:
            shelf.publish(self.blobs, day, listed)
        shelf.set_finding(self.blobs, "", "done" if listed else "failed")
        log.info(
            "WEEKLY_READS day=%s looked_at=%d added=%d listed=%d", day, len(pieces), len(reads), len(listed)
        )
        return reads

    # --- What there is -----------------------------------------------------------------------------

    async def collect(self) -> list[Piece]:
        """The newest pieces from every source that can fill a place, without the ones an earlier list had."""
        asked = [
            (g["id"], s)
            for g in self.rules["groups"]
            for s in g["sources"]
            if self.short or shelf.site(s) in self.missing
        ]
        slots = asyncio.Semaphore(AT_ONCE)

        async def ask(group: str, source: dict[str, Any]) -> list[Piece] | None:
            async with slots:
                return await self._newest(group, source)

        found = await asyncio.gather(*(ask(group, s) for group, s in asked))
        # Most failures are a slow moment, and a leader may write only once a month. Try those again.
        again = [n for n, pieces in enumerate(found) if pieces is None]
        found += await asyncio.gather(*(ask(*asked[n]) for n in again))
        return self._fresh([p for pieces in found for p in pieces or []])

    def _fresh(self, pieces: list[Piece]) -> list[Piece]:
        """Leave out what's old, what was listed before, and the second copy of anything."""
        kept: dict[str, Piece] = {}
        titles: set[str] = set()
        for piece in pieces:
            when = latest(piece.published, self.now)
            title = same_title(piece.title)
            if when is None or when < self.since or piece.key in self.seen or piece.key in kept:
                continue
            if (piece.publisher, title) in self.told:
                continue
            if title not in titles:
                kept[piece.key] = piece
                titles.add(title)
        return list(kept.values())

    async def _newest(self, group: str, source: dict[str, Any]) -> list[Piece] | None:
        """One source's latest pieces, or None when it didn't answer."""
        name, who = source["name"], source.get("who", "")
        try:
            if source["kind"] == "page":
                text = await open_piece(self.fetcher, source["url"])
                day = text.published[:10]
                # The address stays the same while the text changes, so the day tells them apart.
                return [Piece(group, name, who, f"{source['url']}#{day}", text.title, text.body[:200], day)]
            page = await open_source(self.fetcher, source, self.since)
            kept = {**source, "layer": "official", "keep": LETTERS}
            items = await asyncio.to_thread(read, kept, page, self.now)
        except (Blocked, FetchFailed, CannotRead, ValueError) as problem:
            log.warning("READS_SOURCE_FAILED %s: %s", source["id"], problem)
            return None
        # Some feeds repeat a post under several addresses, so each title counts once.
        fresh = {i.title: i for i in reversed(items) if short_id(clean_url(i.url)) not in self.seen}
        pieces = [
            Piece(
                group,
                name,
                who,
                i.url,
                i.title,
                i.text[:200],
                i.published[:10] or month_in(i.text[:500]),
                source.get("owner", ""),
                whole(i.text),
            )
            for i in reversed(fresh.values())
            if len(i.title) > 3 and not is_social(i.url)
        ]
        for piece in [p for p in pieces if not p.published][: source.get("look_at", UNDATED)]:
            try:  # the page itself knows when it was written
                piece.published = (await open_piece(self.fetcher, piece.url)).published[:10]
            except CannotRead as problem:
                log.info("READ_NOT_OPENED %s: %s", source["id"], problem)
        dated = [p for p in pieces if p.published]
        dated.sort(key=lambda p: latest(p.published, self.now) or self.since, reverse=True)
        return dated[: source.get("look_at", self.rules["look_at"])]

    async def search(self, have: list[Piece]) -> list[Piece]:
        """Letters, speeches, op-eds and outlooks that no blog on the list carries."""

        async def one(group: str, wanted: str) -> list[Piece]:
            titles = [p.title for p in have if p.group == group][:40]
            message = (
                f"Dates: {self.since:%Y-%m-%d} to {self.now:%Y-%m-%d}\nLook for: {wanted}\n"
                f"Already have: {json.dumps(titles, ensure_ascii=False)}"
            )
            try:
                links = (await self.ai.ask("reads-scout", message))["links"]
            except ModelFailed as problem:
                log.warning("SEARCH_FAILED weekly reads: %s", problem)
                return []
            return [
                Piece(group, x["publisher"], x["by"], x["url"], tidy(x["title"]), x["what"],
                      x["published"][:10])
                for x in links
                if x["url"].startswith("http") and not is_social(x["url"]) and not self._copied(x["url"])
            ]  # fmt: skip

        groups = [g for g in self.rules["groups"] if g["id"] in self.short]
        found = await asyncio.gather(
            *(one(g["id"], wanted) for g in groups for wanted in g.get("search", []))
        )
        known = {p.key for p in have}
        return [p for p in self._fresh([p for part in found for p in part]) if p.key not in known]

    def _copied(self, url: str) -> bool:
        host = urlsplit(url).netloc.lower()
        return any(host == site or host.endswith(f".{site}") for site in self.rules["never"])

    # --- What is best ------------------------------------------------------------------------------

    def about_reader(self) -> str:
        reader = self.profile["reader"]
        topics = ", ".join(t["name"] for t in self.profile["topics"])
        return f"Reader: {reader['role']}\nUseful to them: {reader['useful_when']}\nTopics: {topics}"

    async def choose(self, pieces: list[Piece]) -> dict[str, list[Piece]]:
        """The best of each group, in order. More than will fit, in case some can't be read."""
        queues: dict[str, list[Piece]] = {g["id"]: [] for g in self.rules["groups"]}
        if not pieces:
            return queues
        names = {g["id"]: g["name"] for g in self.rules["groups"]}
        rows = [
            {"n": n, "group": names[p.group], "asked": p.site if p.site in self.missing else "", "by": p.who,
             "publisher": p.publisher, "day": p.published, "title": p.title, "about": p.about[:120]}
            for n, p in enumerate(pieces)
        ]  # fmt: skip
        listed = [{k: v for k, v in row.items() if v != ""} for row in rows]
        liked = [f"{r['title']} ({r['publisher']})" for r in shelf.liked(self.tables)[:30]]
        wanted = "\n".join(
            f"- {g['name']} ({self.short.get(g['id'], 0) or 'no'} places): {g['wanted']}"
            + "".join(f'\n  - part "{part}": {what}' for part, what in g.get("parts", {}).items())
            for g in self.rules["groups"]
        )
        told = f"{self.about_reader()}\nGroups, and what to look for in each:\n{wanted}\n"
        told += f"Liked before: {json.dumps(liked, ensure_ascii=False)}"
        answer = await self.ai.ask("reads-picks", f"{told}\n\n{documents(listed)}")
        whose = {s["name"]: shelf.site(s) for g in self.rules["groups"] for s in g["sources"]}
        from_one = Counter(whose.get(r["publisher"], r["publisher"]) for r in self.have)
        by_name = {name: group for group, name in names.items()}
        turn: dict[str, int] = {}
        for pick in answer["picks"]:
            piece = pieces[pick["n"]] if 0 <= pick["n"] < len(pieces) else None
            if piece is None or piece in self.picked:
                continue
            piece.group = by_name.get(pick["group"], piece.group)
            piece.part = tidy(pick["part"]).lower()
            self.picked.append(piece)
            from_one[piece.site] += 1
            if from_one[piece.site] <= self.rules["most_from_one"]:
                queues[piece.group].append(piece)
                turn[piece.key] = from_one[piece.site]
        # A second piece from one site waits until every other site has had a first.
        for queue in queues.values():
            queue.sort(key=lambda p: turn[p.key])
        return queues

    async def fill(self, queues: dict[str, list[Piece]], pieces: list[Piece], day: date) -> list[shelf.Read]:
        """A place for each site that always gets one, then for each part of a group, then for the best.

        Where one group runs short, the others fill the gap.
        """
        done: dict[str, list[shelf.Read]] = {name: [] for name in queues}
        covered = {r.get("subject", "") for r in self.have}

        async def first(wanted: list[Piece]) -> None:
            """One place, for the first of these that passes."""
            for piece in wanted[: 2 * TRIES]:
                if piece in queues[piece.group]:
                    queues[piece.group].remove(piece)
                if read := await self.write(piece, day):
                    done[piece.group].append(read)
                    covered.add(piece.part)
                    return

        async def site(name: str) -> None:
            """The picks from this site, best first, and then its newest."""
            picked = [p for p in self.picked if p.site == name]
            rest = [p for p in pieces if p.site == name and p not in picked]
            await first([*picked, *sorted(rest, key=lambda p: p.published, reverse=True)])

        async def parts(name: str) -> None:
            subjects = next(g.get("parts", {}) for g in self.rules["groups"] if g["id"] == name)
            each = [[p for p in queues[name] if p.part == s] for s in subjects if s not in covered]
            room = max(0, self.short[name] - len(done[name]))
            await asyncio.gather(*(first(wanted) for wanted in [e for e in each if e][:room]))

        async def take(name: str, wanted: int) -> None:
            while wanted > 0 and queues[name]:
                batch, queues[name] = queues[name][:wanted], queues[name][wanted:]
                found = [r for r in await asyncio.gather(*(self.write(p, day) for p in batch)) if r]
                done[name] += found
                wanted -= len(found)

        await asyncio.gather(*(site(name) for name in sorted(self.missing)))
        await asyncio.gather(*(parts(name) for name in self.short))
        await asyncio.gather(*(take(name, places - len(done[name])) for name, places in self.short.items()))
        for name in self.short:
            await take(name, sum(self.short.values()) - sum(map(len, done.values())))
        return [r for name in queues for r in done[name]]

    # --- One read ----------------------------------------------------------------------------------

    async def write(self, piece: Piece, day: date) -> shelf.Read | None:
        """Read one piece in full, sum it up, and check the summary against it."""
        try:
            try:
                text = await open_piece(self.fetcher, piece.url)
            except Closed:
                if not piece.body:
                    raise
                text = Text(piece.title, piece.body, piece.published)
            if not self.rules["least_words"] <= text.words <= self.rules["most_words"]:
                raise CannotRead(f"{text.words} words")
            answer = await self._sum_up(piece, text)
        except (CannotRead, ModelFailed) as problem:
            log.info("READ_LEFT_OUT %s: %s", piece.url, problem)
            return None
        # Some pages make a whole card the link, so its words hold a date and a teaser as well.
        title = text.title if len(text.title) >= 8 and text.title in piece.title else piece.title
        return {
            "id": shelf.read_id(day, piece.url),
            "group": piece.group,
            "subject": piece.part,
            "title": short_title(title),
            "by": answer["by"] or piece.who,
            "publisher": piece.publisher,
            "url": without_tracking(piece.url),
            "published": piece.published,
            "minutes": max(1, round(text.words / 230)),
            **{k: answer[k] for k in ("summary", "points", "why")},
        }

    async def _sum_up(self, piece: Piece, text: Text) -> dict[str, Any]:
        source = as_source(piece, text)
        details = {"title": piece.title, "publisher": piece.publisher, "published": piece.published,
                   "usual author": piece.who, "byline": text.author}  # fmt: skip
        group = next(g for g in self.rules["groups"] if g["id"] == piece.group)
        message = f"{self.about_reader()}\nPicked for: {group['name']}: {group['wanted']}\n"
        message += f"The piece: {json.dumps(details, ensure_ascii=False)}\n\n"
        message += documents([{"title": text.title, "text": text.body[:SUM_UP]}])
        problems: list[str] = []
        for _ in range(2):
            fix = "\n\nfix:\n- " + "\n- ".join(problems[:12]) if problems else ""
            answer = await self.ai.ask("reads-writer", message + fix)
            if answer["skip"]:
                raise CannotRead(answer["skip"])
            problems = await self.check(answer, source)
            if not problems:
                return answer
        raise CannotRead(f"failed its checks: {problems[0]}")

    async def check(self, answer: dict[str, Any], source: Source) -> list[str]:
        """The same first two gates as a story: code, then a model that only judges support."""
        words = " ".join([answer["summary"], *answer["points"]])
        problems = in_sources(words, [source]) + in_sources(answer["why"], [source], numbers_only=True)
        for name in sorted(facts.names(f"{answer['by']}.")):
            if not facts.name_known(name, source.known):
                problems.append(f"The name {name} isn't in the source.")
        count = len(answer["summary"].split())
        if not 25 <= count <= 70:
            problems.append(f"The summary has {count} words. It should have 35 to 55.")
        if len(answer["points"]) != 3:
            problems.append("Give three points.")
        if ADVICE.search(f"{words} {answer['why']}"):
            problems.append("Don't suggest buying, selling or holding.")
        if problems:
            return problems
        lines = {str(n): s for n, s in enumerate([*sentences(answer["summary"]), *answer["points"]])}
        mark = config("scoring")["checks"]["support_pass_mark"] - 0.15
        for number, chance in (await supported(self.ai, lines, [source], REPORTED, NOT_REPORTED)).items():
            if chance < mark:
                problems.append(f'The text may not support this: "{lines[number]}"')
        return problems


def as_source(piece: Piece, text: Text) -> Source:
    named = ", ".join(n for n in (piece.who, text.author, piece.publisher) if n)
    day = piece.published if len(piece.published) == 10 else ""
    return Source(
        "s1", named, piece.publisher, "official", "original", piece.title, piece.url, day,
        f"{text.title}\n{text.body}",
    )  # fmt: skip


# --- A podcast of one read -------------------------------------------------------------------------


class Narrator:
    """Turns one read into a two-host podcast of a few minutes."""

    def __init__(self, profile: Profile, blobs: Blobs, tables: Tables, fetcher: Fetcher, ai: Foundry) -> None:
        self.profile, self.blobs, self.tables = profile, blobs, tables
        self.fetcher, self.ai = fetcher, ai

    def say(self, wanted: str, words: str) -> None:
        shelf.set_podcast(self.tables, wanted, state="making", now=words)

    async def run(self, read: shelf.Read) -> None:
        with step("read_podcast", read=read["id"]):
            self.say(read["id"], "Opening the piece")
            try:
                text = await open_piece(self.fetcher, read["url"])
            except Closed:
                in_feed = await open_in_feed(self.fetcher, read)
                if in_feed is None:
                    raise
                text = in_feed
            self.say(read["id"], "Writing the script")
            voices = voice.pair(self.profile["voices"]["pair"])
            lines, titles = await self.write_script(read, text, voice.PACE[voices["family"]])
            self.say(read["id"], "Recording the voices")
            parts, used, _ = await voice.record(self.ai, lines, voices["id"])
            for part in parts:
                part.title = titles[part.story]
            self.say(read["id"], "Putting it together")
            cover = (ROOT / "app" / "audio" / "cover.png").read_bytes()
            now = datetime.now(UTC)
            name = f"Read: {read['title']}"
            episode = await asyncio.to_thread(mix.build, parts, name, now.date().isoformat(), cover)
        folder = shelf.folder(read["id"])
        captions = mix.webvtt(episode.lines, voice.names_of(used)).encode()
        chapters = [{"startTime": c["start"], "title": c["title"]} for c in episode.chapters]
        self.blobs.write(f"{folder}/audio.mp3", episode.mp3, "audio/mpeg")
        self.blobs.write(f"{folder}/transcript.vtt", captions, "text/vtt")
        write_json(self.blobs, f"{folder}/chapters.json", {"version": "1.2.0", "chapters": chapters})
        shelf.set_podcast(
            self.tables,
            read["id"],
            state="ready",
            ready_at=iso(now),
            seconds=episode.seconds,
            bytes=len(episode.mp3),
            voices=used["label"],
            chapters=episode.chapters,
            lines=episode.lines,
            bars=episode.bars,
            # Podcast apps show these, and the read's own list may be gone by then.
            read={k: read[k] for k in ("title", "by", "publisher", "url", "summary")},
        )
        log.info(
            "READ_PODCAST_READY read=%s seconds=%.0f lufs=%.1f peak=%.1f",
            read["id"],
            episode.seconds,
            episode.lufs,
            episode.peak_db,
        )

    async def write_script(
        self, read: shelf.Read, text: Text, pace: int
    ) -> tuple[list[script.Line], dict[str, str]]:
        """Write the script and check each line against the piece. Lines that still fail are cut."""
        aim = round(min(5.0, max(2.5, text.words / 350)) * pace)
        published = parse_stamp(read["published"])
        details = "\n".join(
            [
                f"Title: {read['title']}",
                f"By: {read['by'] or read['publisher']}",
                f"Publisher: {read['publisher']}",
                f"Published: {script.spoken_date(published.date()) if published else read['published']}",
                f"The listener's work: {self.profile['reader']['role']}",
            ]
        )
        message = (
            f"Aim for about {aim} words in all, and never more than {round(aim * 1.3)}.\n{details}\n\n"
            f"{documents([{'title': text.title, 'text': text.body[:LETTERS]}])}"
        )
        lines: list[script.Line] = []
        titles: dict[str, str] = {}
        problems: dict[int, str] = {}
        for attempt in range(TRIES):
            fix = ""
            if problems:
                wrong = [f'"{lines[n]["text"]}" ({why})' for n, why in list(problems.items())[:15]]
                last = json.dumps(lines, ensure_ascii=False)
                fix = f"\n\nLast script:\n{last}\n\nfix:\n- " + "\n- ".join(wrong)
            fresh, names = in_order((await self.ai.ask("reads-script", message + fix))["parts"])
            found = await self.check_lines(fresh, details, f"{text.title}\n{text.body}")
            if not lines or len(found) < len(problems):
                lines, titles, problems = fresh, names, found
            if not problems:
                return lines, titles
            first = next(iter(found.values()), "")
            log.info("READ_SCRIPT_CHECK attempt=%d problems=%d first=%s", attempt + 1, len(found), first)
        kept = without(lines, problems)
        if spoken_words(kept) < 0.6 * spoken_words(lines):
            raise CannotRead("too little of the script passed its checks")
        return kept, titles

    async def check_lines(self, lines: list[script.Line], details: str, body: str) -> dict[int, str]:
        """Problems by line number, found the same way as in the daily script."""
        known = f"{details}\n{body}"
        problems: dict[int, str] = {}
        asked: dict[str, dict[str, str]] = {}
        for number, line in enumerate(lines):
            text = line["text"]
            if len(text.split()) > script.MOST_WORDS + 4:
                problems[number] = f"over {script.MOST_WORDS} words"
            elif re.search(r"https?:|www\.|\w\.(?:com|org|io)\b", text):
                problems[number] = "reads out a web address"
            elif found := script.numbers_not_in(text, known):
                problems[number] = found.replace("the approved story", "the piece")
            elif facts.made_up_quotes(text, known):
                problems[number] = "quotes something the piece doesn't say"
            elif ADVICE.search(text):
                problems[number] = "sounds like advice about money"
            elif "in the app" not in text and script.states_something(text, line["speaker"]):
                asked.setdefault(line["story"], {})[str(number)] = (
                    f"Is everything this line states supported by the piece? Line: {text}"
                )
        for questions in asked.values():
            state = {"details": details, "piece": clean.relevant(body, " ".join(questions.values()), 24_000)}
            keys = list(questions)
            for start in range(0, len(keys), 10):
                part = {k: questions[k] for k in keys[start : start + 10]}
                answers = await self.ai.yes_or_no(state, part, script.SUPPORTED, script.UNSUPPORTED)
                for key, chance in answers.items():
                    # The host reacts, which sounds less certain without being wrong.
                    if chance < (0.25 if lines[int(key)]["speaker"] == "host" else 0.5):
                        problems[int(key)] = "says something the piece doesn't"
        return problems


def spoken_words(lines: list[script.Line]) -> int:
    return sum(len(line["text"].split()) for line in lines)


def in_order(parts: list[dict[str, Any]]) -> tuple[list[script.Line], dict[str, str]]:
    """One list of lines, each under its part, with short turns by one speaker joined up."""
    lines: list[script.Line] = []
    titles: dict[str, str] = {}
    for number, part in enumerate(parts, 1):
        name = f"part-{number}"
        titles[name] = tidy(part["title"])[:80] or f"Part {number}"
        for line in part["lines"]:
            text, last = tidy(line["text"]), lines[-1] if lines else None
            if last and last["story"] == name and last["speaker"] == line["speaker"]:
                if len(f"{last['text']} {text}".split()) <= script.MOST_WORDS:
                    last["text"] = f"{last['text']} {text}".strip()
                    continue
            if text:
                lines.append({"story": name, "speaker": line["speaker"], "text": text})
    return lines, titles


def without(lines: list[script.Line], problems: dict[int, str]) -> list[script.Line]:
    """Cut the lines that failed. A question goes too when its answer has gone."""
    gone = set(problems)
    for number in problems:
        before = lines[number - 1] if number else None
        if before and before["story"] == lines[number]["story"] and before["text"].endswith("?"):
            gone.add(number - 1)
    kept = [line for number, line in enumerate(lines) if number not in gone]
    turns = Counter(line["story"] for line in kept)
    return [line for line in kept if turns[line["story"]] >= 2]


# --- Running it ------------------------------------------------------------------------------------


async def find_reads(day: date | None = None) -> list[shelf.Read]:
    blobs, tables = open_blobs(), open_tables()
    profile = load(blobs)
    if profile is None:
        return []
    day = day or datetime.now(zone(profile)).date()
    fetcher = Fetcher()
    ai = Foundry(Usage(tables, profile, "weekly-reads"))
    try:
        return await Finder(profile, blobs, tables, fetcher, ai).run(day)
    except Exception:
        log.exception("WEEKLY_READS_FAILED day=%s", day)
        shelf.set_finding(blobs, "", "failed")
        return []
    finally:
        await fetcher.close()
        await ai.close()


def in_words(problem: Exception) -> str:
    """What the reader sees. The log has the details."""
    if isinstance(problem, CannotRead):
        return f"This one can't become a podcast: {problem}."
    if isinstance(problem, voice.NoVoice | ModelFailed):
        return "The script or the voices didn't come out right this time. Try again in a few minutes."
    return "Something went wrong while making it. Try again in a few minutes."


async def make_podcast(wanted: str) -> None:
    blobs, tables = open_blobs(), open_tables()
    profile, found = load(blobs), shelf.find(blobs, tables, wanted)
    if profile is None or found is None:
        return
    fetcher = Fetcher()
    ai = Foundry(Usage(tables, profile, f"read-{wanted}"))
    try:
        await Narrator(profile, blobs, tables, fetcher, ai).run(found)
    except Exception as problem:
        log.exception("READ_PODCAST_FAILED read=%s", wanted)
        shelf.set_podcast(tables, wanted, state="failed", problem=in_words(problem))
    finally:
        await fetcher.close()
        await ai.close()


def main() -> None:
    options = argparse.ArgumentParser()
    options.add_argument("--podcast", default="", help="the ID of a read to make a podcast of")
    options.add_argument("--date", type=date.fromisoformat, default=None)
    args = options.parse_args()
    telemetry.start()
    asyncio.run(make_podcast(args.podcast) if args.podcast else find_reads(args.date))


if __name__ == "__main__":
    main()
