"""Build one edition, from collecting to the finished podcast.

    python -m app.jobs.run_edition --kind daily --date 2027-01-04

A run's ID is its date and kind, so running it twice gives one edition. Each step saves its result,
and a restart carries on from the last finished step. A lock lets one run work at a time.
"""

from __future__ import annotations

import argparse
import asyncio
import random
import sys
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, date, datetime, timedelta
from typing import Any

from .. import telemetry
from ..agents.client import Foundry, ModelFailed
from ..audio import mix, script, voice
from ..news import markets
from ..news.check import in_sources
from ..news.collect import Collector
from ..news.dates import iso, parse_stamp
from ..news.score import Taste
from ..news.write import Newsroom, which_to_keep
from ..profile import Profile, at, last_edition_day, load, zone
from ..profile import sources as active_sources
from ..security.fetch_guard import Fetcher
from ..settings import ROOT, config
from ..store import blobs as open_blobs
from ..store import library
from ..store import tables as open_tables
from ..store.blobs import Blobs, read_json, write_json
from ..store.models import Event, Item, short_id
from ..store.tables import Tables
from ..telemetry import log, step
from ..usage import Usage
from .status_check import StatusDesk

LOCK = "runs/locks/run.lock"
CUT_OFF = timedelta(minutes=60)  # items stop this long before the edition is due


class NothingToPublish(RuntimeError):
    pass


