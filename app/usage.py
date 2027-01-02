"""What each step used and cost, and what to give up when the day's limit is close."""

from __future__ import annotations

import calendar
import time
import uuid
from datetime import UTC, date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from .settings import config, settings
from .store.tables import Tables
from .telemetry import log


def price_of(model: str, tokens_in: int, cached: int, tokens_out: int, written: int = 0) -> float:
    price = config("prices")["models"].get(model)
    if not price:
        return 0.0
    # Tokens the model keeps for next time cost a little more than plain input.
    fresh = max(0, tokens_in - cached - written) + written * config("prices")["cache_write"]
    return (fresh * price["in"] + cached * price["cached"] + tokens_out * price["out"]) / 1_000_000


def fixed_costs() -> float:
    """What the app costs a month before it does anything."""
    fixed = config("prices")["fixed"]
    return sum(usd for name, usd in fixed.items() if name != "private_network" or settings().private_network)


def defender_cost() -> float:
    """What Microsoft Defender for Cloud adds a month. The app can't control it, so no limit counts it."""
    return float(config("prices")["defender"]) if settings().defender else 0.0


def filed_under(row: dict[str, Any], profile: dict[str, Any]) -> str:
    """The day a cost is filed under. It's the reader's own day, and "at" is in UTC."""
    return (
        datetime.fromisoformat(row["at"])
        .astimezone(ZoneInfo(profile["reader"]["timezone"]))
        .date()
        .isoformat()
    )


class Usage:
    """Costs are kept per day in the reader's time zone, because the limit is per day."""

    def __init__(self, tables: Tables, profile: dict[str, Any], run: str = "") -> None:
        self._tables = tables
        self._zone = ZoneInfo(profile["reader"]["timezone"])
        self._limits = profile["limits"]
        self._schedule = profile["schedule"]
        self._run = run
        self._cache: tuple[float, str, float] = (0.0, "", 0.0)
        self._warned = ""

    def today(self) -> str:
        return datetime.now(self._zone).strftime("%Y-%m-%d")

    def add(self, step: str, usd: float, **facts: Any) -> None:
        row: dict[str, Any] = {
            "at": datetime.now(UTC).isoformat(timespec="seconds"),
            "step": step,
            "run": self._run,
        }
        row |= {"usd": round(usd, 6), **facts}
        row["key"] = f"{int(time.time() * 1000)}-{uuid.uuid4().hex[:6]}"
        self._tables.put("usage", self.today(), row["key"], row)
        read_at, day, total = self._cache
        self._cache = (read_at, day, total + usd)

    def spent_today(self) -> float:
        read_at, day, total = self._cache
        today = self.today()
        if day != today or time.monotonic() - read_at > 60:
            total = sum(row["usd"] for row in self._tables.rows("usage", today))
            self._cache = (time.monotonic(), today, total)
        return total

    def spent_this_month(self) -> float:
        month = self.today()[:7]
        return sum(r["usd"] for r in self._tables.rows("usage", since=f"{month}-01", until=f"{month}-31"))

    def allows(self, what: str) -> bool:
        """May this still run today? Talk mode goes first, and the text edition goes last."""
        spent, limit = self.spent_today(), float(self._limits["usd_per_day"])
        if spent >= limit and self._warned != self.today():
            self._warned = self.today()
            log.warning("SPENDING_LIMIT spent=%.2f limit=%.2f", spent, limit)
        return spent < limit * config("scoring")["give_up_at"][what]

    def left_this_month(self) -> float:
        """What the extras may still use, once the app and everything on the schedule are paid for."""
        today = date.fromisoformat(self.today())
        last = calendar.monthrange(today.year, today.month)[1]
        weekdays = [today.replace(day=n).strftime("%a").lower() for n in range(today.day + 1, last + 1)]
        to_come = sum(self._a_day(name) for name in weekdays)
        return float(self._limits["usd_per_month"]) - fixed_costs() - self.spent_this_month() - to_come

    def _a_day(self, name: str) -> float:
        """What the schedule makes on one day of the week, and what it costs. A paused brief makes nothing."""
        days, prices = self._schedule["edition_days"], config("prices")
        if not days:
            return 0.0
        cost = prices["an_edition"] * (name in days)
        cost += prices["a_weekly_review"] * (name == self._schedule["weekly_review"]["day"])
        return float(cost + prices["weekly_reads"] * (name == config("reads")["day"]))

    def refusal(self, what: str) -> str:
        """Why one of the extras is off right now, in words for the reader. Empty when it's on."""
        name = {"talk": "Talk is", "questions": "Questions are", "reads": "New podcasts of reads are"}[what]
        if not self.allows(what):
            return (
                f"{name} off until tomorrow, to keep within today's spending limit. You can raise it in "
                "Settings. The brief still works."
            )
        if self.left_this_month() <= 0:
            return (
                f"{name} off until next month, to keep within your monthly limit. You can raise it in "
                "Settings. The brief still works."
            )
        return ""
