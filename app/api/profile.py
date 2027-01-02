"""The profile, first-time setup, sources, settings, and the reader's own data."""

from __future__ import annotations

import io
import json
import re
import zipfile
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Annotated, Any
from urllib.parse import urlsplit

import yaml
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from ..agents.client import Foundry, ModelFailed
from ..jobs.alerts import send
from ..news.collect import is_social
from ..news.dates import iso
from ..news.sources import find_feed, read_feed, read_links
from ..profile import BadProfile, Profile, check, clock, comes, example, fill, load, save
from ..security.fetch_guard import Blocked, Fetcher, FetchFailed
from ..security.keys import alert_public_key, podcast_token
from ..security.signin import Pace, Person, owner, reader
from ..settings import config, settings
from ..store import blobs, library, tables
from ..store.models import short_id
from ..usage import Usage, filed_under

router = APIRouter(prefix="/api")
Reader = Annotated[Person, Depends(reader)]
Owner = Annotated[Person, Depends(owner)]
setup_pace = Pace(8, 3600)
test_pace = Pace(30, 60)
TABLES = ("stories", "votes", "saved", "reads", "sources", "incidents", "usage", "devices")


class Draft(BaseModel):
    first_name: str = Field(min_length=1, max_length=40)
    work: str = Field(min_length=3, max_length=1500)
    follow: str = Field(min_length=3, max_length=2000)
    leave_at: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    days: list[str] = Field(min_length=1, max_length=7)
    drive_minutes: int = Field(ge=0, le=180)
    language: str = Field(pattern="^[a-z]{2}(-[A-Z]{2})?$")
    timezone: str = Field(max_length=60)
    voices: str = Field(default="", max_length=40)
    people: str = Field(default="", max_length=4000)


class Address(BaseModel):
    url: str = Field(max_length=600)
    topics: list[Annotated[str, Field(min_length=1, max_length=40)]] = Field(default=[], max_length=12)
    topic: str = Field(default="", max_length=40)  # what a page saved before December 2026 sends


class Text(BaseModel):
    text: str = Field(max_length=200_000)


class Device(BaseModel):
    subscription: dict[str, Any]
    label: str = Field(default="This device", max_length=80)


class Readers(BaseModel):
    emails: list[str] = Field(max_length=20)


def _save(profile: Profile) -> Profile:
    try:
        return save(blobs(), profile)
    except BadProfile as problem:
        raise HTTPException(422, f"There's a mistake in the profile. {problem}") from None


@router.get("/me")
def me(who: Reader) -> dict[str, Any]:
    profile = load(blobs())
    return {
        "name": profile["reader"]["first_name"] if profile else who.name.split(" ")[0],
        "owner": who.owner,
        "set_up": profile is not None,
        "timezone": profile["reader"]["timezone"] if profile else "",
        "learn_from_skips": bool(profile and profile["learning"]["learn_from_skips"]),
        "comes": comes(profile) if profile else "",
    }


@router.get("/profile")
def get_profile(who: Reader) -> Profile:
    profile = load(blobs())
    if profile is None:
        raise HTTPException(404, "There's no profile yet.")
    return profile


@router.put("/profile")
async def put_profile(request: Request, who: Owner) -> Profile:
    return _save(await request.json())


@router.get("/profile/file")
def export_profile(who: Owner) -> Response:
    text = yaml.safe_dump(load(blobs()) or example(), sort_keys=False, allow_unicode=True, width=88)
    note = "# Your profile. Import it into any copy of the app from Settings.\n"
    headers = {"Content-Disposition": 'attachment; filename="profile.yaml"'}
    return Response(note + text, media_type="application/yaml", headers=headers)


@router.post("/profile/file")
def import_profile(sent: Text, who: Owner) -> Profile:
    try:
        data = yaml.safe_load(sent.text)
    except yaml.YAMLError:
        raise HTTPException(422, "That file couldn't be read. It should be a YAML or JSON profile.") from None
    if not isinstance(data, dict):
        raise HTTPException(422, "That file isn't a profile.")
    return _save(data)


# --- Sources -------------------------------------------------------------------------------------


