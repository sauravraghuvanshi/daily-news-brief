"""Who is asking, and may they?

App Service signs people in and passes on who they are. Being signed in isn't enough: the person
must also be the owner, or someone the owner added. Only the owner can vote or change anything.
"""

from __future__ import annotations

import base64
import json
import time
from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Any

from fastapi import HTTPException, Request

from ..settings import settings
from ..store import blobs
from ..store.library import state

OID = "http://schemas.microsoft.com/identity/claims/objectidentifier"
# A browser won't let another site add this header, so a forged request can't have it.
WRITE_HEADER, WRITE_VALUE = "x-requested-with", "daily-news-brief"


@dataclass(frozen=True)
class Person:
    id: str
    name: str
    email: str
    owner: bool


def _claims(request: Request) -> dict[str, str]:
    raw = request.headers.get("x-ms-client-principal", "")
    if not raw:
        return {}
    try:
        data: dict[str, Any] = json.loads(base64.b64decode(raw))
    except ValueError:
        return {}
    return {c["typ"]: c["val"] for c in data.get("claims", [])}


def person(request: Request) -> Person:
    here = settings()
    if not here.in_azure:
        # On a laptop there's no sign-in. Whoever runs the app is its owner.
        return Person("local", "You", "", True)
    claims = _claims(request)
    who = claims.get(OID) or claims.get("oid") or ""
    if not who:
        raise HTTPException(401, "Sign in to open your brief.")
    email = (claims.get("preferred_username") or claims.get("email") or "").lower()
    return Person(who, claims.get("name", ""), email, bool(here.owner_id) and who == here.owner_id)


def reader(request: Request) -> Person:
    """The owner, or someone on the owner's list."""
    who = person(request)
    if who.owner or (who.email and who.email in {r.lower() for r in state(blobs())["readers"]}):
        return who
    raise HTTPException(403, "This brief belongs to someone else. Ask its owner to add you.")


def owner(request: Request) -> Person:
    who = reader(request)
    if not who.owner:
        raise HTTPException(403, "Only the owner can change this brief.")
    if request.method not in ("GET", "HEAD") and request.headers.get(WRITE_HEADER) != WRITE_VALUE:
        raise HTTPException(403, "This request didn't come from the app.")
    return who


class Pace:
    """A simple limit on how often something can be asked for."""

    def __init__(self, most: int, seconds: float) -> None:
        self.most, self.seconds = most, seconds
        self._times: dict[str, deque[float]] = defaultdict(deque)

    def check(self, who: str) -> None:
        now, times = time.monotonic(), self._times[who]
        while times and now - times[0] > self.seconds:
            times.popleft()
        if len(times) >= self.most:
            raise HTTPException(429, "That's a lot at once. Try again in a minute.")
        times.append(now)
