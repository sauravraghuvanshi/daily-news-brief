"""Read status pages. Each reader turns one provider's format into the same small record.

    statuspage       Atlassian-style data: components and incidents
    statuspage-html  the same service, read from its public page because robots.txt closes /api/
    azure, m365, aws, gcp, betterstack, flashduty    each provider's own format

`level` is the provider's own word for how bad it is, mapped to: minor, major or critical.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any

import feedparser
from lxml import html as lxml_html

from ...security.fetch_guard import Page
from ..dates import find_date, iso, parse_stamp
from . import tidy

LEVELS = {"none": 0, "minor": 1, "major": 2, "critical": 3}


@dataclass
class Incident:
    id: str
    title: str
    level: str
    started: str = ""
    words: str = ""  # the provider's latest words
    where: str = ""
    url: str = ""


@dataclass
class Reading:
    service: str
    page: str  # the page to show a person
    incidents: list[Incident] = field(default_factory=list)
    parts_down: list[str] = field(default_factory=list)
    checked: str = ""

    @property
    def level(self) -> str:
        worst = max((LEVELS[i.level] for i in self.incidents), default=0)
        worst = max(worst, 1 if self.parts_down else 0)
        return next(name for name, rank in LEVELS.items() if rank == worst)

    def as_dict(self) -> dict[str, Any]:
        return {**asdict(self), "level": self.level}


def _level(word: str) -> str:
    word = (word or "").lower()
    return word if word in ("minor", "major", "critical") else "minor"


def _data(page: Page) -> Any:
    # AWS answers in UTF-16.
    wide = page.body[:2] in (b"\xff\xfe", b"\xfe\xff")
    return json.loads(page.body.decode("utf-16" if wide else "utf-8-sig"))


def statuspage(service: dict, pages: list[Page]) -> Reading:
    reading = Reading(service["name"], service["page"])
    for page in pages:
        data = _data(page)
        for part in data.get("components", []):
            if part["status"] in ("major_outage", "partial_outage") and not part.get("group"):
                reading.parts_down.append(part["name"])
        for incident in data.get("incidents", []):
            if incident["status"] in ("resolved", "postmortem"):
                continue
            updates = incident.get("incident_updates") or [{}]
            reading.incidents.append(
                Incident(
                    id=incident["id"],
                    title=tidy(incident["name"]),
                    level=_level(incident.get("impact", "")),
                    started=incident.get("started_at") or incident.get("created_at") or "",
                    words=tidy(updates[0].get("body"))[:300],
                    url=incident.get("shortlink") or service["page"],
                )
            )
    return reading


def statuspage_html(service: dict, pages: list[Page]) -> Reading:
    reading = Reading(service["name"], service["page"])
    tree = lxml_html.fromstring(pages[0].body)
    parts = tree.xpath("//*[@data-component-status]")
    if not parts:
        raise ValueError("the status page has changed")
    for part in parts:
        if part.get("data-component-status") in ("major_outage", "partial_outage"):
            name = tidy(part.xpath("string(.//*[contains(@class,'name')])"))
            if name and name not in reading.parts_down:
                reading.parts_down.append(name)
    for box in tree.xpath("//*[contains(concat(' ',@class,' '),' unresolved-incident ')]"):
        level = re.search(r"impact-(\w+)", box.get("class") or "")
        link = box.xpath(".//a[contains(@class,'actual-title')]") or box.xpath(".//a")
        first = box.xpath(".//*[contains(@class,'update')]")
        times = box.xpath(".//*[@data-datetime-unix]/@data-datetime-unix")
        started = min((int(t) for t in times), default=0) / 1000
        url = lxml_html.urljoin(service["page"], link[0].get("href")) if link else service["page"]
        title = tidy(link[0].text_content()) if link else tidy(box.text_content())[:100]
        reading.incidents.append(
            Incident(
                id=url.rsplit("/", 1)[-1] if link else title,
                title=title,
                level=_level(level[1] if level else ""),
                started=iso(datetime.fromtimestamp(started, UTC)) if started else "",
                words=tidy(first[0].text_content())[:300] if first else "",
                url=url,
            )
        )
    return reading


def azure(service: dict, pages: list[Page]) -> Reading:
    """Azure's public page only carries widespread incidents, so anything on it is major."""
    reading = Reading(service["name"], service["page"])
    feed = feedparser.parse(pages[0].body)
    if not feed.feed:
        raise ValueError("the status feed was empty")
    for entry in feed.entries:
        text = tidy(entry.get("summary"))
        if re.search(r"\b(mitigated|resolved)\b", f"{entry.title} {text[:80]}", re.I):
            continue
        when = parse_stamp(entry.get("published"))
        reading.incidents.append(
            Incident(
                id=entry.get("id") or entry.title,
                title=tidy(entry.title),
                level="major",
                started=iso(when) if when else "",
                words=text[:300],
                url=service["page"],
            )
        )
    return reading


def m365(service: dict, pages: list[Page]) -> Reading:
    reading = Reading(service["name"], service["page"])
    for page in pages:
        data = _data(page)
        for post in data if isinstance(data, list) else [data]:
            title, state = tidy(post.get("Title")), post.get("Status") or ""
            if not title and state.lower() in ("", "operational", "available"):
                continue
            name = post.get("ServiceDisplayName") or "Microsoft 365"
            reading.incidents.append(
                Incident(
                    id=post.get("Id") or f"{name} {title}",
                    title=title or f"{name}: {state}",
                    level="minor" if "degrad" in state.lower() or "advisory" in state.lower() else "major",
                    started=post.get("AuthoredDateTime") or "",
                    words=tidy(post.get("Message"))[:300],
                    where=name,
                    url=service["page"],
                )
            )
    return reading


