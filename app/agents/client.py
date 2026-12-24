"""Every call to Microsoft Foundry goes through here.

- Agents are published from app/agents/prompts, and this commit's versions are pinned.
- If an agent's model fails, the same prompt runs on the backup model from config/models.yaml.
- Every answer is checked against its JSON schema in code, whatever the provider promises.
- Text from the web is passed as data between document marks, where Foundry's prompt shields
  look for hidden instructions. If they find any, the call is refused and `Refused` is raised.
"""

from __future__ import annotations

import asyncio
import json
import random
import re
import time
from functools import lru_cache
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

import httpx
import jsonschema
import yaml

from ..settings import config, settings
from ..telemetry import log, step
from ..usage import Usage, price_of

HERE = Path(__file__).resolve().parent
PROJECT_SCOPE = "https://ai.azure.com/.default"
RESOURCE_SCOPE = "https://cognitiveservices.azure.com/.default"
TRANSCRIBE_VERSION = "2025-04-01-preview"


class ModelFailed(Exception):
    """The model didn't give a usable answer, even after trying again."""


class Refused(ModelFailed):
    """A safety filter stopped the call. Often this means a page had hidden instructions."""


@lru_cache
def prompt(name: str) -> tuple[dict[str, Any], str]:
    """A prompt file's header and text."""
    _, header, text = (HERE / "prompts" / f"{name}.md").read_text(encoding="utf-8").split("---\n", 2)
    return yaml.safe_load(header) or {}, text.strip()


@lru_cache
def schema(name: str) -> dict[str, Any]:
    return json.loads((HERE / "schemas" / f"{name}.json").read_text(encoding="utf-8"))


@lru_cache
def versions() -> dict[str, str]:
    path = HERE / "versions.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def documents(texts: list[dict[str, Any]]) -> str:
    """Mark text from the web as data. The marks can't be closed from inside."""
    body = json.dumps(texts, ensure_ascii=False).replace("documents>", "documents&gt;")
    return f'""" <documents>\n{body}\n</documents> """'


def output_format(name: str) -> dict[str, Any]:
    return {"format": {"type": "json_schema", "name": name, "schema": schema(name), "strict": True}}


