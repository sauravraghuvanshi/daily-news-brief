"""The weekly check: what did the brief miss?

It compares the week with sources the app never builds an edition from. A story is big when two of
them carry it, or when the release tracker lists a model from a lab the reader follows. For each
big story we missed, the report gives the reason and a fix.

    python -m app.jobs.weekly              check the week, and save the report
    python -m app.jobs.weekly --look-back  before launch: could our sources have carried them?
"""

from __future__ import annotations

import argparse
import asyncio
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from typing import Any
from urllib.parse import urlsplit

from .. import telemetry
from ..agents.client import Foundry, ModelFailed, documents
from ..news import clean
from ..news.collect import Collector
from ..news.dates import iso, parse_stamp
from ..news.sources import read
from ..profile import Profile, followed, load, sources, zone
from ..security.fetch_guard import Blocked, Fetcher, FetchFailed
from ..settings import config
from ..store import blobs as open_blobs
from ..store import library
from ..store import tables as open_tables
from ..store.blobs import Blobs, read_json, write_json
from ..store.models import Event, Item, short_id
from ..store.tables import Tables
from ..telemetry import log, step
from ..usage import Usage

SAME = "Are these two descriptions about the same news event?"


@dataclass
class Big:
    event: Event
    told_by: set[str] = field(default_factory=set)
    carried_by: str = ""
    reason: str = ""
    fix: str = ""


