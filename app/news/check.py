"""Three gates every claim passes before it's published, on screen or in audio.

1. Code: every number, date, version and name must appear in a cited source.
2. Claim check: a decision model says how likely it is that the source supports the claim.
3. Second reader: a different model looks for old news, company claims shown as fact, missing
   context and loaded words.

A gate returns a list of problems in plain words. An empty list is a pass.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any

from ..agents.client import Foundry
from ..settings import config
from . import facts
from .clean import relevant

TRUE = "The text states it or clearly shows it, with the same number, name and date."
FALSE = "The text says something different, says less, or doesn't mention it."
REPORTED = "Everything the sentence reports is in the text. A short, ordinary explanation of a term is fine."
NOT_REPORTED = "The sentence reports something the text doesn't say, or gets a number, name or date wrong."
ADVICE = re.compile(r"\b(?:should|could|time to|consider|worth)\s+(?:buy|sell|hold|invest)", re.I)


@dataclass
class Source:
    id: str
    publisher: str
    owner: str
    layer: str
    role: str
    title: str
    url: str
    published: str
    text: str
    partial: bool = False  # only the feed's summary could be read

    @property
    def known(self) -> str:
        """Everything this source tells us, including its own name."""
        return f"{self.publisher}\n{self.title}\n{self.text}\n{self.url}"

    def brief(self, about: str, limit: int) -> dict[str, Any]:
        facts_ = {
            "id": self.id,
            "publisher": self.publisher,
            "published": self.published,
            "title": self.title,
        }
        return {**facts_, "text": relevant(self.text, about, limit)}

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def _squash(text: str) -> str:
    return re.sub(r"[-_\s]", "", text.lower())


def in_sources(text: str, sources: list[Source], numbers_only: bool = False) -> list[str]:
    """Gate 1. Find anything in the text that no source gives."""
    problems = []
    known = "\n".join(s.known for s in sources)
    # A source that says "last year" gives the year, once you know when it was published.
    years = {int(s.published[:4]) + shift for s in sources if s.published for shift in (-1, 0, 1)}
    for amount in facts.not_given(text, known):
        if amount.value not in years or amount.unit:
            problems.append(
                f"The number {amount.value:,.12g} {amount.unit} isn't in the source.".replace("  ", " ")
            )
    allowed = set().union(*(facts.days_known(s.text + " " + s.title, s.published) for s in sources))
    for month, day in sorted(facts.days(text) - allowed):
        problems.append(f"The date {day}/{month} isn't in the source.")
    if numbers_only:
        return problems
    for quote in facts.made_up_quotes(text, known):
        problems.append(f'The quote "{quote[:80]}" isn\'t in the source word for word.')
    flat = _squash(known)
    for version in sorted(facts.versions(text)):
        if version not in flat and not _period_known(version, known):
            problems.append(f"The name or version {version} isn't in the source.")
    for name in sorted(facts.names(facts.without_dates(text))):
        if not facts.name_known(name, known):
            problems.append(f"The name {name} isn't in the source.")
    return problems


def _period_known(version: str, known: str) -> bool:
    """Q3 may be written as "third quarter", and FY26 as "fiscal 2026"."""
    low = known.lower()
    if match := re.fullmatch(r"q([1-4])(?:fy)?(\d{2,4})?", version):
        word = ("first", "second", "third", "fourth")[int(match[1]) - 1]
        return f"{word} quarter" in low or f"q{match[1]}" in low
    if match := re.fullmatch(r"fy(?:20)?(\d\d)", version):
        year = match[1]
        return any(
            form in low for form in (f"fy{year}", f"fy20{year}", f"fiscal 20{year}", f"-{year}", f"20{year}")
        )
    return False


async def supported(
    ai: Foundry, claims: dict[str, str], sources: list[Source], true: str = TRUE, false: str = FALSE
) -> dict[str, float]:
    """Gate 2. How likely it is that these sources support each claim."""
    about = " ".join(claims.values())
    # The decision model reads about 32,000 tokens, so send only the part that matters.
    limit = 24_000 // max(1, len(sources))
    state = [{"publisher": s.publisher, "published": s.published, "title": s.title,
              "text": relevant(s.text, about, limit)} for s in sources]  # fmt: skip
    asked = {k: f"Does this source text support this claim? Claim: {text}" for k, text in claims.items()}
    result: dict[str, float] = {}
    keys = list(asked)
    for start in range(0, len(keys), 10):
        part = {k: asked[k] for k in keys[start : start + 10]}
        result |= await ai.yes_or_no({"sources": state}, part, true, false)
    return result


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z₹$\"“])", text) if len(s.strip()) > 12]


async def check_story(ai: Foundry, story: dict[str, Any], sources: list[Source], day: str) -> list[str]:
    """Run all three gates on a story, and mark each claim with its results."""
    by_id = {s.id: s for s in sources}
    mark = config("scoring")["checks"]["support_pass_mark"]
    problems: list[str] = []

    if not story["claims"]:
        problems.append("The story lists no claims.")
    for claim in story["claims"]:
        source = by_id.get(claim["source"])
        found = (
            in_sources(claim["text"], [source]) if source else ["The claim cites a source that isn't there."]
        )
        claim["gates"] = {"code": not found, "support": 0.0, "second_reader": True}
        problems += [f'Claim "{claim["text"]}": {p}' for p in found]
    whole = " ".join((story["headline"] + ".", story["summary"], story["one_line"]))
    problems += [p for p in in_sources(whole, sources) if p not in " ".join(problems)]
    problems += in_sources(story["why_it_matters"], sources, numbers_only=True)
    problems += shape(story)
    if problems:
        # Code is free and certain, so don't pay for the other gates until it passes.
        return problems

    for source in sources:
        own = {str(n): c["text"] for n, c in enumerate(story["claims"]) if c["source"] == source.id}
        for number, chance in (await supported(ai, own, [source])).items() if own else ():
            claim = story["claims"][int(number)]
            claim["gates"]["support"] = round(chance, 3)
            if chance < mark:
                problems.append(f'{source.publisher} may not support this claim: "{claim["text"]}"')
    # The story's own sentences are checked too, in case one says more than its claims do.
    own_words = [story["headline"], *sentences(story["summary"]), story["one_line"]]
    extra = [w for w in (story.get("what_changed", ""), story.get("what_to_watch", "")) if w]
    lines = {str(n): text for n, text in enumerate(own_words + extra)}
    for number, chance in (await supported(ai, lines, sources, REPORTED, NOT_REPORTED)).items():
        if chance < mark - 0.15:
            problems.append(f'The sources may not support this sentence: "{lines[number]}"')
    if problems:
        return problems

    shown = {
        k: story[k] for k in ("headline", "summary", "one_line", "why_it_matters", "certainty", "happened_on")
    }
    about = f"{story['headline']} {story['summary']}"
    texts = [s.brief(about, 5000) for s in sources]
    reading = await ai.agent("checker", f"Task: story\nEdition date: {day}\nStory: {shown}", texts)
    for problem in reading["problems"]:
        if problem["serious"]:
            problems.append(
                f'{problem["kind"].replace("_", " ").capitalize()}: "{problem["words"]}". '
                f"The source says: {problem['source_says']} Fix: {problem['fix']}"
            )
    if problems:
        for claim in story["claims"]:
            claim["gates"]["second_reader"] = False
    return problems


def shape(story: dict[str, Any]) -> list[str]:
    """The limits a schema can't express."""
    problems = []
    if len(story["headline"].split()) > 12:
        problems.append("The headline is over 12 words.")
    count = len(story["summary"].split())
    if not 30 <= count <= 70:
        problems.append(f"The summary has {count} words. It should have 35 to 60.")
    if len(story["one_line"].split()) > 24:
        problems.append("one_line is over 20 words.")
    if not story["why_it_matters"].strip():
        problems.append("why_it_matters is empty.")
    if re.search(r"\b(today|yesterday|tomorrow|recently)\b", f"{story['summary']} {story['one_line']}", re.I):
        problems.append('Give the day instead of "today", "yesterday", "tomorrow" or "recently".')
    if ADVICE.search(f"{story['summary']} {story['why_it_matters']}"):
        problems.append("Don't suggest buying, selling or holding.")
    return problems