async def test_source(
    fetcher: Fetcher, url: str, name: str = "", topics: Sequence[str] = (), layer: str = "reporting"
) -> dict[str, Any]:
    """Open an address and see whether the app can read news from it."""
    result: dict[str, Any] = {
        "url": url,
        "name": name or urlsplit(url).netloc.removeprefix("www."),
        "ok": False,
        "newest": "",
        "items": [],
        "problem": "",
    }
    if is_social(url):
        return {
            **result,
            "problem": "The app never reads social networks. Look for a blog or newsletter instead.",
        }
    # The first is its home. "different" is for news from outside the reader's work, so it goes last.
    ordered = sorted(dict.fromkeys(topics or ["different"]), key=lambda t: t == "different")
    base = {"id": f"own-{short_id(url)}", "name": result["name"], "layer": layer}
    base |= {"topic": ordered[0], "topics": ordered}
    now = datetime.now(UTC)
    try:
        page = await fetcher.get(url, max_bytes=1_500_000, newest_part=True, timeout=20)
        if page.status != 200:
            return {**result, "problem": f"The site answered {page.status}."}
        feed = find_feed(page)
        if feed and feed != page.url:
            page = await fetcher.get(feed, max_bytes=1_500_000, newest_part=True, timeout=20)
        if feed and page.status == 200:
            source = {**base, "kind": "feed", "url": feed}
            items = read_feed(source, page, now)
        else:
            path = urlsplit(url).path.rstrip("/")
            source = {**base, "kind": "links", "url": url, "match": f"^{re.escape(path)}/.+"}
            items = read_links(source, page, now)
    except (Blocked, FetchFailed, ValueError) as problem:
        return {**result, "problem": str(problem)[:1].upper() + str(problem)[1:] + "."}
    items.sort(key=lambda i: i.published, reverse=True)
    if not items:
        return {
            **result,
            "problem": "The page opened, but no articles were found on it. Try its news page or feed.",
        }
    shown = [{"title": i.title, "published": i.published} for i in items[:3]]
    return {**result, "ok": True, "newest": items[0].published, "items": shown, "source": source}


@router.post("/sources/test")
async def try_source(asked: Address, who: Owner) -> dict[str, Any]:
    test_pace.check(who.id)
    fetcher = Fetcher()
    try:
        return await test_source(
            fetcher, asked.url.strip(), topics=asked.topics or [asked.topic or "different"]
        )
    finally:
        await fetcher.close()


@router.post("/sources")
async def add_source(asked: Address, who: Owner) -> dict[str, Any]:
    result = await try_source(asked, who)
    if not result["ok"]:
        raise HTTPException(422, result["problem"])
    profile = load(blobs())
    if profile is None:
        raise HTTPException(409, "Set up your brief first.")
    kept = [s for s in profile["sources"]["added"] if s["id"] != result["source"]["id"]]
    profile["sources"]["added"] = [*kept, result["source"]]
    _save(profile)
    return result


@router.delete("/sources/{source_id}")
def remove_source(source_id: str, who: Owner) -> dict[str, bool]:
    profile = load(blobs()) or {}
    own = profile["sources"]
    if any(s["id"] == source_id for s in own["added"]):
        own["added"] = [s for s in own["added"] if s["id"] != source_id]
    else:
        own["removed"] = sorted({*own["removed"], source_id})
    _save(profile)
    return {"ok": True}


@router.post("/sources/{source_id}/restore")
def restore_source(source_id: str, who: Owner) -> dict[str, bool]:
    profile = load(blobs()) or {}
    profile["sources"]["removed"] = [i for i in profile["sources"]["removed"] if i != source_id]
    _save(profile)
    return {"ok": True}


# --- First-time setup ----------------------------------------------------------------------------


