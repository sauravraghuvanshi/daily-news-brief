"""Gather what every source published since the last edition.

Each source is asked only for what changed. One that fails is skipped and tried again next time,
and its health is kept so that About this brief can show it.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlsplit

from ..profile import Profile
from ..profile import sources as active_sources
from ..security.fetch_guard import Blocked, Fetcher, FetchFailed
from ..settings import config
from ..store.blobs import Blobs, read_json, write_json
from ..store.models import Item
from ..store.tables import Tables
from ..telemetry import log, step
from . import clean
from .dates import iso, parse_stamp
from .sources import open_source, read

UNDATED_PAGES = 5  # article pages opened per source to find a date
AT_ONCE = 10  # more than this starves a small machine, and good sources time out


@dataclass
class Collected:
    items: list[Item] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)  # names of sources that didn't answer


class Collector:
    def __init__(self, fetcher: Fetcher, blobs: Blobs, tables: Tables) -> None:
        self.fetcher, self.blobs, self.tables = fetcher, blobs, tables
        self._slots = asyncio.Semaphore(AT_ONCE)

    async def run(self, profile: Profile, since: datetime, until: datetime) -> Collected:
        found = Collected()
        chosen = active_sources(profile)
        with step("collect", sources=len(chosen)) as span:
            results = await asyncio.gather(*(self._one(s, since, until) for s in chosen))
            # Most failures are a slow moment, so everything that failed gets a second try.
            again = [n for n, items in enumerate(results) if items is None]
            for n, items in zip(
                again, await asyncio.gather(*(self._one(chosen[n], since, until) for n in again)), strict=True
            ):
                results[n] = items
            span.set_attribute("second_tries", len(again))
        for source, items in zip(chosen, results, strict=True):
            if items is None:
                found.failed.append(source["name"])
            else:
                found.items += [i for i in items if in_window(i, since, until)]
        log.info("COLLECTED items=%d failed=%d", len(found.items), len(found.failed))
        return found

    async def _one(self, source: dict[str, Any], since: datetime, until: datetime) -> list[Item] | None:
        async with self._slots:
            return await self.one(source, since, until)

    async def one(self, source: dict[str, Any], since: datetime, until: datetime) -> list[Item] | None:
        """Read one source. Returns None when it failed."""
        now = datetime.now(UTC)
        health = await asyncio.to_thread(self.tables.get, "sources", "source", source["id"]) or {}
        cache_name = f"runs/sources/{source['id']}.json"
        cache = await asyncio.to_thread(read_json, self.blobs, cache_name, {}) or {}
        headers = {}
        if cache.get("items") and cache.get("url") == source["url"]:
            if cache.get("etag"):
                headers["If-None-Match"] = cache["etag"]
            if cache.get("modified"):
                headers["If-Modified-Since"] = cache["modified"]
        try:
            page = await open_source(self.fetcher, source, since, headers)
            if page.status == 304:
                items = [Item(**i) for i in cache["items"]]
            else:
                items = await asyncio.to_thread(read, source, page, now)
                items += await self._older_pages(source, items, since, now)
                await self._date(source, items, cache, now)
                items.sort(key=lambda i: i.published, reverse=True)
                # A few busy feeds carry more than a day in 100 items, so keep plenty.
                kept = [i.as_dict() for i in items if i.published][:200]
                cache |= {
                    "url": source["url"],
                    "items": kept,
                    "etag": page.headers.get("etag", ""),
                    "modified": page.headers.get("last-modified", ""),
                }
                await asyncio.to_thread(write_json, self.blobs, cache_name, cache)
            dated = [i.published for i in items if i.published]
            health |= {"ok": True, "last_ok": iso(now), "newest": max(dated, default=""), "failed_days": 0}
            health |= {"items": len(items), "problem": ""}
        except (Blocked, FetchFailed, ValueError, KeyError, TypeError) as problem:
            items = None
            today = now.date().isoformat()
            if health.get("last_failed_day") != today:
                health["failed_days"] = health.get("failed_days", 0) + 1
            health |= {"ok": False, "problem": str(problem)[:200], "last_failed_day": today}
            log.info("SOURCE_FAILED %s: %s", source["id"], str(problem)[:120])
        health |= {"id": source["id"], "name": source["name"], "url": source["url"], "checked": iso(now)}
        health |= {"topic": source["topic"], "layer": source["layer"]}
        await asyncio.to_thread(self.tables.put, "sources", "source", source["id"], health)
        return items

    async def _older_pages(
        self, source: dict[str, Any], items: list[Item], since: datetime, now: datetime
    ) -> list[Item]:
        """A busy list fills a page in a few hours, so read on until the last edition."""
        found = items
        older: list[Item] = []
        for number in range(2, source.get("pages", 1) + 1):
            if not found or min(i.published for i in found) < iso(since):
                break
            page = await open_source(self.fetcher, {**source, "url": f"{source['url']}/{number}"}, since)
            found = await asyncio.to_thread(read, source, page, now)
            older += found
        return older

    async def _date(self, source: dict[str, Any], items: list[Item], cache: dict, now: datetime) -> None:
        """Work out dates the page didn't give: open the article, or use the day we first saw it."""
        first_visit = "seen" not in cache
        seen: dict[str, str] = cache.setdefault("seen", {})
        opened = 0
        for item in items:
            if item.published:
                continue
            if item.id in seen:
                item.published = seen[item.id]
                continue
            if not first_visit and opened < UNDATED_PAGES:
                opened += 1
                try:
                    page = await self.fetcher.get(item.url)
                    when = (await asyncio.to_thread(clean.article, page)).published
                except (Blocked, FetchFailed, ValueError):
                    when = ""
                # Seen for the first time today, and undated: today is the best answer there is.
                item.published = when or iso(now)
            # On the first visit everything looks new, so undated items wait for the next one.
            seen[item.id] = item.published
        if len(seen) > 3000:
            cache["seen"] = dict(list(seen.items())[-2000:])


