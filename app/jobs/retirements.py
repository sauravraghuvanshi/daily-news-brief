"""Once a month, compare the models in config/models.yaml with Microsoft's retirement schedule.

About this brief shows a notice 60 days before a model stops.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta

from ..news.dates import iso
from ..security.fetch_guard import Blocked, Fetcher, FetchFailed
from ..settings import config
from ..store.blobs import Blobs, read_json, write_json
from ..telemetry import log

PAGE = "https://learn.microsoft.com/en-us/azure/foundry/openai/concepts/model-retirement-schedule?accept=text/markdown"
SAVED = "profile/models.json"
EVERY = timedelta(days=28)
WARN = timedelta(days=60)
# | gpt-6.1-sol | 2026-09-29 | GA | 2028-03-11 | - |
ROW = re.compile(r"^\|\s*([\w.-]+)\s*\|\s*([\w.-]+)\s*\|[^|\n]*\|\s*(\d{4}-\d{2}-\d{2})", re.M)


def read_schedule(text: str) -> dict[tuple[str, str], str]:
    return {(model.lower(), version): when for model, version, when in ROW.findall(text)}


async def check(fetcher: Fetcher, blobs: Blobs, now: datetime) -> bool:
    """Save each model's date. A model the page doesn't list keeps the date in the config file."""
    saved = read_json(blobs, SAVED) or {}
    if saved.get("checked", "") > iso(now - EVERY):
        return False
    try:
        listed = read_schedule((await fetcher.get(PAGE)).text)
    except (Blocked, FetchFailed) as problem:
        log.warning("MODELS_NOT_CHECKED %s", problem)
        return False
    if not listed:
        log.warning("MODELS_NOT_CHECKED the schedule page has a new layout")
        return False
    found = {}
    for model in config("models")["deployments"]:
        when = listed.get((model["model"].lower(), str(model["version"])))
        if when:
            found[model["name"]] = when
    write_json(blobs, SAVED, {"checked": iso(now), "dates": found})
    log.info("MODELS_CHECKED listed=%d", len(found))
    return True


def retiring(blobs: Blobs, today: date) -> list[dict[str, str]]:
    """Models that stop within 60 days."""
    dates = (read_json(blobs, SAVED) or {}).get("dates", {})
    found = []
    for model in config("models")["deployments"]:
        when = dates.get(model["name"]) or model["retires"]
        if when and date.fromisoformat(when) - today <= WARN:
            found.append({"model": model["model"], "on": when})
    return found