def aws(service: dict, pages: list[Page]) -> Reading:
    """AWS lists every open event, some of them open for months in one region."""
    reading = Reading(service["name"], service["page"])
    for event in _data(pages[0]):
        log = event.get("event_log") or [{}]
        level = {"3": "critical", "2": "major"}.get(str(event.get("status")), "minor")
        started = datetime.fromtimestamp(int(event["date"]), UTC)
        reading.incidents.append(
            Incident(
                id=event["arn"],
                title=f"{event['service_name']}: {event['summary']}",
                level=level,
                started=iso(started),
                words=tidy(log[-1].get("message"))[:300],
                where=event.get("region_name", ""),
                url=service["page"],
            )
        )
    return reading


def gcp(service: dict, pages: list[Page]) -> Reading:
    reading = Reading(service["name"], service["page"])
    for incident in _data(pages[0]):
        if incident.get("end"):
            continue
        products = [p["title"] for p in incident.get("affected_products", [])]
        only = service.get("only")
        if only and not any(only.lower() in p.lower() for p in products):
            continue
        outage = incident.get("status_impact") == "SERVICE_OUTAGE" or incident.get("severity") == "high"
        places = [p["title"] for p in incident.get("currently_affected_locations", [])]
        latest = incident.get("most_recent_update") or {}
        reading.incidents.append(
            Incident(
                id=incident["id"],
                title=tidy(incident["external_desc"])[:160],
                level="major" if outage else "minor",
                started=incident.get("begin", ""),
                words=tidy(re.sub(r"[#*]+", " ", latest.get("text", "")))[:300],
                where=", ".join(places[:4]),
                url=f"https://status.cloud.google.com/{incident.get('uri', '')}",
            )
        )
    return reading


def betterstack(service: dict, pages: list[Page]) -> Reading:
    reading = Reading(service["name"], service["page"])
    included = _data(pages[0]).get("included", [])
    for part in included:
        facts = part["attributes"]
        if part["type"] == "status_page_resource" and facts.get("status") == "downtime":
            reading.parts_down.append(facts["public_name"])
        if part["type"] != "status_report" or facts.get("report_type") == "maintenance":
            continue
        if facts.get("ends_at") or facts.get("aggregate_state") == "resolved":
            continue
        down = facts.get("aggregate_state") == "downtime"
        reading.incidents.append(
            Incident(
                id=str(part["id"]),
                title=tidy(facts.get("title")),
                level="major" if down else "minor",
                started=facts.get("starts_at") or "",
                url=service["page"],
            )
        )
    return reading


def _english(text: str) -> str:
    """DeepSeek writes everything twice: first in Chinese, then in English."""
    inside = re.findall(r"（([^（）]*[A-Za-z][^（）]*)）", text)
    if inside:
        return inside[-1].strip()
    parts = [p for p in re.split(r"\n+", text) if p.strip() and p.isascii()]
    return " ".join(parts) or text


def flashduty(service: dict, pages: list[Page]) -> Reading:
    """A feed of incidents, newest first. Each one starts with its status."""
    reading = Reading(service["name"], service["page"])
    feed = feedparser.parse(pages[0].body)
    if not feed.feed.get("title"):
        raise ValueError("the status feed has changed")
    for entry in feed.entries:
        text = re.sub(r"<[^>]+>", "\n", entry.get("summary") or "")
        state = re.search(r"Status:\s*([A-Za-z ]+)", text)
        if state is None or re.match(r"resolved|completed|cancell?ed|scheduled", state[1].strip(), re.I):
            continue
        title = _english(entry.title)
        down = re.search(r"unavailable|not available|outage", title, re.I)
        when = parse_stamp(entry.get("published"))
        said = text[state.end() :].split("Affected components")[0]
        reading.incidents.append(
            Incident(
                id=entry.get("id") or entry.link,
                title=tidy(title),
                level="major" if down else "minor",
                started=iso(when) if when else "",
                words=tidy(_english(said))[:300],
                url=entry.get("link") or service["page"],
            )
        )
    return reading


STATUS_READERS: dict[str, Callable[[dict, list[Page]], Reading]] = {
    "statuspage": statuspage,
    "statuspage-html": statuspage_html,
    "azure": azure,
    "m365": m365,
    "aws": aws,
    "gcp": gcp,
    "betterstack": betterstack,
    "flashduty": flashduty,
}


def read_status(service: dict, pages: list[Page], now: datetime) -> Reading:
    for page in pages:
        if page.status != 200:
            raise ValueError(f"the status page answered {page.status}")
    reading = STATUS_READERS[service["kind"]](service, pages)
    reading.checked = iso(now)
    # Some services list an open incident on two pages.
    reading.incidents = list({i.id: i for i in reading.incidents}.values())
    for incident in reading.incidents:
        when = parse_stamp(incident.started) or find_date(incident.started, now)
        incident.started = iso(when) if when and when.year > 2000 else ""
    return reading