class Run:
    def __init__(
        self,
        kind: str,
        day: date,
        profile: Profile,
        blobs: Blobs,
        tables: Tables,
        fetcher: Fetcher,
        ai: Foundry,
        scheduled: bool = False,
    ) -> None:
        self.kind, self.day, self.profile = kind, day, profile
        self.blobs, self.tables, self.fetcher, self.ai = blobs, tables, fetcher, ai
        self.id = library.edition_id(kind, day)
        self.scheduled = scheduled
        self.most = 5 if kind == "weekly" else profile["edition"]["max_stories"]
        self.state: dict[str, Any] = read_json(blobs, f"runs/{self.id}/state.json") or {
            "id": self.id, "kind": kind, "started": iso(datetime.now(UTC)), "steps": {}, "status": "running", "now": "",
        }  # fmt: skip
        self.until = self._cut_off()
        self.since = self._last_cut_off()

    # --- The window --------------------------------------------------------------------------

    def _cut_off(self) -> datetime:
        """Items stop an hour before the edition is due, or now if it's being built early."""
        if saved := self.state.get("until"):
            return datetime.fromisoformat(saved)
        schedule = self.profile["schedule"]
        ready = schedule["weekly_review"]["ready_by"] if self.kind == "weekly" else schedule["ready_by"]
        until = at(self.profile, self.day, ready) - CUT_OFF
        if not self.scheduled:
            until = min(until, datetime.now(UTC))
        self.state["until"] = until.isoformat()
        return until

    def _last_cut_off(self) -> datetime:
        if self.kind == "weekly":
            return self.until - timedelta(days=7)
        for entry in library.index(self.blobs):
            if entry["kind"] == "daily" and entry["date"] < self.day.isoformat():
                full = library.edition(self.blobs, entry["id"])
                when = parse_stamp(full["window"]["until"]) if full else None
                if when and self.until - when < timedelta(days=5):
                    return when
                break
        before = last_edition_day(self.profile, self.day)
        return at(self.profile, before, self.profile["schedule"]["ready_by"]) - CUT_OFF

    # --- Steps that save their results -------------------------------------------------------

    async def step(self, name: str, words: str, work: Callable[[], Awaitable[Any]]) -> Any:
        """Do a step once. After a restart, its saved result is used."""
        path = f"runs/{self.id}/{name}.json"
        saved = read_json(self.blobs, path)
        if saved is not None:
            return saved["result"]
        self._say(words)
        began, self.waited = time.monotonic(), 0.0
        with step(f"run.{name}", run=self.id):
            result = await work()
        write_json(self.blobs, path, {"result": result})
        # Waiting isn't work, and the next start time is worked out from the work.
        self.state["steps"][name] = round(time.monotonic() - began - self.waited, 1)
        self._save()
        return result

    def _say(self, words: str) -> None:
        self.state["now"] = words
        self._save()

    def _save(self) -> None:
        self.state["saved"] = iso(datetime.now(UTC))
        write_json(self.blobs, f"runs/{self.id}/state.json", self.state)

    # --- The run -----------------------------------------------------------------------------

    async def go(self) -> None:
        with step("run", run=self.id, kind=self.kind):
            edition = await self.text_edition()
            log.info("TEXT_READY run=%s stories=%d", self.id, len(edition["stories"]))
            await self.audio_edition(edition)
        self.state |= {"status": "done", "now": "", "problem": "", "finished": iso(datetime.now(UTC))}
        self._save()
        self._forget_sources()
        minutes = sum(self.state["steps"].values()) / 60
        if self.kind == "daily":
            library.remember(self.blobs, runs=(library.state(self.blobs)["runs"] + [round(minutes, 1)])[-20:])
        log.info("RUN_DONE run=%s minutes=%.1f", self.id, minutes)

    def _newsroom(self) -> Newsroom:
        votes = self.tables.rows("votes", "vote")
        taste = Taste(votes, library.state(self.blobs)["taste"], self.profile, datetime.now(UTC))
        return Newsroom(
            self.ai, self.fetcher, self.profile, taste, self.since, self.until, self.kind == "weekly"
        )

    async def text_edition(self) -> dict[str, Any]:
        published = library.edition(self.blobs, self.id)
        if published and "text" in self.state["steps"]:
            full = read_json(self.blobs, f"runs/{self.id}/text.json")
            return {**published, "stories": full["result"]["stories"]} if full else published
        room = self._newsroom()
        if self.kind == "weekly":
            found: dict[str, Any] = {"items": [], "failed": []}
            events = await self.step("events", "Looking back over the week", self._week_events)
        else:
            count = len(active_sources(self.profile))
            found = await self.step("collect", f"Reading {count} sources", self._collect)
            room.seen = [Item(**i) for i in found["items"]]
            # What a broker thinks of a share is a view, not a story.
            items = [i for i in room.seen if i.source not in self.calls_only]

            async def sort_items() -> list[dict[str, Any]]:
                tagged = await room.tag(await room.unfold(items))
                gaps = await room.find_gaps(tagged) if self.ai.usage.allows("extra_searches") else []
                from ..news.clean import group

                return [e.as_dict() for e in group(tagged + await room.tag(gaps))]

            events = await self.step("events", f"Sorting {len(items)} items into stories", sort_items)
        carried = library.recent_stories(self.tables, self.day, config("scoring")["already_carried"]["days"])

        async def choose() -> dict[str, Any]:
            pool = [Event.from_dict(e) for e in events]
            fresh = pool if self.kind == "weekly" else await room.drop_carried(room.shortlist(pool), carried)
            most = self.most + config("scoring")["write_extra"]
            chosen = await room.choose(room.shortlist(fresh), most)
            return {"events": [e.as_dict() for e in chosen], "dropped": room.dropped, "doubts": room.doubts}

        chosen = await self.step("choose", "Choosing the stories", choose)

        async def write() -> dict[str, Any]:
            room.dropped = []
            picked = [Event.from_dict(e) for e in chosen["events"]]
            results = await asyncio.gather(*(self._write_one(room, e) for e in picked))
            return {"stories": [s for s in results if s], "dropped": room.dropped}

        written = await self.step("stories", f"Writing and checking {len(chosen['events'])} stories", write)
        # About this brief shows what was left out, and why.
        self.state["dropped"] = [*written["dropped"], *chosen["dropped"]][:20]
        corrections = await self.step(
            "corrections",
            "Checking earlier stories",
            lambda: self._corrections(room, chosen["doubts"], carried),
        )
        shares = await self.step("markets", "Checking the markets", lambda: self._markets(room))
        return await self._publish_text(written, found["failed"], corrections, shares)

    async def _collect(self) -> dict[str, Any]:
        collector = Collector(self.fetcher, self.blobs, self.tables)
        if (self.until - datetime.now(UTC)).total_seconds() > 0:
            # Read everything once now, so the last look only fetches what changed.
            await collector.run(self.profile, self.since, self.until)
            self._say(f"Waiting for the {self.until.astimezone(zone(self.profile)):%H:%M} cut-off")
            began = time.monotonic()
            await asyncio.sleep(max(0.0, (self.until - datetime.now(UTC)).total_seconds()))
            self.waited = time.monotonic() - began
        found = await collector.run(self.profile, self.since, self.until)
        return {"items": [i.as_dict() for i in found.items], "failed": found.failed}

    async def _week_events(self) -> list[dict[str, Any]]:
        """The week's own stories, joined up where one followed another."""
        from ..news.clean import group

        events = []
        for story in library.recent_stories(self.tables, self.day, 7):
            items = [
                Item("carried", s["publisher"], "official" if s["role"] == "original" else "reporting", s["url"], s["title"],
                     story["summary"][:400], s["published_at"] or f"{story['edition'][:10]}T00:00:00Z", topic=story["topic"], owner=s.get("owner", ""))
                for s in story["sources"]
            ]  # fmt: skip
            events.append(
                Event(f"e{short_id(story['id'])}", story["headline"], items, story["topic"], story["kind"], story.get("companies", []),
                      story["score"]["relevance"], story["score"]["importance"], story.get("always", ""), story["score"], story.get("vector", []))
            )  # fmt: skip
        return [e.as_dict() for e in group(events)]

    async def _write_one(self, room: Newsroom, event: Event) -> dict[str, Any] | None:
        """Each story is saved as soon as it's done, so a restart doesn't write it twice."""
        path = f"runs/{self.id}/story-{event.id}.json"
        saved = read_json(self.blobs, path)
        if saved is None:
            try:
                story = await room.write(event)
            except ModelFailed as problem:
                log.warning("STORY_FAILED %s", problem)
                room.dropped.append({"title": event.title, "why": "the writing model didn't answer"})
                story = None
            saved = {"story": story}
            write_json(self.blobs, path, saved)
        return saved["story"]

    async def _corrections(
        self, room: Newsroom, doubts: list[dict[str, Any]], carried: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        """When a newer source shows we were wrong, fix the story and say so."""
        found = []
        by_id = {s["id"]: s for s in carried}
        for doubt in doubts[:3]:
            story = by_id.get(doubt["story"])
            sources = await room.open_sources(Event.from_dict(doubt["event"]))
            if not story or not sources:
                continue
            shown = {k: story[k] for k in ("headline", "summary", "why_it_matters")}
            try:
                answer = await self.ai.agent(
                    "checker", f"Task: correction\nOur story, published {story['edition']}: {shown}",
                    [s.brief(story["headline"], 5000) for s in sources],
                )  # fmt: skip
            except ModelFailed:
                continue
            correction = answer["correction"]
            if not correction or in_sources(correction["right"], sources):
                continue
            correction |= {"at": iso(datetime.now(UTC)), "story": story["id"], "edition": story["edition"], "headline": story["headline"],
                           "source": {"publisher": sources[0].publisher, "url": sources[0].url}}  # fmt: skip
            library.correct(self.blobs, self.tables, story, correction)
            found.append(correction)
        return found

    @property
    def calls_only(self) -> set[str]:
        return {s["id"] for s in active_sources(self.profile) if s.get("calls")}

    async def _markets(self, room: Newsroom) -> dict[str, list[Any]]:
        """How the markets closed, and what analysts said. The brief goes out without them if this fails."""
        if self.kind != "daily":
            return {"markets": [], "calls": []}
        since = (self.day - timedelta(days=config("markets")["calls"]["days"])).isoformat()
        past = [e["id"] for e in library.index(self.blobs) if since <= e["date"] < self.day.isoformat()]
        earlier = [c for i in past for c in (library.edition(self.blobs, i) or {}).get("calls", [])]
        try:
            closes, calls = await asyncio.gather(
                markets.closes(room, room.seen), markets.calls(room, room.seen, earlier)
            )
        except (ModelFailed, KeyError, ValueError) as problem:
            log.warning("MARKETS_FAILED %s: %s", type(problem).__name__, problem)
            return {"markets": [], "calls": []}
        return {"markets": closes, "calls": calls}

    async def _publish_text(
        self, written: dict[str, Any], failed: list[str], corrections: list[Any], shares: dict[str, list[Any]]
    ) -> dict[str, Any]:
        ready = written["stories"]
        kept = which_to_keep([(s["topic"], s.get("always", "")) for s in ready], self.most)
        # A weekly review is the five that mattered most, in the Editor's order.
        stories = ready[: self.most] if self.kind == "weekly" else [ready[n] for n in kept]
        if not stories:
            raise NothingToPublish("no story passed its checks, so there is nothing to publish")
        for place, story in enumerate(stories, 1):
            story |= {"id": f"{self.id}-{place:02d}", "edition": self.id, "position": place}
        desk = StatusDesk(self.fetcher, self.tables, self.profile)
        now = datetime.now(UTC)
        rows = await desk.check()
        local = now.astimezone(zone(self.profile))
        best = max(
            stories,
            key=lambda s: (
                s["status"] == "confirmed",
                s["score"].get("importance", 0) + s["score"].get("relevance", 0),
            ),
        )
        edition = {
            "id": self.id,
            "date": self.day.isoformat(),
            "kind": self.kind,
            "ready_at": iso(now),
            "window": {"since": iso(self.since), "until": iso(self.until)},
            "status": {
                "text": desk.sentence(rows, now),
                "checked_at": iso(now),
                "spoken_time": f"{local.hour % 12 or 12}:{local:%M} {local:%p}".lower(),
            },
            "one_minute": [{"story": s["id"], "text": s["one_line"]} for s in stories[:3]],
            "stories": stories,
            "remember": {"story": best["id"], "text": best["one_line"]},
            **shares,
            "notes": self._notes(failed, written["dropped"]),
            "corrections": corrections,
            "missed": self._missed(),
            "audio": None,
            "audio_note": "",
        }

        async def switch() -> dict[str, Any]:
            library.publish(self.blobs, self.tables, edition)
            return edition

        result = await self.step("text", "Publishing the text", switch)
        self.state["status"] = "text"
        self._save()
        return result

    def _notes(self, failed: list[str], dropped: list[dict[str, str]]) -> list[str]:
        notes = []
        names = list(dict.fromkeys(failed))
        if names:
            shown = ", ".join(names[:4]) + (f" and {len(names) - 4} more" if len(names) > 4 else "")
            count = "One source" if len(names) == 1 else f"{len(names)} sources"
            notes.append(f"{count} didn't answer: {shown}.")
        unchecked = [d for d in dropped if d["why"].startswith("failed its checks")]
        if unchecked:
            notes.append(
                f"We left out {len(unchecked)} {'story' if len(unchecked) == 1 else 'stories'} we couldn't confirm."
            )
        return notes

    def _missed(self) -> dict[str, Any] | None:
        """The first edition after Sunday's check carries what the week missed."""
        report = read_json(self.blobs, library.WEEKLY_CHECK)
        if self.kind != "daily" or not report or not report["missed"]:
            return None
        if any(
            e["kind"] == "daily" and report["date"] < e["date"] < self.day.isoformat()
            for e in library.index(self.blobs)
        ):
            return None
        if (self.day - date.fromisoformat(report["date"])).days > 4:
            return None
        items = report["missed"][:4]
        return {"text": "; ".join(i["what"].rstrip(".") for i in items) + ".", "items": items}

    # --- Audio -------------------------------------------------------------------------------

    async def audio_edition(self, edition: dict[str, Any]) -> None:
        if edition.get("audio"):
            return
        usage = self.ai.usage
        if not usage.allows("audio"):
            self._no_audio(edition, "No audio today: the daily spending limit was reached.")
            return
        voices = voice.pair(self.profile["voices"]["pair"])
        try:
            pace = voice.PACE[voices["family"]]
            lines = await self.step(
                "script",
                "Writing the podcast script",
                lambda: script.write_script(self.ai, edition, self.profile, pace),
            )
            self._say("Recording the podcast")
            parts, used, left_out = await voice.record(self.ai, lines, voices["id"])
        except (voice.NoVoice, ModelFailed) as problem:
            log.warning("NO_AUDIO run=%s: %s", self.id, problem)
            self._no_audio(edition, "No audio today. The text is complete.")
            return
        self._say("Mixing the episode")
        titles = {s["id"]: s["headline"] for s in edition["stories"]} | {
            "open": "Is anything down?",
            "markets": "The markets and stocks to watch" if edition.get("calls") else "The markets",
            "close": "One thing to remember",
        }
        for part in parts:
            part.title = titles[part.story]
        day = f"{self.day:%A}, {self.day.day} {self.day:%B %Y}"
        name = f"{'Weekly review' if self.kind == 'weekly' else 'Daily News Brief'}: {day}"
        cover = (ROOT / "app" / "audio" / "cover.png").read_bytes()
        with step("mix", parts=len(parts)) as span:
            episode = await asyncio.to_thread(mix.build, parts, name, self.day.isoformat(), cover)
            span.set_attribute("seconds", episode.seconds)
            span.set_attribute("lufs", episode.lufs)
        notes = []
        if used["id"] != voices["id"]:
            notes.append("Today's episode uses the backup voices.")
        numbers = [str(s["position"]) for s in edition["stories"] if s["id"] in left_out]
        if numbers:
            notes.append(
                f"Story {', '.join(numbers)} is in the text only, because its recording didn't pass."
            )
        folder = f"editions/{self.id}"
        self.blobs.write(f"{folder}/audio.mp3", episode.mp3, "audio/mpeg")
        write_json(self.blobs, f"{folder}/script.json", lines)
        self.blobs.write(
            f"{folder}/transcript.vtt", mix.webvtt(episode.lines, voice.names_of(used)).encode(), "text/vtt"
        )
        chapters = [{"startTime": c["start"], "title": c["title"]} for c in episode.chapters]
        write_json(self.blobs, f"{folder}/chapters.json", {"version": "1.2.0", "chapters": chapters})
        times = {c["story"]: c for c in episode.chapters}
        for story in edition["stories"]:
            if story["id"] in times:
                story["audio"] = {
                    "start_seconds": times[story["id"]]["start"],
                    "end_seconds": times[story["id"]]["end"],
                }
        edition["audio"] = {
            "seconds": episode.seconds, "bytes": len(episode.mp3), "ready_at": iso(datetime.now(UTC)), "voices": used["label"],
            "chapters": episode.chapters, "lines": episode.lines, "bars": episode.bars, "lufs": episode.lufs, "peak_db": episode.peak_db,
        }  # fmt: skip
        edition["audio_note"] = " ".join(notes)
        library.publish(self.blobs, self.tables, edition)
        self.state["steps"]["audio"] = 1
        log.info(
            "AUDIO_READY run=%s seconds=%.0f lufs=%.1f peak=%.1f",
            self.id,
            episode.seconds,
            episode.lufs,
            episode.peak_db,
        )

    def _no_audio(self, edition: dict[str, Any], words: str) -> None:
        edition["audio_note"] = words
        library.publish(self.blobs, self.tables, edition)

    def _forget_sources(self) -> None:
        """Article text is kept only while a run needs it. Collected items hold short snippets."""
        for name in self.blobs.list(f"runs/{self.id}/story-"):
            self.blobs.delete(name)


def in_words(problem: Exception) -> str:
    """What About this brief says. The log has the details."""
    if isinstance(problem, NothingToPublish):
        return "No story passed its checks, so there was nothing to publish."
    if isinstance(problem, ModelFailed):
        return "The AI service didn't answer, and neither did its backup."
    return "Something unexpected went wrong. The details are in the app's log."


async def build(kind: str, day: date, scheduled: bool = False) -> bool:
    """Run one edition. Returns False when another run holds the lock."""
    blobs, tables = open_blobs(), open_tables()
    profile = load(blobs)
    if profile is None:
        log.warning("There is no profile yet, so there is nothing to build.")
        return False
    with blobs.lock(LOCK) as mine:
        if not mine:
            log.info("Another run is working.")
            return False
        fetcher = Fetcher()
        ai = Foundry(Usage(tables, profile, library.edition_id(kind, day)))
        run = Run(kind, day, profile, blobs, tables, fetcher, ai, scheduled)
        if run.state["status"] == "done":
            return True
        try:
            await run.go()
        except Exception as problem:
            run.state |= {"now": "", "problem": in_words(problem)}
            run.state["tries"] = run.state.get("tries", 0) + 1
            run._save()
            log.exception("RUN_FAILED run=%s", run.id)
            raise
        finally:
            await fetcher.close()
            await ai.close()
    return True


def main() -> None:
    options = argparse.ArgumentParser()
    options.add_argument("--kind", choices=["daily", "weekly"], default="daily")
    options.add_argument("--date", type=date.fromisoformat, default=None)
    options.add_argument("--scheduled", action="store_true", help="wait for the usual cut-off time")
    args = options.parse_args()
    telemetry.start()
    random.seed()
    profile = load(open_blobs())
    day = args.date or datetime.now(zone(profile) if profile else UTC).date()
    sys.exit(0 if asyncio.run(build(args.kind, day, args.scheduled)) else 3)


if __name__ == "__main__":
    main()