class WeeklyCheck:
    def __init__(self, profile: Profile, blobs: Blobs, tables: Tables, fetcher: Fetcher, ai: Foundry) -> None:
        self.profile, self.blobs, self.tables = profile, blobs, tables
        self.fetcher, self.ai = fetcher, ai
        self.unread: list[str] = []

    # --- What was big this week --------------------------------------------------------------

    async def big_stories(self, since: datetime, until: datetime, every: bool = False) -> list[Big]:
        """The week's big stories. With `every`, all that were reported, biggest first."""
        found = await asyncio.gather(
            *(self._read(s, since, until) for s in config("sources")["check_sources"])
        )
        events = [e for part in found for e in part]
        if not events:
            return []
        vectors = await self.ai.embed([f"{e.title} ({', '.join(e.companies)})" for e in events])
        for event, vector in zip(events, vectors, strict=True):
            event.vector = vector
        groups: list[Big] = []
        for event in sorted(events, key=lambda e: -e.importance):
            home = next((g for g in groups if clean.same_event(g.event, event, 0.66)), None)
            if home is None:
                groups.append(Big(event, {event.items[0].source}))
            else:
                home.told_by.add(event.items[0].source)
        names = {n.lower() for n in followed(self.profile)}

        def lab_followed(event: Event) -> bool:
            return any(c.lower() in n or n in c.lower() for c in event.companies for n in names if len(n) > 2)

        def is_big(group: Big) -> bool:
            return len(group.told_by) >= 2 or ("llm-releases" in group.told_by and lab_followed(group.event))

        soft = ("research", "discussion", "product")  # rarely the news people would ask about
        ranked = sorted(
            groups, key=lambda g: (not is_big(g), -len(g.told_by), g.event.kind in soft, -g.event.importance)
        )
        return ranked if every else [g for g in ranked if is_big(g)]

    async def _read(self, source: dict[str, Any], since: datetime, until: datetime) -> list[Event]:
        """List the events one check source reported this week."""
        now = datetime.now(UTC)
        try:
            page = await self.fetcher.get(source["url"], newest_part=source["kind"] == "feed")
            items = await asyncio.to_thread(read, source, page, now)
        except (Blocked, FetchFailed, ValueError) as problem:
            log.warning("CHECK_SOURCE_FAILED %s: %s", source["id"], problem)
            self.unread.append(source["name"])
            return []
        recent = [
            i for i in items if (w := parse_stamp(i.published)) and since.date() <= w.date() <= until.date()
        ]
        events: list[Event] = []
        for item in recent[:25]:
            text = item.text
            try:
                article = await asyncio.to_thread(clean.article, await self.fetcher.get(item.url))
                text = article.text or text
                # A list page can put the wrong date beside an old issue. The article knows its own.
                when = parse_stamp(article.published)
                if when and when.date() < since.date():
                    continue
            except (Blocked, FetchFailed, ValueError) as problem:
                log.info("CHECK_ARTICLE_NOT_OPENED %s: %s", source["id"], problem)
            window = f"{since:%Y-%m-%d} to {until:%Y-%m-%d}"
            message = (
                f"Window: {window}. Published {item.published[:10]}. Source: {source['name']}: {item.title}"
            )
            try:
                answer = await self.ai.ask(
                    "digest", f"{message}\n{documents([{'title': item.title, 'text': text[:40_000]}])}"
                )
            except ModelFailed as problem:
                log.warning("DIGEST_FAILED %s: %s", source["id"], problem)
                continue
            for found in answer["events"]:
                when = parse_stamp(found["happened_on"])
                if when and not since - timedelta(days=1) <= when <= until + timedelta(days=1):
                    continue
                own = Item(
                    source["id"],
                    source["name"],
                    "check",
                    item.url,
                    found["what"],
                    published=iso(when) if when else item.published,
                )
                events.append(
                    Event(f"c{short_id(source['id'] + found['what'])}", found["what"], [own], "", found["kind"], found["companies"],
                          importance=1.0 if found["headline"] else 0.5)
                )  # fmt: skip
        return events

    # --- Did we carry it? --------------------------------------------------------------------

    async def _best(self, event: Event, others: list[tuple[str, list[float], Any]]) -> tuple[Any, float]:
        """The closest of our own stories, if a second opinion agrees it's the same event."""
        ranked = sorted(others, key=lambda o: -clean.similarity(event.vector, o[1]))[:3]
        for text, vector, thing in ranked:
            alike = clean.similarity(event.vector, vector)
            if alike < 0.42:
                break
            answer = await self.ai.yes_or_no(
                {"one": event.title, "two": text},
                {"same": SAME},
                "Yes, the same event or release.",
                "No, a different event.",
            )
            if answer["same"] >= 0.5:
                return thing, alike
        return None, 0.0

    async def run(self, day: date) -> dict[str, Any]:
        until = datetime.now(UTC)
        since = until - timedelta(days=7)
        with step("weekly_check"):
            big = await self.big_stories(since, until)
            stories = library.recent_stories(self.tables, day + timedelta(days=1), 7)
            ours = [(f"{s['headline']}. {s['summary']}", s.get("vector") or [], s) for s in stories]
            seen = await self._seen_items(day)
            for item in big:
                story, _ = await self._best(item.event, ours)
                if story:
                    item.carried_by = story["id"]
                else:
                    await self._explain(item, seen)
        missed = [b for b in big if not b.carried_by]
        report = {
            "date": day.isoformat(),
            "from": since.date().isoformat(),
            "big": len(big),
            "carried": len(big) - len(missed),
            "text": _count(len(big), len(big) - len(missed), self.unread),
            "missed": [
                {"what": b.event.title, "reason": b.reason, "fix": b.fix, "url": b.event.items[0].url}
                for b in missed
            ],
        }
        write_json(self.blobs, library.WEEKLY_CHECK, report)
        log.info("WEEKLY_CHECK big=%d carried=%d", len(big), report["carried"])
        return report

    async def _seen_items(self, day: date) -> list[tuple[str, list[float], tuple[str, str]]]:
        """Everything our sources brought in this week, with how far each item got."""
        seen: dict[str, tuple[str, list[float], tuple[str, str]]] = {}
        for back in range(8):
            run = (day - timedelta(days=back)).isoformat()
            for event in (read_json(self.blobs, f"runs/{run}/events.json") or {"result": []})["result"]:
                seen[event["title"]] = (event["title"], event["vector"], ("seen", ""))
            chosen = (read_json(self.blobs, f"runs/{run}/choose.json") or {"result": {"dropped": []}})[
                "result"
            ]
            written = (read_json(self.blobs, f"runs/{run}/stories.json") or {"result": {"dropped": []}})[
                "result"
            ]
            for drop in chosen["dropped"] + written["dropped"]:
                if drop["title"] in seen:
                    text, vector, _ = seen[drop["title"]]
                    seen[drop["title"]] = (text, vector, ("dropped", drop["why"]))
        return list(seen.values())

    async def _explain(self, item: Big, seen: list[tuple[str, list[float], tuple[str, str]]]) -> None:
        how, _ = await self._best(item.event, seen)
        if how is None:
            where = urlsplit(item.event.items[0].url).netloc.removeprefix("www.")
            item.reason, item.fix = (
                "None of our sources had it.",
                f"Add a source that covers it. {where} did.",
            )
        elif how[0] == "dropped":
            item.reason, item.fix = (
                f"We chose it, but left it out: {how[1]}.",
                "Nothing to change if the check was right.",
            )
        else:
            item.reason = "We saw it, but other stories scored higher."
            item.fix = "Follow the company or topic in Interests, if you want more like it."

    async def _on_our_sites(self, event: Event) -> Item | None:
        """A busy feed holds only a day or two, so ask a search that sees nothing but our sources."""
        hosts = sorted({urlsplit(s["url"]).netloc.removeprefix("www.") for s in sources(self.profile)})
        tools = [
            {"type": "web_search", "search_context_size": "low", "filters": {"allowed_domains": hosts[:95]}}
        ]
        told = event.items[0].published
        try:
            answer = await self.ai.ask(
                "scout",
                f"Task: sources\nEvent: {event.title}\nReported by a newsletter on {told[:10]}. Return only pages about this same event.",
                tools=tools,
            )
        except ModelFailed as problem:
            log.warning("SEARCH_FAILED look back: %s", problem)
            return None
        for link in answer["links"]:
            when = parse_stamp(link["published"])
            if when and when.date() <= (parse_stamp(told) or when).date() + timedelta(days=1):
                same = await self.ai.yes_or_no(
                    {"one": event.title, "two": f"{link['title']}. {link['what']}"},
                    {"same": SAME},
                    "Yes, the same event or release.",
                    "No, a different event.",
                )
                if same["same"] >= 0.5:
                    return Item(
                        "search", link["publisher"], "search", link["url"], link["title"], published=iso(when)
                    )
        return None

    async def look_back(self, day: date) -> dict[str, Any]:
        """Before there are editions to compare: did our sources carry each big story in time?"""
        until = datetime.now(UTC)
        since = until - timedelta(days=7)
        await Collector(self.fetcher, self.blobs, self.tables).run(self.profile, since, until)
        big = await self.big_stories(since, until, every=True)
        items: dict[str, Item] = {}
        for source in sources(self.profile):
            cache = read_json(self.blobs, f"runs/sources/{source['id']}.json") or {}
            for raw in cache.get("items", []):
                if raw["published"] >= iso(since - timedelta(days=1)):
                    items[raw["id"]] = Item(**raw)
        listed = list(items.values())
        vectors = await self.ai.embed([f"{i.title}. {i.text[:200]}" for i in listed])
        ours = [
            (f"{i.publisher}: {i.title}. {i.text[:200]}", v, i) for i, v in zip(listed, vectors, strict=True)
        ]
        rows = []
        for one in big[:30]:
            item, _ = await self._best(one.event, ours)
            if item is None:
                item = await self._on_our_sites(one.event)
            rows.append(
                {
                    "what": one.event.title,
                    "told_by": sorted(one.told_by),
                    "ours": item.publisher if item else "",
                    "url": item.url if item else one.event.items[0].url,
                }
            )
        return {
            "big": len(rows),
            "carried": sum(bool(r["ours"]) for r in rows),
            "items_compared": len(listed),
            "rows": rows,
        }


