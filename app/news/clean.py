"""Turn pages into plain article text, and many reports into single events."""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import dataclass

from lxml import html as lxml_html

from ..security.fetch_guard import Page
from ..settings import config
from ..store.models import Event, Item, clean_url
from .dates import iso, parse_stamp
from .sources import tidy


@dataclass
class Article:
    title: str
    text: str
    published: str
    publisher: str
    author: str = ""


def _published(tree: lxml_html.HtmlElement) -> str:
    """The article's own timestamp, from the places publishers put it."""
    for path in (
        "//meta[@property='article:published_time']/@content",
        "//meta[@name='article:published_time' or @name='publish-date' or @name='date']/@content",
        "//meta[@itemprop='datePublished']/@content",
    ):
        for value in tree.xpath(path):
            if when := parse_stamp(value):
                return iso(when)
    for block in tree.xpath("//script[@type='application/ld+json']/text()"):
        if match := re.search(r'"datePublished"\s*:\s*"([^"]+)"', block):
            if when := parse_stamp(match[1]):
                return iso(when)
    stamps = tree.xpath("//article//time/@datetime") or tree.xpath("//time/@datetime")
    when = parse_stamp(stamps[0]) if stamps else None
    return iso(when) if when else ""


def _with_class(tree: lxml_html.HtmlElement, name: str) -> list[lxml_html.HtmlElement]:
    return tree.xpath("//*[contains(concat(' ', normalize-space(@class), ' '), $c)]", c=f" {name} ")


def _for_subscribers(tree: lxml_html.HtmlElement) -> list[lxml_html.HtmlElement]:
    """The parts a page marks as closed to people without a subscription.

    Publishers name them for search engines. The app isn't a subscriber, so it doesn't read them.
    """
    closed = []
    for block in tree.xpath("//script[@type='application/ld+json']/text()"):
        for part in re.findall(r'\{[^{}]*"cssSelector"[^{}]*\}', block):
            if re.search(r'"isAccessibleForFree"\s*:\s*"?false', part, re.I):
                for name in re.findall(r"\.([\w-]+)", part[part.index('"cssSelector"') :]):
                    closed += _with_class(tree, name)
    return closed


def article(page: Page, inside: str = "") -> Article:
    """Read the main text of a page. Raises ValueError when there isn't any.

    A page can carry other pieces beside its own. "inside" is the class that marks its own text.
    """
    if page.status != 200:
        raise ValueError(f"the page answered {page.status}")
    kind = page.headers.get("content-type", "")
    if "json" in kind:
        return Article("", tidy(json.dumps(json.loads(page.body)))[:20_000], "", "")
    if "html" not in kind and "xml" not in kind and kind:
        if "text/" not in kind:
            raise ValueError("this isn't a page of text")
        return Article("", page.text[:60_000], "", "")
    tree = lxml_html.fromstring(page.body)
    whole, held_back = page.text, 0
    if closed := _for_subscribers(tree):
        held_back = max(len(tidy(part.text_content())) for part in closed)
        for part in closed:
            if part.getparent() is not None:
                part.drop_tree()
        whole = lxml_html.tostring(tree, encoding="unicode")
    import trafilatura  # slow to load, so only when a page is read

    found = trafilatura.bare_extraction(whole, url=page.url, with_metadata=True, include_tables=True)
    text = (getattr(found, "text", "") or "").strip()
    if inside and (own := _with_class(tree, inside)):
        text = "\n".join(filter(None, (tidy(p.text_content()) for p in own[0].xpath(".//p")))) or text
    if not text:
        for junk in tree.xpath("//script|//style|//nav|//footer|//header|//noscript|//form"):
            junk.drop_tree()
        text = "\n".join(
            filter(None, (tidy(p.text_content()) for p in tree.xpath("//p|//li|//h2|//h3|//td")))
        )
    if held_back > len(text) or (held_back and len(text) < 300):
        raise ValueError("most of this page is for subscribers")
    title = tidy(getattr(found, "title", "") or tree.findtext(".//title") or "")
    published = _published(tree)
    if not published and (day := getattr(found, "date", None)):
        when = parse_stamp(day)
        published = iso(when) if when else ""
    site, author = tidy(getattr(found, "sitename", "") or ""), tidy(getattr(found, "author", "") or "")
    return Article(title, text, published, site, author)


# --- The part of a source that matters ----------------------------------------------------------