@router.post("/setup/draft")
async def draft(asked: Draft, who: Owner) -> dict[str, Any]:
    """Turn plain answers into a profile, with every suggested source tested live."""
    setup_pace.check(who.id)
    base = example()
    known = [s["name"] for s in config("sources")["status_pages"]]
    names = [n.strip()[:80] for n in re.split(r"[\n,;]+", asked.people) if n.strip()][:40]
    facts = (
        f"What they do and who they help: {asked.work}\nWhat they want to follow: {asked.follow}\n"
        f"Services to choose from: {known}\nNames they followed: {names or 'none given'}"
    )
    ai = Foundry(Usage(tables(), base, "setup"))
    try:
        found = await ai.agent("setup-guide", facts)
    except ModelFailed:
        raise HTTPException(503, "The setup guide didn't answer. Try again in a minute.") from None
    finally:
        await ai.close()
    topics: list[dict[str, Any]] = []
    ids: dict[str, str] = {}
    for item in found["topics"][:10]:
        slug = re.sub(r"[^a-z0-9]+", "-", item["name"].lower()).strip("-")[:40] or "topic"
        # A topic that matches a shared one gets that one's sources too.
        shared = next((t for t, words in SHARED.items() if any(w in item["name"].lower() for w in words)), "")
        slug = shared if shared and shared not in ids.values() else slug
        ids[item["name"]] = slug
        low = max(0, min(3, item["fewest"]))
        topics.append({"id": slug, "name": item["name"][:120], "stories": [low, max(low, min(4, item["most"], 4), 1)],
                       "follow": [f[:120] for f in item["follow"][:20]], **({"note": item["note"][:400]} if item["note"] else {})})  # fmt: skip
    for name, slug in (("What people are talking about", "discussion"), ("Something different", "different")):
        if slug not in {t["id"] for t in topics}:
            topics.append({"id": slug, "name": name, "stories": [1, 1]})
    fetcher = Fetcher()
    try:
        tested = []
        for item in found["sources"][:24]:
            home = ids.get(item["topic"], topics[0]["id"])
            tested.append(
                {
                    **await test_source(fetcher, item["url"], item["name"], [home], item["layer"]),
                    "topic": home,
                }
            )
    finally:
        await fetcher.close()
    leave = clock(asked.leave_at)
    minutes = max(4, min(8, asked.drive_minutes or 7))
    profile = fill(
        {
            "version": 1,
            "reader": {"first_name": asked.first_name.strip(), "language": asked.language, "timezone": asked.timezone,
                       "role": found["role"][:600] or asked.work[:600], "useful_when": found["useful_when"][:600]},
            "schedule": {**base["schedule"], "edition_days": asked.days, "ready_by": f"{leave.hour:02d}:{leave.minute:02d}"},
            "edition": {**base["edition"], "audio_minutes": {**base["edition"]["audio_minutes"], "target_low": max(3, minutes - 1), "target_high": max(4, minutes + 1)}},
            "topics": topics,
            "services": [{"name": n, "alert": True} for n in found["services"] if n in known],
            "voices": {"pair": asked.voices},
            "sources": {"added": [t["source"] for t in tested if t["ok"]], "removed": []},
        }
    )  # fmt: skip
    try:
        check(profile)
    except BadProfile as problem:
        raise HTTPException(422, f"The draft has a mistake. {problem}") from None
    return {
        "profile": profile,
        "tested": [{k: v for k, v in t.items() if k != "source"} for t in tested],
        "people": found["people"],
    }


# Words in a topic's name that match it to the shared source list.
SHARED = {
    "china-ai": ("china", "chinese"),
    "ai-labs": ("ai lab", "model", "artificial intelligence", "ai news", "generative"),
    "cloud": ("cloud", "hyperscaler", "infrastructure"),
    "agents": ("agent", "developer", "coding", "programming"),
    "security": ("security", "cyber"),
    "india-startups": ("india startup", "indian startup", "startups in india"),
    "india-politics": ("indian politics", "india politics", "indian policy"),
    "markets": ("indian market", "sensex", "nifty"),
}


# --- Settings ------------------------------------------------------------------------------------


def podcast_url() -> str:
    version = library.state(blobs())["link_version"]
    return f"{settings().base_url}/podcast/{podcast_token(version)}/feed.xml"