def _count(big: int, carried: int, unread: list[str]) -> str:
    text = f"{big} big {'story' if big == 1 else 'stories'} this week. We carried {carried}."
    if not big:
        text = "No big stories were found to compare this week."
    return f"{text} We couldn't read {' or '.join(unread)}." if unread else text


async def work(look_back: bool) -> dict[str, Any] | None:
    blobs, tables = open_blobs(), open_tables()
    profile = load(blobs)
    if profile is None:
        return None
    fetcher = Fetcher()
    ai = Foundry(Usage(tables, profile, "weekly-check"))
    check = WeeklyCheck(profile, blobs, tables, fetcher, ai)
    day = datetime.now(zone(profile)).date()
    try:
        return await (check.look_back(day) if look_back else check.run(day))
    finally:
        await fetcher.close()
        await ai.close()


def main() -> None:
    options = argparse.ArgumentParser()
    options.add_argument("--look-back", action="store_true")
    args = options.parse_args()
    telemetry.start()
    report = asyncio.run(work(args.look_back))
    if args.look_back and report:
        print(
            f"{report['big']} big stories. Our sources carried {report['carried']}. Compared with {report['items_compared']} items."
        )
        for row in report["rows"]:
            print(
                f"- {'yes' if row['ours'] else 'NO '} | {row['what']} | {', '.join(row['told_by'])} | {row['ours']} {row['url']}"
            )


if __name__ == "__main__":
    main()