def in_window(item: Item, since: datetime, until: datetime) -> bool:
    when = parse_stamp(item.published)
    if when is None:
        return False
    if item.day_only:
        # "22 December" could be any hour of that day. If we've carried it, a later step drops it.
        return since.date() <= when.date() <= until.date()
    return since <= when <= until


def site_label(host: str) -> str:
    """The part of a host that names its owner: "kimi" for both www.kimi.com and platform.kimi.ai."""
    parts = host.lower().removeprefix("www.").split(".")
    if parts[-1] in ("google", "microsoft", "aws"):
        return parts[-1]
    if len(parts) > 2 and len(parts[-1]) == 2 and parts[-2] in ("co", "com", "gov", "org", "net", "ac"):
        return parts[-3]
    return parts[-2] if len(parts) > 1 else host


def publisher_of(url: str) -> tuple[str, str, str]:
    """The name, owner and layer for an address, from the source list when we know the site."""
    host = urlsplit(url).netloc.lower().removeprefix("www.")
    for source in config("sources")["sources"]:
        own = urlsplit(source["url"]).netloc.lower().removeprefix("www.")
        if source["kind"] != "huggingface" and (host == own or own.endswith("." + host)):
            name = source["name"]
            for ending in (" what's new", " changelog", " release notes", " press releases", " newsroom"):
                name = name.removesuffix(ending)
            return name, source.get("owner", source["name"]), source["layer"]
    # Another site of a company we know, such as its documentation or its price page.
    shared = ("substack", "github", "medium", "feedburner", "githubusercontent", "huggingface")
    for source in config("sources")["sources"]:
        label = site_label(urlsplit(source["url"]).netloc)
        if label == site_label(host) and label not in shared:
            owner = source.get("owner", source["name"])
            return (owner if source["layer"] == "official" else host), owner, source["layer"]
    return host, host, "reporting"


NEVER = ("linkedin.com", "x.com", "twitter.com", "instagram.com", "reddit.com", "facebook.com", "threads.net")


def is_social(url: str) -> bool:
    host = urlsplit(url).netloc.lower()
    return any(host == name or host.endswith("." + name) for name in NEVER)


def recent(items: list[Item], hours: int, now: datetime) -> list[Item]:
    edge = iso(now - timedelta(hours=hours))
    return [i for i in items if i.published >= edge]
