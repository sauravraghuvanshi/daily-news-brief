"""Find dates in the many ways websites write them."""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime

MONTHS = {
    name: number
    for number, name in enumerate(
        ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1
    )
}
_MONTH = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"

_PATTERNS = [
    (re.compile(r"\b(20\d\d)-(\d{1,2})-(\d{1,2})\b"), ("y", "m", "d")),
    (re.compile(r"\b(20\d\d)[/.](\d{1,2})[/.](\d{1,2})\b"), ("y", "m", "d")),
    (re.compile(r"(20\d\d)\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日"), ("y", "m", "d")),
    (re.compile(rf"\b{_MONTH}\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(20\d\d)\b", re.I), ("b", "d", "y")),
    (re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+{_MONTH},?\s+(20\d\d)\b", re.I), ("d", "b", "y")),
    (re.compile(rf"\b{_MONTH}\s+(\d{{1,2}})(?:st|nd|rd|th)?\b(?!\s*,?\s*20\d\d)", re.I), ("b", "d")),
    (re.compile(rf"\b(\d{{1,2}})\s+{_MONTH}(?!\s*,?\s*20\d\d)\b", re.I), ("d", "b")),
]
_AGO = re.compile(r"\b(\d{1,2}|an?|one)\s*(minute|min|m|hour|hr|h|day|d)s?\s+ago\b", re.I)


def find_date(text: str, now: datetime) -> datetime | None:
    """The first date in some text, or None. A date without a year is taken as the latest one."""
    ago = _AGO.search(text)
    if ago:
        count = int(ago[1]) if ago[1].isdigit() else 1
        unit = {"m": "minutes", "h": "hours", "d": "days"}[ago[2][0].lower()]
        return now - timedelta(**{unit: count})
    for pattern, order in _PATTERNS:
        match = pattern.search(text)
        if not match:
            continue
        parts = dict(zip(order, match.groups(), strict=True))
        month = MONTHS[parts["b"][:3].lower()] if "b" in parts else int(parts["m"])
        try:
            if "y" in parts:
                return datetime(int(parts["y"]), month, int(parts["d"]), tzinfo=UTC)
            found = datetime(now.year, month, int(parts["d"]), tzinfo=UTC)
            return found.replace(year=now.year - 1) if found > now + timedelta(days=2) else found
        except ValueError:
            continue
    return None


def parse_stamp(value: str | None) -> datetime | None:
    """Read a machine-written timestamp: ISO 8601 or the older email style."""
    if not value:
        return None
    value = value.strip()
    try:
        found = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        try:
            found = parsedate_to_datetime(value)
        except (TypeError, ValueError):
            return None
    return found if found.tzinfo else found.replace(tzinfo=UTC)


def only_a_day(when: datetime) -> bool:
    """True when a source gave a day but no time."""
    return (when.hour, when.minute, when.second) == (0, 0, 0)


def iso(when: datetime) -> str:
    return when.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
