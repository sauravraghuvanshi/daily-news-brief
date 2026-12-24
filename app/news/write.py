"""From hundreds of items to about ten checked stories.

tag -> find gaps -> group -> drop what we carried -> score -> choose -> open sources -> write -> check
"""

from __future__ import annotations

import asyncio
import re
from collections import Counter
from datetime import datetime, timedelta
from typing import Any

from ..agents.client import Foundry, ModelFailed, Refused, documents
from ..profile import Profile, describe, topic, zone
from ..security.fetch_guard import Blocked, Fetcher, FetchFailed
from ..settings import config
from ..store.models import Event, Item, clean_url
from ..telemetry import log, step
from . import clean, score
from .check import Source, check_story, in_sources
from .collect import is_social, publisher_of
from .dates import iso, parse_stamp

BATCH = 40
# Pages that list or discuss a story, rather than report it.
NOT_A_SOURCE = re.compile(r"news\.ycombinator\.com|techmeme\.com|latent\.space/news|tldr\.tech|youtube\.com")


# A cloud's own feed says when a model starts running there.
CLOUD_FEEDS = {
    "azure-updates": "microsoft_foundry", "foundry-blog": "microsoft_foundry",
    "aws-new": "amazon_bedrock", "aws-blog": "amazon_bedrock",
    "gcp-notes": "google_cloud", "gcp-blog": "google_cloud",
}  # fmt: skip


def which_to_keep(marks: list[tuple[str, str]], most: int) -> list[int]:
    """The places to keep when there are too many stories, from each one's topic and "always" mark.

    What always gets in stays first, then one story from outside the usual topics, then the
    Editor's order.
    """
    outside = next((n for n, (topic_id, _) in enumerate(marks) if topic_id == "different"), -1)
    order = sorted(range(len(marks)), key=lambda n: (not marks[n][1], n != outside, n))
    return sorted(order[:most])


