"""Score events, learn from votes, and explain why a story is here.

    score = 0.35 x relevance + 0.20 x importance + 0.15 x pickup + 0.15 x freshness + 0.15 x taste
    taste = (likes + 1) / (likes + dislikes + 2), for topic, company, kind and source, averaged

The weights are in config/scoring.yaml.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from typing import Any

from ..profile import Profile, followed, topic
from ..settings import config
from ..store.models import Event
from .dates import parse_stamp

FEATURES = ("topic", "company", "kind", "source")
# What each reason for a dislike teaches. "Already knew it" and "Too basic" leave taste alone.
TEACHES = {
    "": FEATURES[:3],
    "not_for_me": FEATURES[:3],
    "distrust_source": ("source",),
    "already_knew": (),
    "too_basic": (),
}


class Taste:
    """What the votes say. Every count fades, halving after a set number of days."""

    def __init__(
        self, votes: list[dict[str, Any]], edits: dict[str, Any], profile: Profile, now: datetime
    ) -> None:
        rules = profile["learning"]
        self.needed = rules["votes_needed"]
        self.likes: dict[tuple[str, str], float] = defaultdict(float)
        self.dislikes: dict[tuple[str, str], float] = defaultdict(float)
        self.counts: dict[tuple[str, str], int] = defaultdict(int)
        self.knew: dict[str, float] = defaultdict(float)
        self.basic: dict[str, float] = defaultdict(float)
        self.off = {tuple(key.split("|", 1)) for key in edits.get("paused", []) + edits.get("deleted", [])}
        weights = config("scoring")["learning"]
        for vote in votes:
            if vote.get("undone"):
                continue
            kind, reason = vote["vote"], vote.get("reason") or ""
            if kind in ("skip", "replay") and not rules["learn_from_skips"]:
                continue
            when = parse_stamp(vote["at"]) or now
            age = max(0.0, (now - when).total_seconds() / 86_400)
            weight = 0.5 ** (age / rules["half_life_days"])
            features = vote["features"]
            if reason == "already_knew":
                self.knew[features["topic"]] += weight
            if reason == "too_basic":
                self.basic[features["topic"]] += weight
            liked = kind in ("like", "replay")
            weight *= {"skip": weights["skip_weight"], "replay": weights["replay_weight"]}.get(kind, 1.0)
            for name in FEATURES if liked else TEACHES.get(reason, FEATURES[:3]):
                key = (name, features.get(name) or "")
                if not key[1]:
                    continue
                (self.likes if liked else self.dislikes)[key] += weight
                self.counts[key] += 1

    def of(self, key: tuple[str, str]) -> float:
        """0.5 until there are enough votes on the same thing."""
        if self.counts[key] < self.needed or key in self.off:
            return 0.5
        return (self.likes[key] + 1) / (self.likes[key] + self.dislikes[key] + 2)

    def score(self, event: Event) -> float:
        parts = [self.of(("topic", event.topic)), self.of(("kind", event.kind))]
        companies = [self.of(("company", c)) for c in event.companies]
        # The strongest feeling about any company in the story, in either direction.
        parts.append(max(companies, key=lambda v: abs(v - 0.5), default=0.5))
        parts.append(max((self.of(("source", i.publisher)) for i in event.items), default=0.5))
        return sum(parts) / len(parts)

    def distrusts(self, publisher: str) -> bool:
        key = ("source", publisher)
        enough = config("scoring")["learning"]["distrust_votes"]
        return key not in self.off and self.dislikes[key] - self.likes[key] >= enough * 0.5

    def wants_earlier(self, topic_id: str) -> bool:
        return self.knew[topic_id] >= self.needed * 0.8

    def wants_depth(self, topic_id: str) -> bool:
        return self.basic[topic_id] >= self.needed * 0.8

    def sentences(self, profile: Profile) -> list[dict[str, Any]]:
        """Everything learned, in plain words, strongest first."""
        found = []
        for key, count in self.counts.items():
            feature, name = key
            likes, dislikes = self.likes[key], self.dislikes[key]
            label = topic(profile, name)["name"] if feature == "topic" else name
            what = {
                "topic": label,
                "company": f"news about {label}",
                "kind": f"{label} stories",
                "source": label,
            }[feature]
            verb = "like" if likes >= dislikes else "want less of"
            if feature == "source":
                verb = "like" if likes >= dislikes else "don't trust"
            up, down = self._raw(key)
            tally = " and ".join(filter(None, (_count(up, "like"), _count(down, "dislike"))))
            active = count >= self.needed or (feature == "source" and self.distrusts(name))
            found.append(
                {
                    "key": f"{feature}|{name}",
                    "text": f"You {verb} {what} ({tally}).",
                    "active": active and key not in self.off,
                    "paused": key in self.off,
                    "strength": round(abs(self.of(key) - 0.5), 3),
                    "needs": max(0, self.needed - count),
                }
            )
        for counts, words in ((self.knew, "hear about {} earlier"), (self.basic, "see more depth on {}")):
            for topic_id, weight in counts.items():
                text = f"You'd like to {words.format(topic(profile, topic_id)['name'])}."
                active = weight >= self.needed * 0.8
                found.append({"key": f"wish|{topic_id}", "text": text, "active": active, "paused": False,
                              "strength": 0.1, "needs": 0 if active else 1})  # fmt: skip
        return sorted(found, key=lambda f: (not f["active"], -f["strength"], f["text"]))

    def _raw(self, key: tuple[str, str]) -> tuple[int, int]:
        total = self.likes[key] + self.dislikes[key]
        up = round(self.counts[key] * self.likes[key] / total) if total else 0
        return up, self.counts[key] - up


def _count(number: int, word: str) -> str:
    return f"{number} {word}{'s' if number != 1 else ''}" if number else ""


def score(event: Event, taste: Taste, since: datetime, until: datetime) -> dict[str, float]:
    """Every part of the score, kept with the story so its reason is always true."""
    rules = config("scoring")
    window = max(1.0, (until - since).total_seconds())
    when = parse_stamp(max((i.published for i in event.items if not i.day_only), default="") or event.latest)
    age = max(0.0, (until - when).total_seconds()) if when else window
    freshness = max(0.0, 1.0 - age / window)
    if taste.wants_earlier(event.topic):
        freshness *= freshness  # an older story loses more
    outlets = {o for o in event.owners if not taste.distrusts(o)}
    parts = {
        "relevance": event.relevance,
        "importance": event.importance,
        "pickup": min(1.0, len(outlets) / rules["pickup_full"]),
        "freshness": freshness,
        "taste": taste.score(event),
    }
    total = sum(rules["weights"][name] * value for name, value in parts.items())
    return {name: round(value, 3) for name, value in {**parts, "total": total}.items()}


ALWAYS_WORDS = {
    "outage": "A major outage at a service you follow always gets in.",
    "flagship": "A new flagship model, or a widely used one retiring, always gets in.",
    "pricing": "A change to prices, quotas or terms always gets in.",
    "security": "A security problem that affects AI apps or cloud accounts always gets in.",
    "law": "A new law or rule on AI, data, chips or cloud always gets in.",
}


def reason(story: dict[str, Any], event: Event, profile: Profile, taste: Taste) -> str:
    # Sources found while writing count too.
    found = {s["owner"] for s in story["sources"] if s["role"] == "independent"}
    outlets = len(event.owners | found)
    return _reason(story, event, outlets, profile, taste)


def _reason(story: dict[str, Any], event: Event, outlets: int, profile: Profile, taste: Taste) -> str:
    """One or two true sentences on why this story is here."""
    parts = []
    if story["topic"] == "different":
        parts.append("Something from outside your usual topics.")
    names = {n.lower(): n for n in followed(profile)}
    hit = next((c for c in [story.get("company", ""), *event.companies] if c and _follows(c, names)), "")
    if story.get("always"):
        parts.append(ALWAYS_WORDS[story["always"]])
    elif hit and story["topic"] != "different":
        parts.append(f"You follow {hit}.")
    elif story["topic"] != "different":
        parts.append(f"It fits {topic(profile, story['topic'])['name']}.")
    if outlets == 1:
        parts.append("One outlet covered it.")
    elif outlets > 1:
        numbers = ("", "", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine")
        parts.append(f"{numbers[outlets] if outlets < len(numbers) else outlets} outlets covered it.")
    if taste.score(event) >= 0.6:
        parts.append("You've liked stories like this.")
    return " ".join(parts)


def _follows(company: str, names: dict[str, str]) -> bool:
    low = company.lower()
    return low in names or any(low in name or name in low for name in names if len(name) > 3 and len(low) > 3)
