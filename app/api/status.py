"""Status of the services the reader follows, the health check, and About this app."""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request

from ..agents.client import Foundry, ModelFailed
from ..jobs.retirements import retiring
from ..jobs.status_check import StatusDesk
from ..news.dates import iso
from ..profile import sources as active_sources
from ..security.signin import Person, reader
from ..settings import ROOT, build_info, config
from ..store import blobs, library, tables
from ..store.blobs import read_json
from ..telemetry import log
from ..usage import Usage, defender_cost, fixed_costs
from .votes import needs_profile

router = APIRouter()
Reader = Annotated[Person, Depends(reader)]
HEALTH: dict[str, str] = {"files": "checking", "storage": "checking", "model": "checking", "checked": ""}


def files_here() -> str:
    """Did every file in the package arrive?"""
    gone = [name for name in build_info().get("files", []) if not (ROOT / name).is_file()]
    if gone:
        log.error("FILES_MISSING %s", ", ".join(gone[:20]))
    return f"{len(gone)} missing" if gone else "ok"


async def self_test() -> None:
    """When the app starts: are its files, storage and models all there? /healthz reports the answers."""
    HEALTH["files"] = files_here()
    try:
        stamp = iso(datetime.now(UTC)).encode()
        await asyncio.to_thread(blobs().write, "runs/health/check.txt", stamp)
        same = await asyncio.to_thread(blobs().read, "runs/health/check.txt") == stamp
        await asyncio.to_thread(tables().rows, "sources", "status")
        HEALTH["storage"] = "ok" if same else "failed"
    except Exception as problem:  # the health page reports any failure
        HEALTH["storage"] = "failed"
        log.warning("SELF_TEST storage: %s", type(problem).__name__)
    from ..profile import example

    ai = Foundry(Usage(tables(), example(), "self-test"), waits=(2, 5))
    try:
        answer = await ai.yes_or_no("The sky is blue.", {"q": "Is the sky blue?"}, "Yes.", "No.")
        HEALTH["model"] = "ok" if answer["q"] > 0.5 else "failed"
    except (ModelFailed, OSError) as problem:
        HEALTH["model"] = "failed"
        log.warning("SELF_TEST model: %s", type(problem).__name__)
    finally:
        await ai.close()
    HEALTH["checked"] = iso(datetime.now(UTC))


@router.get("/healthz")
def health() -> dict[str, str]:
    """Open to anyone, so it says nothing private."""
    return {"status": "ok", "commit": build_info()["commit"], **HEALTH}


@router.get("/api/status")
def status(request: Request, who: Reader) -> dict[str, Any]:
    profile = needs_profile()
    desk = StatusDesk(request.app.state.clock.fetcher, tables(), profile)
    rows = desk.rows()
    now = datetime.now(UTC)
    since = iso(now - timedelta(days=14))
    past = [
        r for r in tables().rows("incidents")
        if r.get("service") and r["id"] != "_first" and r.get("ended") and r["ended"] >= since
    ]  # fmt: skip
    past.sort(key=lambda r: r["ended"], reverse=True)
    return {
        "text": desk.sentence(rows, now) if rows else "The first check hasn't finished yet.",
        "services": rows,
        "past": [
            {k: r.get(k, "") for k in ("service", "title", "level", "started", "ended", "url")}
            for r in past[:10]
        ],
    }


@router.get("/api/about")
def about(who: Reader) -> dict[str, Any]:
    profile = needs_profile()
    usage = Usage(tables(), profile)
    built = build_info()
    entries = library.index(blobs())
    latest = library.newest(entries)
    last = read_json(blobs(), f"runs/{latest['id']}/state.json") if latest else None
    health = {r["id"]: r for r in tables().rows("sources", "source")}
    active = active_sources(profile)
    failing = []
    for source in active:
        seen = health.get(source["id"], {})
        if seen and not seen.get("ok", True):
            failing.append(
                {
                    "name": source["name"], "id": source["id"], "problem": seen.get("problem", ""),
                    "days": seen.get("failed_days", 1), "last_ok": seen.get("last_ok", ""),
                    "instead": _instead(source, active, health) if seen.get("failed_days", 0) >= 3 else "",
                }
            )  # fmt: skip
    prices = config("prices")
    fixed = fixed_costs()
    today = datetime.now(UTC).date()
    first_day = date.fromisoformat(entries[-1]["date"]) if entries else today
    days = (today - max(first_day, today.replace(day=1))).days + 1
    share = max(1, days) / 30
    return {
        "commit": built["commit"][:7],
        "built_at": built["built_at"],
        "last_run": last
        and {
            k: last.get(k, "") for k in ("id", "status", "started", "finished", "problem", "steps", "dropped")
        },
        "sources": len(active),
        "failing": sorted(failing, key=lambda f: -f["days"]),
        "cost": {
            "ai_month": round(usage.spent_this_month(), 2),
            "fixed_so_far": round(fixed * share, 2),
            "fixed_month": round(fixed, 2),
            "defender_so_far": round(defender_cost() * share, 2),
            "defender_month": defender_cost(),
            "today": round(usage.spent_today(), 2),
            "day_limit": profile["limits"]["usd_per_day"],
            "month_limit": profile["limits"]["usd_per_month"],
            "left_to_talk": round(max(0.0, usage.left_this_month()), 2),
            "prices_checked": prices["checked"],
        },
        "check": read_json(blobs(), library.WEEKLY_CHECK),
        "retiring": retiring(blobs(), today),
    }


def _instead(source: dict[str, Any], active: list[dict[str, Any]], health: dict[str, dict[str, Any]]) -> str:
    """A working source on the same topic, to lean on while this one is failing."""
    for other in active:
        good = health.get(other["id"], {}).get("ok")
        if (
            good
            and other["topic"] == source["topic"]
            and other["layer"] == source["layer"]
            and other["id"] != source["id"]
        ):
            return other["name"]
    return ""
