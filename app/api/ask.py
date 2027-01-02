"""Answer one question, from the brief's own stories first and then the web once."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ..agents.client import Foundry, ModelFailed, Refused
from ..news import markets
from ..news.collect import is_social
from ..profile import Profile, zone
from ..security.signin import Pace, Person, owner
from ..store import blobs, library, tables
from ..usage import Usage
from .votes import needs_profile

router = APIRouter(prefix="/api")
Owner = Annotated[Person, Depends(owner)]
minute, day = Pace(6, 60), Pace(60, 86_400)


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=500)


async def answer(
    question: str, profile: Profile, spoken: bool = False, story: dict[str, Any] | None = None
) -> dict[str, Any]:
    """The question itself is never logged, and Foundry is asked not to keep it."""
    usage = Usage(tables(), profile, "questions")
    if why := usage.refusal("questions"):
        return {"answer": why, "links": [], "found": False}
    stories = library.find_stories(tables(), question, 5)
    if story:
        stories = [story, *(s for s in stories if s["id"] != story["id"])][:5]
    texts = [
        {
            "edition": s["edition"], "headline": s["headline"], "summary": s["summary"], "why": s["why_it_matters"],
            "status": s["status"], "release": s.get("release"), "outage": s.get("outage"),
            "sources": [{"publisher": x["publisher"], "title": x["title"], "url": x["url"], "date": x["published_at"][:10]} for x in s["sources"]],
        }
        for s in stories
    ]  # fmt: skip
    recent = (library.edition(blobs(), e["id"]) or {} for e in library.index(blobs())[:4])
    if shares := markets.for_question(question, recent):
        texts.append(shares)
    today = datetime.now(UTC).astimezone(zone(profile))
    facts = [
        f"Question: {question}",
        f"Today: {today:%A, %d %B %Y}",
        f"spoken: {str(spoken).lower()}",
        f"Reader: {profile['reader']['role'].strip()}",
    ]
    if story:
        facts.append(f'The reader is asking about this story: "{story["headline"]}"')
    ai = Foundry(usage, waits=(1, 3))
    try:
        found = await ai.agent("answerer", "\n".join(facts), texts or None)
    except Refused:
        return {"answer": "I can't answer that one.", "links": [], "found": False}
    except ModelFailed:
        raise HTTPException(503, "The answer didn't come through. Try again in a minute.") from None
    finally:
        await ai.close()
    links = [x for x in found["links"] if x["url"].startswith("https://") and not is_social(x["url"])]
    if found["found"] and not links:
        # A fact without a link isn't an answer we can stand behind.
        return {
            "answer": "I found something, but no source I can link to, so I won't repeat it.",
            "links": [],
            "found": False,
        }
    return {"answer": plain(found["answer"]), "links": links[:6], "found": found["found"]}


def plain(text: str) -> str:
    """The page and the voice both want plain words. Models sometimes add marks and addresses anyway."""
    text = re.sub(r"\s*\(\[[^\]]*\]\([^)]*\)\)", "", text)  # ([site.com](https://...))
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"\*\*|__|^#+[ \t]*|^[ \t]*[-*][ \t]+", "", text, flags=re.M)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


@router.post("/ask")
async def ask(asked: Question, who: Owner) -> dict[str, Any]:
    minute.check(who.id)
    day.check(who.id)
    question = asked.question.strip()
    return await answer(question, needs_profile(), story=named_by_number(question))


def named_by_number(question: str) -> dict[str, Any] | None:
    """ "Story 3" means the third story in the latest edition."""
    asked = re.search(r"\bstory (?:number )?(\d{1,2})\b", question, re.I)
    latest = library.newest(library.index(blobs())) if asked else None
    if not asked or not latest:
        return None
    return tables().get("stories", latest["id"], f"{latest['id']}-{int(asked[1]):02d}")