@router.get("/settings")
def get_settings(who: Owner) -> dict[str, Any]:
    voices = config("models")["voices"]
    return {
        "podcast_url": podcast_url(),
        "alert_key": alert_public_key(),
        "voices": [{"id": k, "label": v["label"]} for k, v in voices["pairs"].items()],
        "default_voices": voices["default"],
        "readers": library.state(blobs())["readers"],
        "devices": [
            {"id": d["id"], "label": d["label"], "at": d["at"]} for d in tables().rows("devices", "device")
        ],
        "services": [s["name"] for s in config("sources")["status_pages"]],
    }


@router.post("/podcast/new-link")
def new_link(who: Owner) -> dict[str, str]:
    """The old link stops working at once."""
    library.remember(blobs(), link_version=library.state(blobs())["link_version"] + 1)
    return {"podcast_url": podcast_url()}


@router.put("/readers")
def set_readers(asked: Readers, who: Owner) -> dict[str, list[str]]:
    emails = sorted(
        {e.strip().lower() for e in asked.emails if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", e.strip())}
    )
    library.remember(blobs(), readers=emails)
    return {"readers": emails}


@router.post("/devices")
def add_device(asked: Device, who: Owner) -> dict[str, str]:
    endpoint = str(asked.subscription.get("endpoint", ""))
    if not endpoint.startswith("https://"):
        raise HTTPException(422, "This browser didn't give an address for alerts.")
    device = short_id(endpoint)
    tables().put(
        "devices",
        "device",
        device,
        {
            "id": device,
            "label": asked.label,
            "at": iso(datetime.now(UTC)),
            "subscription": asked.subscription,
        },
    )
    return {"id": device}


@router.delete("/devices/{device_id}")
def drop_device(device_id: str, who: Owner) -> dict[str, bool]:
    tables().delete("devices", "device", device_id)
    return {"ok": True}


@router.post("/devices/test")
def test_alert(who: Owner) -> dict[str, int]:
    message = {
        "title": "Alerts are on",
        "body": "This is what an outage alert looks like.",
        "url": "/status",
        "tag": "test",
    }
    return {"sent": send(tables(), message)}


# --- The reader's own data -----------------------------------------------------------------------


@router.get("/data")
def export_data(who: Owner) -> Response:
    """Everything the app holds about the reader, in one file."""
    file = io.BytesIO()
    with zipfile.ZipFile(file, "w", zipfile.ZIP_DEFLATED) as archive:
        for table in TABLES:
            rows = tables().rows(table)
            if table == "devices":
                rows = [{k: v for k, v in r.items() if k != "subscription"} for r in rows]
            archive.writestr(f"{table}.json", json.dumps(rows, indent=1, ensure_ascii=False))
        for name in blobs().list("profile/"):
            archive.writestr(name, blobs().read(name) or b"")
        for name in [*blobs().list("editions/"), *blobs().list("reads/")]:
            if name.endswith(".json"):
                archive.writestr(name, blobs().read(name) or b"")
    headers = {"Content-Disposition": 'attachment; filename="my-daily-news-brief.zip"'}
    return Response(file.getvalue(), media_type="application/zip", headers=headers)


@router.delete("/data")
def delete_data(who: Owner, confirm: str = "") -> dict[str, bool]:
    """Delete everything: profile, votes, editions, audio and history."""
    if confirm != "delete everything":
        raise HTTPException(400, "Type the words to confirm.")
    profile = load(blobs()) or example()
    for prefix in ("editions/", "reads/", "runs/", "profile/"):
        for name in blobs().list(prefix):
            if not name.startswith("runs/locks/"):
                blobs().delete(name)
    keys = {
        "stories": lambda r: (r["edition"], r["id"]),
        "votes": lambda r: (
            "vote",
            r["story"] + ("" if r["vote"] in ("like", "dislike") else f"-{r['vote']}"),
        ),
        "saved": lambda r: ("saved", r["story"]),
        "reads": lambda r: (r["part"], r["id"]),
        "devices": lambda r: ("device", r["id"]),
        "usage": lambda r: (filed_under(r, profile), r.get("key", "")),
    }
    for table, key in keys.items():
        for row in tables().rows(table):
            tables().delete(table, *key(row))
    return {"ok": True}
