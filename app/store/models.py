"""The small records passed between steps."""

from __future__ import annotations

import hashlib
import re
from dataclasses import asdict, dataclass, field
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

_TRACKING = re.compile(r"^(utm_|fbclid|gclid|mc_|ref$|ref_|source$|cmp$|cmpid|smid|ncid|guce|rss)", re.I)


def without_tracking(url: str) -> str:
    """The same address without the marks that tell a site where a click came from."""
    parts = urlsplit(url.strip())
    marks = parse_qsl(parts.query, keep_blank_values=True)
    kept = [(k, v) for k, v in marks if not _TRACKING.match(k)]
    return urlunsplit(parts._replace(query=urlencode(kept))) if len(kept) < len(marks) else url.strip()


def clean_url(url: str) -> str:
    """The same page should always have the same address, whoever linked to it."""
    parts = urlsplit(url.strip())
    query = urlencode([(k, v) for k, v in parse_qsl(parts.query) if not _TRACKING.match(k)])
    path = parts.path if parts.path == "/" else parts.path.rstrip("/")
    host = parts.netloc.lower().removeprefix("www.")
    # A changelog keeps many entries on one page, and the part after # tells them apart.
    return urlunsplit(("https", host, path, query, parts.fragment))


def short_id(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:12]


@dataclass
class Item:
    """One thing a source published."""

    source: str
    publisher: str
    layer: str  # official, reporting, discussion, search or check
    url: str
    title: str
    text: str = ""
    published: str = ""  # ISO 8601 in UTC. Empty until someone works it out
    day_only: bool = False  # the source gave a day but no time
    topic: str = ""
    owner: str = ""  # who owns the publisher, so two brands of one company count once
    id: str = ""

    def __post_init__(self) -> None:
        self.id = self.id or short_id(clean_url(self.url))

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Event:
    """Something that happened, with every item that reports it."""

    id: str
    title: str
    items: list[Item]
    topic: str = ""
    kind: str = ""
    companies: list[str] = field(default_factory=list)
    relevance: float = 0.0
    importance: float = 0.0
    always: str = ""  # why it must get in, or empty
    score: dict[str, float] = field(default_factory=dict)
    vector: list[float] = field(default_factory=list)
    follows: str = ""  # the earlier story this one updates

    @property
    def latest(self) -> str:
        return max((i.published for i in self.items), default="")

    @property
    def owners(self) -> set[str]:
        """Independent outlets. A company writing about itself doesn't count as one."""
        return {i.owner or i.publisher for i in self.items if i.layer in ("reporting", "search")}

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Event:
        return cls(**{**data, "items": [Item(**i) for i in data["items"]]})
