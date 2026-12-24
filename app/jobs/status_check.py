"""Watch the status pages, answer "Is anything down?", and send outage alerts.

An alert goes out when the provider calls an incident major or critical, or when a part the reader
chose is down. It's checked twice, a minute apart. One alert when it starts, one when it's fixed.
"""

from __future__ import annotations

import asyncio
import json
import re
from datetime import UTC, datetime, timedelta
from typing import Any

from ..news.dates import iso, parse_stamp
from ..news.sources.status import LEVELS, Reading, read_status
from ..profile import Profile, clock, zone
from ..security.fetch_guard import Blocked, Fetcher, FetchFailed, Page
from ..settings import config
from ..store.tables import Tables
from ..telemetry import log
from .alerts import send

OLD = timedelta(days=7)  # after this, an outage is a known situation and no longer news
REPORTS_URL = (
    "https://hn.algolia.com/api/v1/search_by_date?query=down&tags=story"
    "&numericFilters=created_at_i%3E{since}&hitsPerPage=50"
)


class StatusDesk:
    def __init__(self, fetcher: Fetcher, tables: Tables, profile: Profile) -> None:
        self.fetcher, self.tables, self.profile = fetcher, tables, profile
        self.pages = {s["name"]: s for s in config("sources")["status_pages"]}
        self.zone = zone(profile)

    async def check(self, only: set[str] | None = None) -> list[dict[str, Any]]:
        """Read every status page the reader follows, and save what it says."""
        wanted = [s["name"] for s in self.profile["services"] if not only or s["name"] in only]
        fetched: dict[str, asyncio.Task[Page]] = {}
        for name in wanted:
            for url in self.pages.get(name, {}).get("urls", []):
                if url not in fetched:
                    fetched[url] = asyncio.create_task(self.fetcher.get(url, max_bytes=12_000_000))
        rows = await asyncio.gather(*(self._one(name, fetched) for name in wanted))
        return sorted(rows, key=lambda r: (-LEVELS.get(r["level"], 0), not r["stale"], r["service"]))

    async def _one(self, name: str, fetched: dict[str, asyncio.Task[Page]]) -> dict[str, Any]:
        service = self.pages.get(name)
        last = await asyncio.to_thread(self.tables.get, "sources", "status", name) or {}
        base = {
            "service": name,
            "level": "none",
            "incidents": [],
            "parts_down": [],
            "checked": "",
            "stale": True,
        }
        if service is None:
            return {**base, "page": "", "note": "This service has no status page set up."}
        base |= {"page": service["page"], "note": service.get("note", "")}
        try:
            pages = [await fetched[url] for url in service["urls"]]
            reading: Reading = await asyncio.to_thread(read_status, service, pages, datetime.now(UTC))
            skip = service.get("skip_parts")
            if skip:
                reading.parts_down = [p for p in reading.parts_down if not re.search(skip, p)]
            row = {**base, **reading.as_dict(), "stale": False}
        except (Blocked, FetchFailed, ValueError, KeyError, TypeError) as problem:
            # Keep the last answer with its time. An honest gap, not a green tick.
            log.info("STATUS_NOT_CHECKED %s: %s", name, str(problem)[:120])
            row = {**base, **last, **{k: base[k] for k in ("page", "note")}, "stale": True}
        row["people_report"] = last.get("people_report", "")
        await asyncio.to_thread(self.tables.put, "sources", "status", name, row)
        return row

    async def people_reports(self) -> None:
        """When many people say something is down and its status page doesn't, say so. No alert."""
        since = datetime.now(UTC) - timedelta(hours=2)
        try:
            page = await self.fetcher.get(REPORTS_URL.replace("{since}", str(int(since.timestamp()))))
            hits = json.loads(page.body)["hits"]
        except (Blocked, FetchFailed, ValueError, KeyError):
            return
        for name, service in self.pages.items():
            row = await asyncio.to_thread(self.tables.get, "sources", "status", name)
            if row is None:
                continue
            pattern = re.compile(
                rf"\b(?:{'|'.join(map(re.escape, service['words']))})\b.*\b(?:down|outage|offline)\b", re.I
            )
            found = [h for h in hits if pattern.search(h.get("title") or "")]
            many = len(found) >= 2 or any((h.get("points") or 0) >= 20 for h in found)
            row["people_report"] = iso(datetime.now(UTC)) if many else ""
            await asyncio.to_thread(self.tables.put, "sources", "status", name, row)

    def rows(self) -> list[dict[str, Any]]:
        saved = {r["service"]: r for r in self.tables.rows("sources", "status")}
        found = [saved[s["name"]] for s in self.profile["services"] if s["name"] in saved]
        return sorted(found, key=lambda r: (-LEVELS.get(r["level"], 0), not r["stale"], r["service"]))

    # --- One sentence ------------------------------------------------------------------------

    def sentence(self, rows: list[dict[str, Any]], now: datetime) -> str:
        """Answer "Is anything down?" for the reader's services."""
        fresh, old, small = [], [], []
        for row in rows:
            if row["stale"]:
                continue
            for incident in row["incidents"]:
                started = parse_stamp(incident["started"])
                serious = LEVELS[incident["level"]] >= 2
                if started and now - started > OLD:
                    if serious:
                        old.append((row["service"], incident, started))
                elif serious:
                    fresh.append((row["service"], incident, started))
                else:
                    small.append((row["service"], incident))
        parts = []
        if fresh:
            service, incident, started = fresh[0]
            parts.append(f"Yes. {service}: {incident['title'].rstrip('.')}{self._since(started, now)}.")
            others = sorted({s for s, _, _ in fresh[1:]} - {service})
            if others:
                parts.append(f"Also {_list(others)}.")
        elif small:
            names = sorted({s for s, _ in small})
            parts.append(
                f"Nothing major is down. {_list(names)} {'has' if len(names) == 1 else 'have'} a smaller problem."
            )
        else:
            working = sum(not r["stale"] for r in rows)
            parts.append(
                f"Nothing is down. All {working} services we checked are working."
                if working > 1
                else "Nothing is down."
            )
        if old:
            by_service: dict[str, list[tuple[str, datetime]]] = {}
            for service, incident, started in old:
                by_service.setdefault(service, []).append((incident["where"], started))
            for service, places in by_service.items():
                where = _list([p for p, _ in places if p][:3])
                first = min(s for _, s in places).astimezone(self.zone)
                parts.append(
                    f"{service} still has trouble{' in ' + where if where else ''}, since {first.day} {first:%B}."
                )
        missed = [r["service"] for r in rows if r["stale"]]
        if missed:
            parts.append(f"We couldn't check {_list(missed)}.")
        return " ".join(parts)

    def _since(self, started: datetime | None, now: datetime) -> str:
        if not started:
            return ""
        local, today = started.astimezone(self.zone), now.astimezone(self.zone).date()
        clock_text = f"{local.hour % 12 or 12}:{local:%M} {local:%p}"
        return (
            f" since {clock_text}"
            if local.date() == today
            else f" since {clock_text} on {local.day} {local:%B}"
        )

    # --- Alerts ------------------------------------------------------------------------------

    async def alerts(self, rows: list[dict[str, Any]], now: datetime, again: bool = True) -> int:
        """Send what's due. Returns how many alerts went out."""
        chosen = {s["name"]: s for s in self.profile["services"] if s["alert"]}
        new: list[tuple[dict[str, Any], dict[str, Any]]] = []
        for row in rows:
            service = chosen.get(row["service"])
            if service is None or row["stale"]:
                continue
            known = {r["id"]: r for r in self.tables.rows("incidents", row["service"])}
            first_look = not known and self.tables.get("incidents", row["service"], "_first") is None
            if first_look:
                self.tables.put("incidents", row["service"], "_first", {"id": "_first", "ended": iso(now)})
            live = set()
            for incident in self._serious(row, service):
                live.add(incident["id"])
                record = known.get(incident["id"])
                if record and not record.get("ended"):
                    if record.get("held") and not self.quiet(now):
                        new.append((row, incident))
                    continue
                started = parse_stamp(incident["started"])
                if first_look or (started and now - started > timedelta(hours=12)):
                    # Already going when we first looked. It's on the Status screen, not an alert.
                    self._save(row["service"], incident, now, alerted=False)
                    continue
                new.append((row, incident))
            for record in known.values():
                if record["id"] not in live and not record.get("ended") and record["id"] != "_first":
                    self.tables.put(
                        "incidents",
                        row["service"],
                        record["id"],
                        {**record, "ended": iso(now), "held": False},
                    )
                    if record.get("alerted"):
                        await self._notify(
                            f"{row['service']}: fixed",
                            f"{record['title']} is over.",
                            row["page"],
                            record["id"],
                            now,
                        )
        if new and again:
            await asyncio.sleep(60)
            fresh = {r["service"]: r for r in await self.check({row["service"] for row, _ in new})}
            still = []
            for row, incident in new:
                now_row = fresh.get(row["service"], {})
                if incident["id"] in {i["id"] for i in self._serious(now_row, chosen[row["service"]])}:
                    still.append((now_row, incident))
            new = still
        sent = 0
        for row, incident in new:
            quiet = self.quiet(now)
            self._save(row["service"], incident, now, alerted=not quiet, held=quiet)
            if not quiet:
                title = f"{row['service']}: {incident['title']}"
                sent += await self._notify(
                    title,
                    self._body(row["service"], incident, now),
                    incident["url"] or row["page"],
                    incident["id"],
                    now,
                )
        return sent

    @staticmethod
    def _serious(row: dict[str, Any], service: dict[str, Any]) -> list[dict[str, Any]]:
        found = [i for i in row.get("incidents", []) if LEVELS[i["level"]] >= 2]
        for part in service.get("parts", []):
            if part in row.get("parts_down", []):
                found.append(
                    {
                        "id": f"part {part}",
                        "title": f"{part} is down",
                        "level": "major",
                        "started": "",
                        "words": "",
                        "where": "",
                        "url": row["page"],
                    }
                )
        return found

    def _body(self, service: str, incident: dict[str, Any], now: datetime) -> str:
        words = incident["words"].split(". ")[0][:140] if incident["words"] else f"{service} is investigating"
        since = self._since(parse_stamp(incident["started"]), now).strip()
        return (
            f"{since[:1].upper()}{since[1:]}. {words}.".lstrip(". ").replace("..", ".")
            if since
            else f"{words}."
        )

    def _save(
        self, service: str, incident: dict[str, Any], now: datetime, alerted: bool, held: bool = False
    ) -> None:
        row = {
            **incident,
            "service": service,
            "first_seen": iso(now),
            "alerted": alerted,
            "held": held,
            "ended": "",
        }
        self.tables.put("incidents", service, incident["id"], row)

    def quiet(self, now: datetime) -> bool:
        start, end = (clock(t) for t in self.profile["alerts"]["quiet_hours"])
        local = now.astimezone(self.zone).time()
        return start <= local or local < end if start > end else start <= local < end

    async def _notify(self, title: str, body: str, url: str, tag: str, now: datetime) -> int:
        """After the day's limit, everything else shares one notification."""
        if self.quiet(now):
            return 0
        day = now.astimezone(self.zone).strftime("%Y-%m-%d")
        sent = self.tables.get("incidents", "_sent", day) or {"count": 0, "more": []}
        sent["count"] += 1
        if sent["count"] > self.profile["alerts"]["most_per_day"]:
            sent["more"].append(title)
            title, body, tag = (
                f"{len(sent['more'])} more status changes today",
                ". ".join(sent["more"][-4:]),
                "more",
            )
            url = "/status"
        self.tables.put("incidents", "_sent", day, sent)
        return await asyncio.to_thread(
            send, self.tables, {"title": title, "body": body, "url": url, "tag": tag}
        )


def _list(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}" if names else ""