class Newsroom:
    def __init__(
        self,
        ai: Foundry,
        fetcher: Fetcher,
        profile: Profile,
        taste: score.Taste,
        since: datetime,
        until: datetime,
        weekly: bool = False,
    ) -> None:
        self.ai, self.fetcher, self.profile, self.taste = ai, fetcher, profile, taste
        self.since, self.until, self.weekly = since, until, weekly
        self.reader = describe(profile)
        self.day = until.astimezone(zone(profile)).strftime("%A, %d %B %Y")
        self.searches_left = config("scoring")["search"]["source_searches"]
        self.seen: list[Item] = []  # everything collected for this edition
        self.dropped: list[dict[str, str]] = []
        self.doubts: list[dict[str, Any]] = []  # newer reports that may show we were wrong

    # --- Finding -----------------------------------------------------------------------------

    async def tag(self, items: list[Item]) -> list[Event]:
        """Sort items with a small, cheap model. Keep the ones worth considering."""
        # One address often arrives from several feeds. Read it once, and keep the best source.
        unique: dict[str, Item] = {}
        for item in items:
            if item.id not in unique or item.layer == "official":
                unique[item.id] = item
        kept = list(unique.values())
        batches = [kept[n : n + BATCH] for n in range(0, len(kept), BATCH)]
        with step("tag", items=len(kept)):
            answers = await asyncio.gather(*(self._tag_batch(b) for b in batches))
        pairs = [pair for answer in answers for pair in answer]
        least = config("scoring")["least_relevance"]
        pairs = [(i, t) for i, t in pairs if t["relevance"] >= least or t["always"] != "none"]
        vectors = (
            await self.ai.embed([f"{t['what']} ({', '.join(t['companies'])})" for _, t in pairs])
            if pairs
            else []
        )
        return [clean.one_item_event(i, t, v) for (i, t), v in zip(pairs, vectors, strict=True)]

    async def _tag_batch(self, items: list[Item]) -> list[tuple[Item, dict]]:
        if not items:
            return []
        chosen = {s["id"]: s["topics"] for s in self.profile["sources"]["added"] if s.get("topics")}
        rows = [
            {"n": n, "from": i.publisher, "at": i.published[:16], "title": i.title, "text": i.text[:240]}
            | ({"site_topics": ", ".join(chosen[i.source])} if i.source in chosen else {})
            for n, i in enumerate(items)
        ]
        try:
            answer = await self.ai.ask("tag", f"{self.reader}\n\nItems:\n{documents(rows)}")
        except Refused:
            # Something in this batch tripped a safety filter. Halve it until it's alone.
            if len(items) == 1:
                log.warning("ITEM_REFUSED source=%s", items[0].source)
                return []
            half = len(items) // 2
            return await self._tag_batch(items[:half]) + await self._tag_batch(items[half:])
        known = {t["id"] for t in self.profile["topics"]}
        found = []
        # A small model can skip items in a long list without noticing. Ask about those again.
        told = {tag["n"] for tag in answer["items"]} | set(answer["left_out"])
        forgotten = [i for n, i in enumerate(items) if n not in told]
        if len(forgotten) < len(items):
            found += await self._tag_batch(forgotten)
        for tag in answer["items"]:
            if 0 <= tag["n"] < len(items):
                item = items[tag["n"]]
                if tag["topic"] not in known:
                    tag["topic"] = item.topic if item.topic in known else "different"
                found.append((item, tag))
        return found

    async def find_gaps(self, events: list[Event]) -> list[Item]:
        """Ask the Scout what the feeds missed, a few topics at a time."""
        topics = [t for t in self.profile["topics"] if t["id"] not in ("discussion", "different")]
        # Topics where the reader said "already knew it" come first.
        topics.sort(key=lambda t: not self.taste.wants_earlier(t["id"]))
        searches = min(config("scoring")["search"]["gap_searches"], len(topics))
        groups = [topics[n::searches] for n in range(searches)] if searches else []
        window = f"{self.since:%Y-%m-%d %H:%M} to {self.until:%Y-%m-%d %H:%M} UTC"

        async def look(group: list[dict[str, Any]]) -> list[Item]:
            ids = {t["id"] for t in group}
            have = [e.title for e in sorted(events, key=lambda e: -e.importance) if e.topic in ids][:25]
            theme = "; ".join(f"{t['name']}: {', '.join(t.get('follow', [])[:12])}" for t in group)
            try:
                answer = await self.ai.agent(
                    "scout", f"Task: gaps\nWindow: {window}\nTheme: {theme}\nAlready have: {have}"
                )
            except ModelFailed as problem:
                log.warning("SEARCH_FAILED gaps: %s", problem)
                return []
            return [i for link in answer["links"] if (i := self._from_link(link, group[0]["id"]))]

        with step("gaps", searches=len(groups)):
            return [i for found in await asyncio.gather(*(look(g) for g in groups)) for i in found]

    def _from_link(self, link: dict[str, str], topic_id: str) -> Item | None:
        url = link["url"]
        if not url.startswith("http") or is_social(url):
            return None
        when = parse_stamp(link["published"])
        if when is None or not self.since - timedelta(days=1) <= when <= self.until + timedelta(days=1):
            return None
        name, owner, layer = publisher_of(url)
        return Item(
            source="search",
            publisher=name if name != owner or "." not in name else link["publisher"] or name,
            layer="official" if layer == "official" else "search",
            url=url,
            title=link["title"][:240],
            text=link["what"][:500],
            published=iso(when),
            day_only=len(link["published"]) <= 10,
            topic=topic_id,
            owner=owner,
        )

    # --- Choosing ----------------------------------------------------------------------------

    async def drop_carried(self, events: list[Event], carried: list[dict[str, Any]]) -> list[Event]:
        """Leave out what we already told the reader, unless something new happened."""
        limit = config("scoring")["already_carried"]["similarity"]

        async def fresh(event: Event) -> Event | None:
            best, how = None, 0.0
            for story in carried:
                alike = clean.similarity(event.vector, story.get("vector") or [])
                shared = clean.share_company(event.companies, story.get("companies") or [])
                same_link = {clean_url(i.url) for i in event.items} & {
                    clean_url(s["url"]) for s in story["sources"]
                }
                alike = 1.0 if same_link else alike if shared else alike - 0.15
                if alike > how:
                    best, how = story, alike
            if best is None or how < limit:
                return event
            new = [
                {"from": i.publisher, "at": i.published, "title": i.title, "text": i.text}
                for i in event.items[:4]
            ]
            state = {
                "earlier_story": {"day": best["edition"], "text": f"{best['headline']}. {best['summary']}"},
                "new_reports": new,
            }
            answer = await self.ai.yes_or_no(
                state,
                {
                    "same": "Are the new reports about the same event as the earlier story?",
                    "news": "Do the new reports state something that happened after the earlier story, and that it doesn't mention?",
                    "wrong": "Do the new reports show that a fact in the earlier story was wrong when it was written?",
                },
                "Clearly yes, from the text.",
                "No, or the text doesn't show it.",
            )
            if answer["same"] < 0.5:
                return event
            if answer["wrong"] >= 0.7:
                self.doubts.append({"story": best["id"], "event": event.as_dict()})
            if answer["news"] < 0.6:
                self.dropped.append({"title": event.title, "why": "already carried"})
                return None
            event.follows = best["id"]
            return event

        with step("carried", events=len(events), stories=len(carried)):
            kept = await asyncio.gather(*(fresh(e) for e in events))
        return [e for e in kept if e]

    def shortlist(self, events: list[Event]) -> list[Event]:
        for event in events:
            event.score = score.score(event, self.taste, self.since, self.until)
        ranked = sorted(events, key=lambda e: (-e.score["total"], e.id))
        size = config("scoring")["shortlist"]
        chosen = ranked[:size]
        ids = {e.id for e in chosen}
        chosen += [e for e in ranked[size:] if e.always and e.id not in ids][:8]
        # A quiet topic can be crowded out, so its two best always reach the Editor.
        for t in self.profile["topics"]:
            have = sum(e.topic == t["id"] for e in chosen)
            ids = {e.id for e in chosen}
            chosen += [e for e in ranked if e.topic == t["id"] and e.id not in ids][: max(0, 2 - have)]
        return chosen

    async def choose(self, events: list[Event], most: int) -> list[Event]:
        """The Editor picks and orders. Code keeps the limits."""
        rows = [
            {
                "id": e.id, "topic": e.topic, "kind": e.kind, "always": e.always or "none", "what": e.title,
                "score": e.score["total"], "outlets": sorted({i.publisher for i in e.items})[:6],
                "at": e.latest[:16], "talked_about": any(i.layer == "discussion" for i in e.items),
                "text": " / ".join(f"{i.title}. {i.text[:160]}" for i in e.items[:3]),
            }
            for e in events
        ]  # fmt: skip
        facts = f"Task: choose\nEdition: {self.day}\nChoose up to {most} stories.\n{self.reader}"
        learned = [s["text"] for s in self.taste.sentences(self.profile) if s["active"]][:12]
        if learned:
            facts += "\nLearned from the reader's votes, as told to them:\n- " + "\n- ".join(learned)
        if self.weekly:
            facts += "\nThis is the weekly review: choose the stories that mattered most across the week."
        with step("choose", events=len(events)):
            answer = await self.ai.agent("editor", facts, rows)
        return self.settle(answer["choices"], events, most)

    def settle(self, choices: list[dict[str, Any]], events: list[Event], most: int) -> list[Event]:
        by_id = {e.id: e for e in events}
        known = {t["id"] for t in self.profile["topics"]}
        cap = self.profile["edition"]["max_per_topic"]
        used: set[str] = set()
        picked: list[Event] = []
        per_topic: Counter[str] = Counter()
        for choice in choices:
            event = by_id.get(choice["event"])
            if event is None or event.id in used:
                continue
            others = [by_id[m] for m in choice["merge"] if m in by_id and m not in used and m != event.id]
            used |= {event.id, *(o.id for o in others)}
            if others:
                merged = clean.merge([event, *others])
                merged.id, merged.score = event.id, event.score
                merged.title = event.title
                event = merged
            event.topic = choice["topic"] if choice["topic"] in known else event.topic
            event.always = "" if choice["always"] == "none" else choice["always"]
            if not event.always and per_topic[event.topic] >= cap:
                continue
            per_topic[event.topic] += not event.always
            picked.append(event)
        if "different" in known and not self.weekly and all(e.topic != "different" for e in picked):
            # The Editor forgot it, and without it the brief shrinks to what the reader already likes.
            outside = [e for e in events if any(i.topic == "different" for i in e.items)]
            spare = [e for e in outside if e.topic == "different" and e.id not in used]
            picked += sorted(spare, key=lambda e: -e.score["total"])[:1]
        return [picked[n] for n in which_to_keep([(e.topic, e.always) for e in picked], most)]

    # --- Sources -----------------------------------------------------------------------------

    async def open_sources(self, event: Event) -> list[Source]:
        """Read the original and an independent report, searching for whichever is missing."""
        items = [i for i in event.items if not NOT_A_SOURCE.search(i.url) and not is_social(i.url)]
        items.sort(key=lambda i: ({"official": 0, "reporting": 1, "search": 2}.get(i.layer, 3), i.published))
        opened = await self._open(items, [], 3)
        if self._missing(event, opened) and self._may_search(event):
            self.searches_left -= 1
            opened = await self._open(await self._search_sources(event), opened, 4)
        for number, source in enumerate(opened, 1):
            source.id = f"s{number}"
        return opened

    def _may_search(self, event: Event) -> bool:
        """Two searches are kept for new models and stories that always get in. They need the original most."""
        kept = 0 if event.kind == "release" or event.always else 2
        return self.searches_left > kept and self.ai.usage.allows("extra_searches")

    def _missing(self, event: Event, opened: list[Source]) -> bool:
        if self.weekly:
            return True  # look for what changed since the story ran
        official = any(s.layer == "official" for s in opened)
        owners = {s.owner for s in opened if s.layer != "official"}
        if topic(self.profile, event.topic)["id"] == "india-politics" or event.kind == "politics":
            return len(owners) < 2
        if event.kind == "release":
            # A release needs price, licence and where it runs, which are rarely in one place.
            return len(opened) < 2 or not official
        thin = sum(len(s.text) for s in opened) < 600
        return thin or not opened or (not owners and bool(event.always or event.importance >= 0.6))

    async def _open(self, items: list[Item], opened: list[Source], most: int) -> list[Source]:
        sources = list(opened)
        for item in items:
            if len(sources) >= most:
                break
            links = {clean_url(s.url) for s in sources}
            owners = Counter(s.owner for s in sources)
            name, owner, layer = item.publisher, item.owner or item.publisher, item.layer
            if layer in ("discussion", "search"):
                name, owner, layer = publisher_of(item.url)
            # One report from each owner is enough, but a company's own pages can add detail.
            if clean_url(item.url) in links or owners[owner] >= (2 if layer == "official" else 1):
                continue
            text, title, published, partial = "", item.title, item.published, False
            try:
                page = await self.fetcher.get(item.url, timeout=20)
                found = await asyncio.to_thread(clean.article, page)
                text, title = found.text, found.title or item.title
                published = found.published or item.published
            except (Blocked, FetchFailed, ValueError) as problem:
                log.info("SOURCE_NOT_OPENED %s: %s", name, str(problem)[:80])
            if len(text) < 300:
                # Behind a paywall or a bot check. The feed's own summary may still be enough.
                text, partial = f"{item.title}. {item.text}", True
                if len(item.text) < 80:
                    continue
            role = "original" if layer == "official" else "independent"
            sources.append(
                Source("", name, owner, layer, role, title, item.url, published, text[:30_000], partial)
            )
        return sources

    async def _search_sources(self, event: Event) -> list[Item]:
        about = "; ".join(f"{i.publisher}: {i.title}" for i in event.items[:3])
        want = " Also look for price, licence and where the model runs." if event.kind == "release" else ""
        if self.weekly:
            want = " Look for what has changed since then, and any dated next step."
        try:
            with step("find_source"):
                answer = await self.ai.agent(
                    "scout",
                    f"Task: sources\nEvent: {event.title}\nReports so far: {about}\nHappened about {event.latest[:10]}.{want}",
                )
        except ModelFailed as problem:
            log.warning("SEARCH_FAILED sources: %s", problem)
            return []
        items = []
        for link in answer["links"][:5]:
            url = link["url"]
            if not url.startswith("http") or is_social(url) or NOT_A_SOURCE.search(url):
                continue
            name, owner, layer = publisher_of(url)
            if name == owner and "." in name and link["publisher"]:
                name = owner = link["publisher"]
            layer = "official" if link["role"] == "original" and layer != "reporting" else layer
            if link["role"] == "original" and not any(
                o.owner == owner for o in event.items if o.layer == "reporting"
            ):
                layer = "official"
            when = parse_stamp(link["published"])
            items.append(
                Item(
                    "search",
                    name,
                    layer,
                    url,
                    link["title"],
                    link["what"],
                    iso(when) if when else "",
                    owner=owner,
                )
            )
        return items

    # --- Writing and checking ----------------------------------------------------------------

    async def write(self, event: Event) -> dict[str, Any] | None:
        """Write one story and check it. Rewrite once if a check fails, then give it up."""
        with step("story", topic=event.topic) as span:
            sources = await self.open_sources(event)
            problem = self._cannot_use(event, sources)
            if problem:
                self.dropped.append({"title": event.title, "why": problem})
                span.set_attribute("result", problem)
                return None
            fix: list[str] = []
            for attempt in range(1 + config("scoring")["checks"]["rewrites"]):
                try:
                    story = await self._draft(event, sources, fix)
                except Refused:
                    # A page with hidden instructions spoils the whole call. Go on without it.
                    sources = await self._without_bad_source(event, sources)
                    if self._cannot_use(event, sources):
                        break
                    continue
                if story is None:
                    why = (
                        "old news" if fix and fix[0].startswith("Old news") else "no real effect on your work"
                    )
                    self.dropped.append({"title": event.title, "why": why})
                    span.set_attribute("result", "left out by the Editor")
                    return None
                fix = self._old_news(event, story) or await check_story(self.ai, story, sources, self.day)
                if not fix:
                    span.set_attribute("result", "passed")
                    span.set_attribute("attempts", attempt + 1)
                    return self._finish(event, story, sources)
                log.info("CHECK_FAILED attempt=%d problems=%d first=%s", attempt + 1, len(fix), fix[0][:160])
            self.dropped.append(
                {"title": event.title, "why": f"failed its checks: {fix[0][:200] if fix else 'refused'}"}
            )
            span.set_attribute("result", "failed checks")
            return None

    def _cannot_use(self, event: Event, sources: list[Source]) -> str:
        if not sources:
            return "no source could be opened"
        owners = {s.owner for s in sources if s.layer != "official"}
        if (event.topic == "india-politics" or event.kind == "politics") and len(owners) < 2:
            return "politics needs two outlets with different owners"
        if len(sources) == 1 and self.taste.distrusts(sources[0].publisher):
            return "you don't trust its only source"
        return ""

    def _old_news(self, event: Event, story: dict[str, Any]) -> list[str]:
        """An event from before the last edition needs something new. A long outage or debate doesn't."""
        when = parse_stamp(story["happened_on"])
        edge = self.since - timedelta(days=config("scoring")["old_after_days"])
        lasting = self.weekly or event.kind == "outage" or event.topic == "discussion"
        if lasting or when is None or when >= edge:
            return []
        return [
            f"Old news: this happened on {when:%d %B}, before the last edition. If a source reports something new "
            f"since {self.since:%d %B}, lead with that and give its day. If not, return no story."
        ]

    async def _without_bad_source(self, event: Event, sources: list[Source]) -> list[Source]:
        good = []
        for source in sources:
            try:
                await self.ai.ask("digest", f"Window: any\n{documents([source.brief(event.title, 5000)])}")
                good.append(source)
            except Refused:
                log.warning("SOURCE_REFUSED %s", source.publisher)
            except ModelFailed:
                good.append(source)
        return good

    async def _draft(self, event: Event, sources: list[Source], fix: list[str]) -> dict[str, Any] | None:
        note = topic(self.profile, event.topic).get("note", "")
        facts = [
            "Task: write",
            f"Edition: {self.day}",
            f"Reader: {self.profile['reader']['role'].strip()}",
            f"A story is useful when: {self.profile['reader']['useful_when'].strip()}",
            f"Event: {event.id}. {event.title}. Topic: {event.topic}. Kind: {event.kind}.",
        ]
        if note:
            facts.append(f"Topic note: {note}")
        if self.taste.wants_depth(event.topic):
            facts.append("This reader finds this topic too basic. Give the technical detail that matters.")
        if self.weekly:
            facts.append("This is a weekly review. Fill in what_changed and what_to_watch.")
        if event.follows:
            facts.append("We carried an earlier story on this. Lead with what is new.")
        if fix:
            facts.append("fix:\n- " + "\n- ".join(fix[:12]))
        texts = [s.brief(event.title, 7000 if s.role == "original" else 5000) for s in sources]
        answer = await self.ai.agent("editor", "\n".join(facts), texts)
        return answer["stories"][0] if answer["stories"] else None

    def _finish(self, event: Event, draft: dict[str, Any], sources: list[Source]) -> dict[str, Any]:
        """Add what code knows: scores, reasons, status and clean source records."""
        used = {c["source"] for c in draft["claims"]} | {s["id"] for s in draft["sources"]}
        kept = [s for s in sources if s.id in used] or sources
        kept.sort(key=lambda s: s.role != "original")
        owners = {s.owner for s in kept if s.layer != "official"}
        official = any(s.layer == "official" for s in kept)
        if draft["certainty"] == "unconfirmed":
            status = "unconfirmed"
        else:
            status = "confirmed" if (official and owners) or len(owners) >= 2 else "reported"
        if draft["release"]:
            kept = [*kept, *self._complete_release(draft["release"], event, kept)]
        story = {
            key: draft[key]
            for key in (
                "headline", "summary", "one_line", "why_it_matters", "company", "began_on", "claims", "release",
                "outage", "what_changed", "what_to_watch",
            )
        }  # fmt: skip
        story |= {
            "topic": event.topic,
            "kind": event.kind,
            "always": event.always,
            "status": status,
            "happened_at": draft["happened_on"] or event.latest[:10],
            "sources": [
                {
                    "id": s.id,
                    "role": s.role,
                    "publisher": s.publisher,
                    "owner": s.owner,
                    "title": s.title,
                    "url": s.url,
                    "published_at": s.published,
                }
                for s in kept
            ],
            "score": event.score,
            "companies": event.companies,
            "vector": event.vector,
            "follows": event.follows,
        }
        story["reason"] = score.reason(story, event, self.profile, self.taste)
        return story

    def _complete_release(self, release: dict[str, Any], event: Event, sources: list[Source]) -> list[Source]:
        """Where the model runs, from places that say so themselves. Returns them as extra sources."""
        runs = release["runs_on"]
        extra: list[Source] = []
        hugging = [i.url for i in event.items if "huggingface.co/" in i.url and "/blog/" not in i.url]
        if hugging or any("huggingface.co/" in s.url and "/blog/" not in s.url for s in sources):
            runs["hugging_face"] = "yes"
        name = re.sub(r"[-\s]", "", release["model"].lower())
        for item in self.seen:
            place, words = CLOUD_FEEDS.get(item.source, ""), f"{item.title} {item.text}".lower()
            if not place or runs[place] != "not checked" or len(name) < 5:
                continue
            if name in re.sub(r"[-\s]", "", words) and re.search(
                r"\bavailab|\bnow (?:on|in)\b|\bpreview\b", words
            ):
                runs[place] = "yes"
                known = {clean_url(s.url) for s in sources}
                if clean_url(item.url) not in known:
                    extra.append(
                        Source(f"c{len(extra) + 1}", item.publisher, item.owner, "official", "original", item.title, item.url, item.published, "")
                    )  # fmt: skip
        return extra

    # --- The market line ---------------------------------------------------------------------

    async def market_line(self, items: list[Item]) -> dict[str, str] | None:
        """How the indices the reader follows closed, from an article that says so."""
        followed = topic(self.profile, "markets").get("follow", [])
        if not followed:
            return None
        local = zone(self.profile)
        until = self.until.astimezone(local)
        # Before the evening, the latest close is the day before's.
        day = until.date() if until.hour >= 17 else until.date() - timedelta(days=1)
        while day.weekday() > 4:
            day -= timedelta(days=1)
        names = re.compile("|".join(re.escape(n) for n in followed), re.I)
        closing = re.compile(
            r"clos|end|settl|finish|gain|fall|drop|slip|ris|surg|tumbl|rall|snap|shed|higher|lower", re.I
        )
        likely = [
            i for i in items
            if i.topic == "markets" and names.search(i.title) and closing.search(i.title)
            and (when := parse_stamp(i.published)) and when.astimezone(local).date() >= day
        ]  # fmt: skip
        likely.sort(key=lambda i: i.published, reverse=True)
        sources = await self._open(likely[:8], [], 3)
        for number, source in enumerate(sources, 1):
            source.id = f"s{number}"
        if not sources:
            return None
        try:
            answer = await self.ai.ask(
                "market",
                f"Day: {day:%A, %d %B %Y}\nIndices: {', '.join(followed)}\n{documents([s.brief('close index points', 4000) for s in sources])}",
            )
        except ModelFailed:
            return None
        chosen = next((s for s in sources if s.id == answer["source"]), None)
        parts = [
            f"{i['name']} closed at {i['level']}, {i['change']}."
            for i in answer["indices"]
            if i["level"] and i["change"]
        ]
        if not answer["found"] or not chosen or not parts:
            return None
        text = " ".join(parts)
        if in_sources(text, [chosen], numbers_only=True):
            log.info("MARKET_LINE dropped: its figures aren't in the source")
            return None
        return {
            "text": text,
            "as_of": f"Close on {day:%A}, {day.day} {day:%B}",
            "publisher": chosen.publisher,
            "url": chosen.url,
        }