class Foundry:
    def __init__(
        self,
        usage: Usage,
        credential: Any = None,
        transport: httpx.AsyncBaseTransport | None = None,
        waits: tuple[float, ...] = (2, 6, 15, 30),
    ) -> None:
        self.usage = usage
        self._credential = credential
        self._http = httpx.AsyncClient(transport=transport, timeout=httpx.Timeout(240, connect=15))
        self._waits = waits
        self._busy = asyncio.Semaphore(6)
        self._tokens: dict[str, tuple[str, float]] = {}
        self._signing_in = asyncio.Lock()

    async def close(self) -> None:
        await self._http.aclose()

    # --- Text models -------------------------------------------------------------------------

    async def agent(
        self, name: str, facts: str, texts: list[dict[str, Any]] | None = None, private: bool = False
    ) -> dict:
        """Run a published agent. Falls back to the same prompt on the backup model.

        With `private`, Foundry is asked not to keep the exchange. Questions use it. Where no agents
        are published, as in the news test set, the prompt in this folder is used directly.
        """
        header, _ = prompt(name)
        message = f"{facts}\n\n{documents(texts)}" if texts else facts
        version = versions().get(name)
        if version is None:
            return await self.ask(name, message)
        try:
            agent = {"type": "agent_reference", "name": name, "version": version}
            body: dict[str, Any] = {"agent_reference": agent, "input": message}
            if private:
                body["store"] = False
            return await self._respond(name, header, body)
        except Refused:
            raise
        except ModelFailed as problem:
            log.warning("agent %s failed, using a plain call: %s", name, problem)
            return await self.ask(name, message, backup=True)

    async def ask(
        self, name: str, message: str, backup: bool = False, tools: list[dict[str, Any]] | None = None
    ) -> dict:
        """Run a prompt as a plain model call: one question, one answer."""
        header, text = prompt(name)
        job = config("models")["jobs"][header["job"]]
        order = [job["backup"], job["use"]] if backup else [job["use"], job["backup"]]
        problem: ModelFailed | None = None
        for model in [m for m in order if m]:
            body: dict[str, Any] = {"model": model, "instructions": text, "input": message, "store": False}
            body["text"] = output_format(header["schema"])
            if job.get("effort"):
                body["reasoning"] = {"effort": job["effort"]}
            if tools or header.get("tools"):
                body["tools"] = tools or header["tools"]
            try:
                return await self._respond(name, header, body)
            except Refused:
                raise
            except ModelFailed as failed:
                problem = failed
        raise problem or ModelFailed(f"no model is set for {name}")

    async def _respond(self, name: str, header: dict[str, Any], body: dict[str, Any]) -> dict:
        url = f"{settings().foundry_project}/openai/v1/responses"
        with step(f"ai.{name}") as span:
            for attempt in range(2):
                reply = await self._post(url, PROJECT_SCOPE, body)
                self._count(name, reply, span)
                pieces = [
                    part.get("text", "")
                    for item in reply.get("output", [])
                    if item.get("type") == "message"
                    for part in item.get("content", [])
                ]
                try:
                    answer = json.loads("".join(pieces))
                    jsonschema.validate(answer, schema(header["schema"]))
                    return answer
                except (json.JSONDecodeError, jsonschema.ValidationError) as problem:
                    reason = str(problem).split("\n")[0][:160]
                    log.warning(
                        "%s gave an answer in the wrong shape (try %d): %s", name, attempt + 1, reason
                    )
            raise ModelFailed("the answer didn't fit its schema")

    def _count(self, name: str, reply: dict[str, Any], span: Any) -> None:
        used = reply.get("usage") or {}
        tokens_in, tokens_out = used.get("input_tokens", 0), used.get("output_tokens", 0)
        details = used.get("input_tokens_details") or {}
        cached, written = details.get("cached_tokens", 0), details.get("cache_write_tokens", 0)
        model = re.sub(r"-20\d\d-\d\d-\d\d$", "", reply.get("model") or "")
        searches = sum(
            item.get("type") == "web_search_call"
            and (item.get("action") or {}).get("type", "search") == "search"
            for item in reply.get("output", [])
        )
        usd = price_of(model, tokens_in, cached, tokens_out, written)
        usd += searches * config("prices")["per_search"]
        facts = {"model": model, "tokens_in": tokens_in, "tokens_out": tokens_out, "searches": searches}
        for key, value in {**facts, "usd": usd, "agent_version": versions().get(name, "")}.items():
            span.set_attribute(key, value)
        self.usage.add(name, usd, cached=cached, **facts)

    # --- Small, single-purpose models --------------------------------------------------------

    async def yes_or_no(
        self, state: Any, questions: dict[str, str], true: str, false: str
    ) -> dict[str, float]:
        """How likely each answer is "yes", from 0 to 1. Used to check claims against a source."""
        job = config("models")["jobs"]["check"]
        body = {
            "model": job["use"],
            "state": state,
            "questions": {
                key: {"type": "noul", "instructions": text, "criteria": {"true": true, "false": false}}
                for key, text in questions.items()
            },
        }
        url = f"{settings().foundry_endpoint}/providers/microsoft/v1/systemone"
        with step("ai.decision", questions=len(questions)):
            try:
                reply = await self._post(url, RESOURCE_SCOPE, body)
                used = reply.get("usage") or {}
                usd = price_of(job["use"], used.get("input_tokens", 0), 0, 0)
                self.usage.add("check", usd, model=job["use"], tokens_in=used.get("input_tokens", 0))
                return {key: float(reply["answers"][key]["noul"]) for key in questions}
            except (ModelFailed, KeyError) as problem:
                log.warning("the decision model failed, using the backup: %s", type(problem).__name__)
        asked = json.dumps({"questions": questions, "true_means": true, "false_means": false})
        answer = await self.ask("decide", f"{asked}\n\n{documents([{'state': state}])}")
        found = {a["key"]: float(a["probability"]) for a in answer["answers"]}
        return {key: found.get(key, 0.0) for key in questions}

    async def embed(self, texts: list[str]) -> list[list[float]]:
        model = config("models")["jobs"]["compare"]["use"]
        host = settings().foundry_endpoint.replace(".cognitiveservices.", ".openai.")
        vectors: list[list[float]] = []
        with step("ai.embed", texts=len(texts)):
            for start in range(0, len(texts), 256):
                body = {"model": model, "input": texts[start : start + 256], "dimensions": 512}
                reply = await self._post(f"{host}/openai/v1/embeddings", RESOURCE_SCOPE, body)
                vectors += [row["embedding"] for row in reply["data"]]
                tokens = reply["usage"]["prompt_tokens"]
                self.usage.add("compare", price_of(model, tokens, 0, 0), model=model, tokens_in=tokens)
        return vectors

    # --- Voices ------------------------------------------------------------------------------

    async def speak(self, turns: list[tuple[str, str]], family: str) -> bytes:
        """Record (voice, text) turns as one WAV file. The text may hold <sub> marks."""
        voices = "".join(f'<voice name="{escape(voice)}">{text}</voice>' for voice, text in turns)
        ssml = (
            '<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" '
            f'xmlns:mstts="http://www.w3.org/2001/mstts" xml:lang="en-US">{voices}</speak>'
        )
        letters = sum(len(re.sub(r"<[^>]+>", "", text)) for _, text in turns)
        headers = {
            "Content-Type": "application/ssml+xml",
            "X-Microsoft-OutputFormat": "riff-48khz-16bit-mono-pcm",
        }
        with step("ai.voice", characters=letters, family=family):
            url = f"{settings().foundry_endpoint}/tts/cognitiveservices/v1"
            audio = await self._send(url, RESOURCE_SCOPE, content=ssml.encode(), headers=headers)
            usd = letters * config("prices")["per_million_characters"][family] / 1_000_000
            self.usage.add("voice", usd, model=family, characters=letters)
            return audio.content

    async def transcribe(self, mp3: bytes, seconds: float) -> str:
        model = config("models")["jobs"]["transcribe"]["use"]
        host = settings().foundry_endpoint.replace(".cognitiveservices.", ".openai.")
        url = f"{host}/openai/deployments/{model}/audio/transcriptions?api-version={TRANSCRIBE_VERSION}"
        with step("ai.transcribe", seconds=round(seconds)):
            files = {"file": ("story.mp3", mp3, "audio/mpeg")}
            reply = await self._send(url, RESOURCE_SCOPE, files=files, data={"response_format": "json"})
            usd = seconds / 3600 * config("prices")["per_transcribed_hour"]
            self.usage.add("transcribe", usd, model=model, seconds=round(seconds))
            return reply.json()["text"]

    async def live_session(self, offer: str, instructions: str, voice: str) -> tuple[str, str]:
        """Start a talk session. Returns its ID and the answer the browser needs to connect."""
        host = settings().foundry_endpoint.replace(".cognitiveservices.", ".openai.")
        body = {
            "session": {
                "model": config("models")["jobs"]["talk"]["use"],
                "instructions": instructions,
                "audio": {"output": {"voice": voice}},
                "delegation": {"type": "client"},
            },
            "transport": {"type": "webrtc", "sdp": offer},
        }
        reply = await self._post(f"{host}/openai/v1/live/sessions", RESOURCE_SCOPE, body)
        return reply["session"]["id"], reply["transport"]["sdp"]

    # --- Sending -----------------------------------------------------------------------------

    async def token(self, scope: str) -> str:
        """One token serves every call until five minutes before it runs out."""
        async with self._signing_in:
            value, expires = self._tokens.get(scope, ("", 0.0))
            if time.time() < expires - 300:
                return value
            if self._credential is None:
                from ..store import credential

                self._credential = credential()
            try:
                fresh = await asyncio.to_thread(self._credential.get_token, scope)
            except Exception as problem:  # each kind of identity raises its own errors
                raise ModelFailed(f"couldn't sign in to Azure: {type(problem).__name__}") from problem
            self._tokens[scope] = (fresh.token, fresh.expires_on)
            return fresh.token

    async def _post(self, url: str, scope: str, body: dict[str, Any]) -> dict[str, Any]:
        return (await self._send(url, scope, json=body)).json()

    async def _send(self, url: str, scope: str, **request: Any) -> httpx.Response:
        """Send, and try again when Azure is busy. A refusal or a bad request is final."""
        headers = {"User-Agent": "daily-news-brief", **request.pop("headers", {})}
        problem = "no answer"
        for wait in (*self._waits, None):
            try:
                headers["Authorization"] = f"Bearer {await self.token(scope)}"
                async with self._busy:
                    reply = await self._http.post(url, headers=headers, **request)
                if reply.status_code < 300:
                    return reply
                problem = f"{reply.status_code} {reply.text[:300]}"
                if "content_filter" in reply.text or "ResponsibleAIPolicyViolation" in reply.text:
                    raise Refused("a safety filter stopped this call")
                if reply.status_code not in (408, 409, 429, 500, 502, 503, 504):
                    break
                asked = reply.headers.get("retry-after", "")
                if wait is not None and asked.isdigit():
                    wait = min(60.0, max(wait, float(asked)))
            except httpx.HTTPError as error:
                problem = type(error).__name__
            if wait is not None:
                await asyncio.sleep(wait * random.uniform(0.8, 1.2))
        raise ModelFailed(problem)