_STOP = set(
    "the a an and or of to in on for with by from at as is are was were be been has have had it its that this "
    "which who will would can could not but than then into over after before about more most one two their "
    "his her they we you i he she also said says new company".split()
)


def words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9][a-z0-9.]*[a-z0-9]|[a-z0-9]", text.lower()) if w not in _STOP}


def relevant(text: str, about: str, limit: int, lead: int = 1200) -> str:
    """The opening of a text, plus the paragraphs closest to a topic, in their original order."""
    if len(text) <= limit:
        return text
    pieces = [p for p in re.split(r"\n+", text) if p.strip()]
    if len(pieces) < 4:  # one long block, so cut at sentences
        pieces = re.split(r"(?<=[.!?])\s+", text)
    wanted = words(about)
    ranked = sorted(range(len(pieces)), key=lambda n: -len(words(pieces[n]) & wanted))
    keep, used = set(), 0
    for number, piece in enumerate(pieces):
        if used + len(piece) > lead:
            break
        keep.add(number)
        used += len(piece)
    for number in ranked:
        if number not in keep and used + len(pieces[number]) <= limit:
            keep.add(number)
            used += len(pieces[number])
    return "\n".join(pieces[n][:limit] for n in sorted(keep))[:limit]


# --- Grouping reports of one event ---------------------------------------------------------------


def overlap(a: str, b: str) -> float:
    one, two = words(a), words(b)
    return len(one & two) / min(len(one), len(two)) if min(len(one), len(two)) >= 4 else 0.0


def similarity(a: list[float], b: list[float]) -> float:
    if not a or not b:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)) or 1.0)


def share_company(a: list[str], b: list[str]) -> bool:
    one = {n.lower() for n in a}
    return any(n.lower() in one or any(n.lower() in m or m in n.lower() for m in one) for n in b)


def same_event(a: Event, b: Event, limit: float | None = None) -> bool:
    """Same link, nearly the same title, or close meaning about the same company."""
    rules = config("scoring")["same_event"]
    if {clean_url(i.url) for i in a.items} & {clean_url(i.url) for i in b.items}:
        return True
    alike = similarity(a.vector, b.vector)
    if not a.companies or not b.companies:
        return alike >= 0.90
    # "Alpha raises $10 million" and "Beta raises $12 million" read alike and are different news.
    if not share_company(a.companies, b.companies):
        return False
    return alike >= (limit or rules["similarity"]) or overlap(a.title, b.title) >= rules["title_overlap"]


_LAYER_RANK = {"official": 0, "reporting": 1, "search": 2, "discussion": 3}


def merge(events: list[Event]) -> Event:
    """Combine reports into one event. The best source speaks for it."""
    ranked = sorted(events, key=lambda e: min(_LAYER_RANK.get(i.layer, 9) for i in e.items))
    first = ranked[0]
    items = {i.id: i for e in ranked for i in e.items}
    names = Counter(n for e in events for n in e.companies)
    flags = Counter(e.always for e in events if e.always)
    topics = Counter(e.topic for e in events if e.topic not in ("discussion", "different"))
    return Event(
        id=first.id,
        title=first.title,
        items=list(items.values()),
        topic=topics.most_common(1)[0][0] if topics else first.topic,
        kind=Counter(e.kind for e in events).most_common(1)[0][0],
        companies=[n for n, _ in names.most_common(3)],
        relevance=max(e.relevance for e in events),
        importance=max(e.importance for e in events),
        always=flags.most_common(1)[0][0] if flags else "",
        vector=first.vector,
        follows=next((e.follows for e in events if e.follows), ""),
    )


def group(events: list[Event]) -> list[Event]:
    """Merge events that are the same thing. Each is compared with the first of each group, so a
    chain of loosely similar stories can't join up."""
    groups: list[list[Event]] = []
    for event in sorted(events, key=lambda e: (-e.importance, e.id)):
        for members in groups:
            if same_event(members[0], event):
                members.append(event)
                break
        else:
            groups.append([event])
    return [merge(g) for g in groups]


def one_item_event(item: Item, tag: dict, vector: list[float]) -> Event:
    return Event(
        id=f"e{item.id}",
        title=tag["what"],
        items=[item],
        topic=tag["topic"],
        kind=tag["kind"],
        companies=tag["companies"][:3],
        relevance=min(1.0, max(0.0, tag["relevance"])),
        importance=min(1.0, max(0.0, tag["importance"])),
        always="" if tag["always"] == "none" else tag["always"],
        vector=vector,
    )
