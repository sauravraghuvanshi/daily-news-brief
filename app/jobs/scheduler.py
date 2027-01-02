"""The clock inside the app.

Every half minute it asks what's due. Editions run as their own process, so a heavy step can't slow
the pages down and a crash can't take the app with it. A run that was cut short is picked up again.
All times come from the profile's time zone.
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from datetime import UTC, date, datetime, timedelta
from typing import Any

from ..agents.client import Foundry, ModelFailed
from ..news.dates import iso, parse_stamp
from ..news.score import Taste
from ..profile import DAYS, Profile, at, edition_days, load, zone
from ..profile import sources as active_sources
from ..security.fetch_guard import Fetcher
from ..settings import ROOT, config
from ..store import library
from ..store import reads as shelf
from ..store.blobs import Blobs, read_json, write_json
from ..store.models import short_id
from ..store.tables import Tables
from ..telemetry import log
from ..usage import Usage, filed_under
from . import retirements
from .alerts import send
from .status_check import StatusDesk

ACTIVE = "runs/active.json"
STATUS_EVERY = 180
REPORTS_EVERY = 900
LISTS_EVERY = 1800
KEEP_TRYING = timedelta(minutes=60)  # after an edition is due
# Azure can move the app in the middle of a recording. When it's back this soon after the edition was due,
# the podcast is still worth having, and this is long enough to make it.
SAME_DAY = timedelta(hours=12)
ONCE_MORE = timedelta(minutes=30)
LATE_AFTER = timedelta(minutes=15)


def lead_time(runs: list[float]) -> timedelta:
    """Start 90 minutes early. After ten runs, three times the slowest one, but at least 45."""
    if len(runs) < 10:
        return timedelta(minutes=90)
    normal = sorted(runs)[: max(1, len(runs) - 1)]  # one bad day shouldn't move every morning
    return timedelta(minutes=min(180.0, max(45.0, 3 * normal[-1])))


def try_again_after(failures: int) -> int:
    """Seconds to wait: a minute at first, then longer each time a run fails, up to a quarter of an hour."""
    return 60 * min(15, 2 ** max(0, failures - 1))


def due_editions(profile: Profile, day: date) -> list[tuple[str, datetime]]:
    """What should be ready on this day, and when. With no edition days, the brief is paused."""
    schedule, days = profile["schedule"], edition_days(profile)
    found: list[tuple[str, datetime]] = []
    if not days:
        return found
    if day.weekday() in days:
        found.append(("daily", at(profile, day, schedule["ready_by"])))
    review = schedule["weekly_review"]
    if DAYS[day.weekday()] == review["day"]:
        found.append(("weekly", at(profile, day, review["ready_by"])))
    return found


def ready_message(edition: dict[str, Any]) -> dict[str, str]:
    count, audio = len(edition["stories"]), edition["audio"]
    length = f", and {round(audio['seconds'] / 60)} minutes to listen to" if audio else ""
    return {
        "title": "Your brief is ready",
        "body": f"{count} stories{length}. {edition['stories'][0]['headline']}.",
        "url": "/" if edition["kind"] == "daily" else f"/archive/{edition['id']}",
        "tag": "brief",
    }


class Scheduler:
    def __init__(self, blobs: Blobs, tables: Tables) -> None:
        self.blobs, self.tables = blobs, tables
        self.fetcher = Fetcher()
        self._child: asyncio.subprocess.Process | None = None
        self._child_id = ""
        self._last: dict[str, float] = {}
        self._tasks: set[asyncio.Task[Any]] = set()
        self._plan = asyncio.Lock()  # one change to the list of runs at a time
        self.reads: set[str] = set()  # reads whose podcasts are being made, or waiting for their turn
        self._reading = asyncio.Lock()

    async def run(self) -> None:
        while True:
            try:
                await self.tick(datetime.now(UTC))
            except Exception as problem:  # the clock must survive anything
                log.exception("SCHEDULER_FAILED %s", type(problem).__name__)
            await asyncio.sleep(30)

    def _due(self, name: str, seconds: float) -> bool:
        if time.monotonic() - self._last.get(name, -1e9) < seconds:
            return False
        self._last[name] = time.monotonic()
        return True

    def _idle(self) -> bool:
        """No edition is being built."""
        return self._child is None or self._child.returncode is not None

    def _start(self, work: Any) -> None:
        task = asyncio.create_task(work)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def tick(self, now: datetime) -> None:
        profile = await asyncio.to_thread(load, self.blobs)
        if profile is None:
            if self._due("beat", STATUS_EVERY):
                log.info("STATUS_CHECK_DONE services=0")  # nothing to watch yet, and nothing wrong
            return
        if self._due("status", STATUS_EVERY):
            self._start(self._status(profile, now))
        if self._idle() and self._due("lists", LISTS_EVERY):
            self._start(self._busy_lists(profile, now))
        await self._editions(profile, now)
        local = now.astimezone(zone(profile))
        check = profile["schedule"]["weekly_check"]
        its_day = DAYS[local.weekday()] == check["day"] and bool(edition_days(profile))
        if its_day and local >= at(profile, local.date(), check["at"]):
            await self._once(f"weekly-check-{local.date()}", "app.jobs.weekly")
        plan = config("reads")
        if DAYS[local.weekday()] == plan["day"] and edition_days(profile):
            # The second time only fills the places that the first one left empty.
            for name in ("at", "again"):
                if local >= at(profile, local.date(), plan[name]):
                    await self._once(f"weekly-reads-{local.date()}-{name}", "app.jobs.reads")
        if local.hour >= 3:
            await self._daily(profile, local.date())

    # --- Status ------------------------------------------------------------------------------

    async def _status(self, profile: Profile, now: datetime) -> None:
        desk = StatusDesk(self.fetcher, self.tables, profile)
        try:
            rows = await desk.check()
            log.info("STATUS_CHECK_DONE services=%d stale=%d", len(rows), sum(r["stale"] for r in rows))
            await desk.alerts(rows, now)
            if self._due("reports", REPORTS_EVERY):
                await desk.people_reports()
        except Exception as problem:
            log.exception("STATUS_CHECK_FAILED %s", type(problem).__name__)

    async def _busy_lists(self, profile: Profile, now: datetime) -> None:
        """Some lists show only their last few hours. Read them now, so nothing is gone by morning."""
        from ..news.collect import Collector

        collector = Collector(self.fetcher, self.blobs, self.tables)
        for source in active_sources(profile):
            if source.get("often"):
                await collector.one(source, now, now)

    # --- Editions ----------------------------------------------------------------------------

    async def _editions(self, profile: Profile, now: datetime) -> None:
        local = now.astimezone(zone(profile))
        lead = lead_time((await asyncio.to_thread(library.state, self.blobs))["runs"])
        async with self._plan:
            active = await asyncio.to_thread(read_json, self.blobs, ACTIVE, [])
            before = json.dumps(active)
            known = {a["id"] for a in active}
            for kind, ready in due_editions(profile, local.date()):
                if (
                    ready - lead <= now < ready + KEEP_TRYING
                    and library.edition_id(kind, local.date()) not in known
                ):
                    active.append(self._entry(kind, local.date(), ready + KEEP_TRYING, ready, scheduled=True))
            for entry in list(active):
                if entry.get("over"):
                    await self._after(entry, active, profile, now)
                else:
                    await self._follow(entry, active, now)
            if json.dumps(active) != before:
                await asyncio.to_thread(write_json, self.blobs, ACTIVE, active)
            waiting = [a for a in active if not a.get("over")]
            if waiting and self._idle():
                path = f"runs/{waiting[0]['id']}/state.json"
                state = await asyncio.to_thread(read_json, self.blobs, path) or {}
                if self._due("launch", try_again_after(state.get("tries", 0))):
                    await self._launch(waiting[0])

    async def _follow(self, entry: dict[str, Any], active: list[dict[str, Any]], now: datetime) -> None:
        """Watch a run until it finishes, or until it's too late to try again."""
        path = f"runs/{entry['id']}/state.json"
        state = await asyncio.to_thread(read_json, self.blobs, path) or {}
        finished = state.get("status") == "done"
        ready = parse_stamp(entry["ready_at"])
        late = not finished and ready and now > ready + LATE_AFTER
        if late and self._due(f"late-{entry['id']}", 900):
            log.warning("EDITION_LATE run=%s status=%s", entry["id"], state.get("status", "not started"))
        if not finished and now < (parse_stamp(entry["stop_at"]) or now):
            return
        only_sound = state.get("status") == "text" and not entry.get("once_more")
        if only_sound and ready and now < ready + SAME_DAY:
            entry |= {"once_more": True, "stop_at": iso(now + ONCE_MORE)}
            log.info("RUN_ONCE_MORE run=%s", entry["id"])
            return
        if not finished:
            log.warning("RUN_GAVE_UP run=%s", entry["id"])
            if state:
                await asyncio.to_thread(
                    write_json, self.blobs, path, {**state, "status": "failed", "now": ""}
                )
        active.remove(entry)
        if entry["scheduled"]:
            # Remember it for a day, so the schedule doesn't start it again.
            keep = iso(now + timedelta(hours=24))
            active.append({**entry, "stop_at": keep, "over": True, "told": not finished})

    async def _after(
        self, entry: dict[str, Any], active: list[dict[str, Any]], profile: Profile, now: datetime
    ) -> None:
        """A finished edition. Say it's ready at its set time, if the reader asked for that."""
        ready = parse_stamp(entry["ready_at"])
        if now >= (parse_stamp(entry["stop_at"]) or now):
            active.remove(entry)
        elif not entry.get("told") and ready and now >= ready:
            desk = StatusDesk(self.fetcher, self.tables, profile)
            if profile["alerts"]["brief_ready"] and desk.quiet(now):
                return
            entry["told"] = True
            edition = await asyncio.to_thread(library.edition, self.blobs, entry["id"])
            if profile["alerts"]["brief_ready"] and edition:
                await asyncio.to_thread(send, self.tables, ready_message(edition))

    @staticmethod
    def _entry(
        kind: str, day: date, stop: datetime, ready: datetime | None, scheduled: bool
    ) -> dict[str, Any]:
        return {"id": library.edition_id(kind, day), "kind": kind, "date": day.isoformat(), "stop_at": iso(stop),
                "ready_at": iso(ready) if ready else "", "scheduled": scheduled}  # fmt: skip

    async def _launch(self, entry: dict[str, Any]) -> None:
        command = [
            sys.executable,
            "-m",
            "app.jobs.run_edition",
            "--kind",
            entry["kind"],
            "--date",
            entry["date"],
        ]
        if entry["scheduled"]:
            command.append("--scheduled")
        self._child = await asyncio.create_subprocess_exec(*command, cwd=ROOT)
        self._child_id = entry["id"]
        log.info("RUN_STARTED run=%s", entry["id"])

    async def build_now(self, kind: str, day: date) -> str:
        """Start an edition that isn't on the schedule, such as the first one after setup."""
        entry = self._entry(kind, day, datetime.now(UTC) + timedelta(hours=2), None, scheduled=False)
        async with self._plan:
            active = await asyncio.to_thread(read_json, self.blobs, ACTIVE, [])
            active = [a for a in active if a["id"] != entry["id"]] + [entry]
            await asyncio.to_thread(write_json, self.blobs, ACTIVE, active)
        self._last.pop("launch", None)
        self._start(self.tick(datetime.now(UTC)))
        return entry["id"]

    # --- Weekly reads ------------------------------------------------------------------------

    def start_reads(self, read_id: str = "") -> None:
        """Make a podcast of one read or, without an ID, find a new list."""
        if read_id:
            self.reads.add(read_id)
        self._start(self._reads_job(read_id))

    async def _reads_job(self, read_id: str) -> None:
        """One at a time, each in its own process, because the server is small."""
        wanted = ["--podcast", read_id] if read_id else []
        try:
            async with self._reading:
                process = await asyncio.create_subprocess_exec(
                    sys.executable, "-m", "app.jobs.reads", *wanted, cwd=ROOT
                )
                log.info("JOB_STARTED reads %s pid=%d", read_id or "list", process.pid)
                await process.wait()
        finally:
            self.reads.discard(read_id)

    # --- Small jobs --------------------------------------------------------------------------

    async def _once(self, name: str, module: str) -> None:
        """Run a module once, even if the app restarts. The mark is a file."""
        mark = f"runs/done/{name}"
        if not self._due(f"once-{name}", 600):
            return
        if await asyncio.to_thread(self.blobs.stat, mark) is None:
            await asyncio.to_thread(self.blobs.write, mark, b"started")
            process = await asyncio.create_subprocess_exec(sys.executable, "-m", module, cwd=ROOT)
            log.info("JOB_STARTED %s pid=%d", name, process.pid)

    async def _daily(self, profile: Profile, day: date) -> None:
        mark = f"runs/done/daily-{day}"
        if not self._due("daily", 900) or await asyncio.to_thread(self.blobs.stat, mark) is not None:
            return
        await asyncio.to_thread(self.blobs.write, mark, b"started")
        self._start(self._housekeeping(profile, day))

    async def _housekeeping(self, profile: Profile, day: date) -> None:
        """Test the sources, check the models once a month, and drop what's older than a year.
        On Saturdays, also look for a pattern in the votes."""
        from ..news.collect import Collector

        now = datetime.now(UTC)
        await retirements.check(self.fetcher, self.blobs, now)
        await Collector(self.fetcher, self.blobs, self.tables).run(profile, now - timedelta(days=1), now)
        await asyncio.to_thread(shelf.forget_old, self.blobs, self.tables, day)
        await asyncio.to_thread(library.forget_old, self.tables, day)
        old = library.oldest(day.isoformat())
        for row in await asyncio.to_thread(self.tables.rows, "usage", "", "", old):
            if row.get("key"):
                await asyncio.to_thread(self.tables.delete, "usage", filed_under(row, profile), row["key"])
        for row in await asyncio.to_thread(self.tables.rows, "incidents"):
            if row.get("ended") and row["ended"] < old and row.get("service"):
                await asyncio.to_thread(self.tables.delete, "incidents", row["service"], row["id"])
        if day.weekday() == 5:
            await self._suggest(profile, now)
        log.info("HOUSEKEEPING_DONE")

    async def _suggest(self, profile: Profile, now: datetime) -> None:
        votes = [v for v in self.tables.rows("votes", "vote") if not v.get("undone")]
        recent = [v for v in votes if v["at"] >= iso(now - timedelta(days=30))]
        if len(recent) < 5:
            return
        learned = Taste(votes, library.state(self.blobs)["taste"], profile, now).sentences(profile)
        rows = [
            {
                "vote": v["vote"],
                "reason": v.get("reason", ""),
                "headline": v.get("headline", ""),
                **v["features"],
            }
            for v in recent[-80:]
        ]
        names = sorted({n for t in profile["topics"] for n in t.get("follow", [])})
        ai = Foundry(Usage(self.tables, profile, "suggestions"))
        try:
            topics = [t["name"] for t in profile["topics"]]
            answer = await ai.agent(
                "taste-analyst",
                f"Topics: {topics}\nFollowed: {names}\nLearned so far: {[s['text'] for s in learned[:20]]}\nVotes: {rows}",
            )
        except ModelFailed as problem:
            log.warning("SUGGESTIONS_FAILED %s", problem)
            return
        finally:
            await ai.close()
        found = [{**s, "id": short_id(s["words"]), "at": iso(now)} for s in answer["suggestions"][:3]]
        library.remember(self.blobs, suggestions=found)
