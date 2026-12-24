"""Shared pieces for the tests: a clean data folder, a neutral profile and stand-ins for Azure."""

from __future__ import annotations

import json
import re
from typing import Any

import httpx
import numpy as np
import pytest

from app import settings as app_settings
from app import store
from app.agents.client import ModelFailed
from app.audio import mix
from app.profile import example, fill, save
from app.security import keys
from app.security.fetch_guard import Fetcher
from app.usage import Usage


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    """Every test gets its own data folder, and nothing can reach Azure by accident."""
    for name in (
        "STORAGE_ACCOUNT_NAME", "KEY_VAULT_NAME", "WEBSITE_INSTANCE_ID", "OWNER_OBJECT_ID",
        "APPLICATIONINSIGHTS_CONNECTION_STRING", "APP_BASE_URL",
    ):  # fmt: skip
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("FOUNDRY_ENDPOINT", "https://ai.cognitiveservices.invalid")
    monkeypatch.setenv("FOUNDRY_PROJECT_ENDPOINT", "https://ai.services.invalid/api/projects/p")
    monkeypatch.setenv("LOCAL_DATA", str(tmp_path))
    forget()
    yield tmp_path
    forget()


def forget() -> None:
    for cached in (
        app_settings.settings,
        store.blobs,
        store.tables,
        store.credential,
        keys.secret,
        keys.alert_public_key,
    ):
        cached.cache_clear()


@pytest.fixture
def profile():
    return save(store.blobs(), fill(example()))


async def public(host: str, port: int) -> list[str]:
    return ["93.184.216.34"]


def fetcher(pages: dict[str, Any], resolver=public) -> Fetcher:
    """A fetcher that serves saved pages. A value may be text, a (status, text) pair or an error."""

    def reply(request: httpx.Request) -> httpx.Response:
        url = f"{request.url.scheme}://{request.headers['host']}{request.url.raw_path.decode()}"
        page = pages.get(url, (404, ""))
        if isinstance(page, Exception):
            raise page
        if isinstance(page, httpx.Response):
            return page
        status, text = page if isinstance(page, tuple) else (200, page)
        kind = "application/json" if text[:1] in ("{", "[") else "text/html; charset=utf-8"
        return httpx.Response(status, text=text, headers={"content-type": kind})

    return Fetcher(resolver, httpx.MockTransport(reply), pause=0)


def tone(seconds: float, level: float = 0.2) -> bytes:
    """A WAV that sounds enough like speech to have a loudness: a wavering tone with pauses."""
    t = np.arange(round(seconds * mix.RATE)) / mix.RATE
    sound = level * np.sin(2 * np.pi * 220 * t) * (0.6 + 0.4 * np.sin(2 * np.pi * 3 * t))
    sound[(t % 2) > 1.8] = 0
    data = (sound * 32767).astype("<i2").tobytes()
    head = b"RIFF" + (36 + len(data)).to_bytes(4, "little") + b"WAVEfmt " + (16).to_bytes(4, "little")
    head += (
        b"\x01\x00\x01\x00"
        + mix.RATE.to_bytes(4, "little")
        + (mix.RATE * 2).to_bytes(4, "little")
        + b"\x02\x00\x10\x00"
    )
    return head + b"data" + len(data).to_bytes(4, "little") + data


class FakeAI:
    """Stands in for Foundry. Answers come from functions a test can replace."""

    def __init__(self, tables, profile) -> None:
        self.usage = Usage(tables, profile, "test")
        self.calls: list[str] = []
        self.replies: dict[str, Any] = {}
        self.sure = 0.97
        self.voice_down: set[str] = set()
        self.heard: str | None = None
        self._said = ""

    async def agent(self, name, facts, texts=None, private=False):
        self.calls.append(name)
        reply = self.replies[name]
        if isinstance(reply, Exception):
            raise reply
        return reply(facts, texts) if callable(reply) else reply

    async def ask(self, name, message, backup=False, tools=None):
        return await self.agent(name, message)

    async def yes_or_no(self, state, questions, true, false):
        self.calls.append("decision")
        return {k: self.sure(state, q) if callable(self.sure) else self.sure for k, q in questions.items()}

    async def embed(self, texts):
        """Words become numbers, so texts that share words end up close together."""
        vectors = []
        for text in texts:
            vector = [0.0] * 64
            for word in re.findall(r"[a-z0-9]+", text.lower()):
                vector[sum(map(ord, word)) % 64] += 1.0
            vectors.append(vector)
        return vectors

    async def speak(self, turns, family):
        self.calls.append(f"speak-{family}")
        if family in self.voice_down:
            raise ModelFailed("voice down")
        self._said = " ".join(text for _, text in turns)
        return tone(max(3.0, len(self._said.split()) / 3))

    async def transcribe(self, mp3, seconds):
        return self.heard if self.heard is not None else self._said

    async def close(self):
        pass


@pytest.fixture
def ai(profile):
    return FakeAI(store.tables(), profile)


def a_story(number: int = 1, edition: str = "2027-01-04", **changes: Any) -> dict[str, Any]:
    story = {
        "id": f"{edition}-{number:02d}", "edition": edition, "position": number, "topic": "ai-labs", "kind": "release",
        "headline": f"ExampleLab releases Example-{number} with open weights",
        "summary": f"ExampleLab released Example-{number} on 3 January, a coding model with open weights. It costs $1 per million tokens in and $4 out through the company's own service, the company says.",
        "one_line": f"ExampleLab released Example-{number}, an open coding model at $1 per million tokens in.",
        "why_it_matters": "A startup that runs its own coding model can test this one without changing its licence terms.",
        "status": "reported", "happened_at": "2027-01-03", "company": "ExampleLab", "began_on": "", "always": "",
        "claims": [{"text": f"Example-{number} costs $1 per million tokens in and $4 out.", "source": "s1",
                    "gates": {"code": True, "support": 0.97, "second_reader": True}}],
        "sources": [{"id": "s1", "role": "original", "publisher": "ExampleLab", "owner": "ExampleLab",
                     "title": "Introducing Example", "url": f"https://example.com/example-{number}", "published_at": "2027-01-03T08:00:00Z"}],
        "release": None, "outage": None, "what_changed": "", "what_to_watch": "", "follows": "", "companies": ["ExampleLab"], "vector": [],
        "score": {"relevance": 0.8, "importance": 0.6, "pickup": 0.4, "freshness": 0.7, "taste": 0.5, "total": 0.64},
        "reason": "You follow ExampleLab. Two outlets covered it.",
    }  # fmt: skip
    return {**story, **changes}


def an_edition(day: str = "2027-01-04", stories: int = 3, **changes: Any) -> dict[str, Any]:
    listed = [a_story(n, day) for n in range(1, stories + 1)]
    return {
        "id": day, "date": day[:10], "kind": "daily", "ready_at": f"{day[:10]}T01:30:00Z",
        "window": {"since": "2027-01-01T01:00:00Z", "until": f"{day[:10]}T01:00:00Z"},
        "status": {"text": "Nothing is down.", "checked_at": f"{day[:10]}T01:28:00Z", "spoken_time": "6:58 am"},
        "one_minute": [{"story": s["id"], "text": s["one_line"]} for s in listed[:3]], "stories": listed,
        "remember": {"story": listed[0]["id"], "text": listed[0]["one_line"]}, "market": None, "notes": [],
        "corrections": [], "missed": None, "audio": None, "audio_note": "", **changes,
    }  # fmt: skip


def as_json(value: Any) -> str:
    return json.dumps(value)
