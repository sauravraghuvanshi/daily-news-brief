"""Read what a source published. One reader for each shape of source.

    feed         RSS or Atom
    links        a page that lists articles, such as a newsroom
    changelog    one page with dated headings, such as release notes
    huggingface  a lab's models on Hugging Face, newest first
    papers       the daily papers list on Hugging Face
    hackernews   stories with enough points on Hacker News
    tencent      the list behind Tencent Hunyuan's research page

Each reader takes the source's entry in config/sources.yaml and the page, and returns items.
An item without a date is fine: the collector works the date out, or uses the day it first saw it.
"""

from __future__ import annotations

import html
import json
import re
from collections.abc import Callable
from datetime import UTC, datetime, timedelta, timezone
from typing import Any
from urllib.parse import urljoin, urlsplit

import feedparser
from lxml import html as lxml_html

from ...security.fetch_guard import Fetcher, Page
from ...store.models import Item, short_id
from ..dates import find_date, iso, only_a_day, parse_stamp

Source = dict[str, Any]
SNIPPET = 500
WHOLE = 9000  # letters to keep when the feed is all the app will read
FEED_LIMIT = 1_500_000
CHINA = timezone(timedelta(hours=8))


def tidy(text: str | None) -> str:
    """Plain text on one line, with any markup removed."""
    text = re.sub(r"<[^>]+>", " ", html.unescape(text or ""))
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def make_item(source: Source, url: str, title: str, text: str = "", when: datetime | None = None) -> Item:
    most = source.get("keep") or (WHOLE if source.get("feed_only") or source.get("digest") else SNIPPET)
    return Item(
        source=source["id"],
        publisher=source["name"],
        layer=source["layer"],
        url=url,
        title=tidy(title)[:240],
        text=tidy(text)[:most],
        published=iso(when) if when else "",
        day_only=bool(when and only_a_day(when)),
        topic=source.get("topic", ""),
        owner=str(source.get("owner", source["name"])),
    )


def read_feed(source: Source, page: Page, now: datetime) -> list[Item]:
    feed = feedparser.parse(page.body)
    items = []
    for entry in feed.entries:
        link = entry.get("link") or entry.get("id") or ""
        if not link.startswith("http") or not entry.get("title"):
            continue
        stamp = entry.get("published") or entry.get("updated") or entry.get("created")
        when = parse_stamp(stamp) or find_date(stamp or "", now)
        body = entry.get("summary") or ""
        if entry.get("content"):
            body = max(body, entry["content"][0].get("value", ""), key=len)
        items.append(make_item(source, link, entry["title"], body, when))
    if not items and feed.bozo:
        raise ValueError("this isn't a feed")
    return items


_TITLE_TAGS = ".//h1|.//h2|.//h3|.//h4|.//h5"
_AGE = re.compile(r"^(?:\d{1,2}|an?|one)\s*(?:m|min|minute|h|hr|hour|d|day)s?\s+ago\s+", re.I)


def _address(link: Any) -> str:
    return (link.get("href") or "").split("#")[0].split("?")[0]


def _nearest_date(boxes: list[Any], title: str, now: datetime) -> datetime | None:
    """The date closest to the link. A date inside the title comes last: it may be part of the news."""
    for box in boxes:
        for mark in box.iter("time"):
            when = parse_stamp(mark.get("datetime")) or find_date(tidy(" ".join(mark.itertext())), now)
            if when:
                return when
    for box in boxes:
        when = find_date(tidy(" ".join(box.itertext())).replace(title, " "), now)
        if when:
            return when
    return find_date(title, now)


def article_links(source: Source, page: Page) -> list[tuple[Any, list[Any]]]:
    """Every link to an article, with the boxes around it that belong to that article alone."""
    # Some pages name their letters' encoding only in the reply's header, so decode by that first.
    tree = lxml_html.fromstring(page.text.encode(), parser=lxml_html.HTMLParser(encoding="utf-8"))
    tree.make_links_absolute(page.url)
    pattern = re.compile(source["match"])
    here = page.url.rstrip("/")
    links = [
        a
        for a in tree.iter("a")
        if pattern.search(urlsplit(_address(a)).path) and _address(a).rstrip("/") != here
    ]
    # A link such as "Announcements" or "Read more" is a label, unless the same address also
    # appears with a real title.
    titled = {_address(a) for a in links if a.xpath(_TITLE_TAGS) or len(tidy(" ".join(a.itertext()))) >= 25}
    found = []
    for link in links:
        boxes = [link]
        for _ in range(5):
            parent = boxes[-1].getparent()
            if parent is None or ({_address(a) for a in parent.iter("a")} & titled) - {_address(link)}:
                break
            boxes.append(parent)
        found.append((link, boxes))
    return found


def read_links(source: Source, page: Page, now: datetime) -> list[Item]:
    """Find article links by their address, then look around each one for a title and a date."""
    found: dict[str, Item] = {}
    for link, boxes in article_links(source, page):
        words = tidy(" ".join(link.itertext()))
        headings = [h for box in boxes for h in box.xpath(_TITLE_TAGS)[:1]]
        title = words if len(words) >= 25 and not link.xpath(_TITLE_TAGS) else ""
        if not title and headings:
            title = tidy(" ".join(headings[0].itertext()))
        if aged := _AGE.match(title):  # "2 hours ago ExampleWire A headline"
            title = title[aged.end() :].removeprefix(source["name"]).strip()
        if len(title) < 6:
            continue
        around = tidy(" ".join(boxes[-1].itertext()))
        item = make_item(source, _address(link), title, around, _nearest_date(boxes, title, now))
        old = found.get(item.id)
        if old is None or (not old.published and item.published):
            found[item.id] = item
    return list(found.values())


_HEADINGS = {"h1", "h2", "h3", "h4", "h5", "dt", "time", "strong", "button", "summary"}


def _markdown_as_html(text: str) -> bytes:
    """Some sites offer their release notes as Markdown. Headings and paragraphs are enough."""
    lines = []
    for line in text.splitlines():
        line = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", line).strip()
        depth = len(line) - len(line.lstrip("#"))
        plain = html.escape(re.sub(r"[*`_]{1,3}", "", line.lstrip("#-* ")))
        lines.append(f"<h{min(depth, 5)}>{plain}</h{min(depth, 5)}>" if depth else f"<p>{plain}</p>")
    return f"<html><body>{''.join(lines)}</body></html>".encode()


def read_changelog(source: Source, page: Page, now: datetime) -> list[Item]:
    """Split one long page into entries at each dated heading."""
    markdown = "html" not in page.headers.get("content-type", "") and not page.body.lstrip().startswith(b"<")
    tree = lxml_html.fromstring(_markdown_as_html(page.text) if markdown else page.body)
    for junk in tree.xpath("//script|//style|//nav|//footer|//noscript"):
        junk.drop_tree()
    entries: list[tuple[datetime, str, list[str]]] = []
    seen_text = ""
    for node in tree.iter():
        if not isinstance(node.tag, str):
            continue
        own = tidy(node.text)
        if node.tag in _HEADINGS:
            words = tidy(" ".join(node.itertext()))
            when = find_date(words, now) if len(words) < 120 else None
            if when:
                anchor = node.get("id") or next((a.get("id") for a in node.iter() if a.get("id")), "")
                if not entries or entries[-1][0] != when or entries[-1][2]:
                    entries.append((when, anchor or f"{when:%Y-%m-%d}", []))
                seen_text = words
                continue
        for piece in (own, tidy(node.tail)):
            if piece and entries and piece not in seen_text:
                entries[-1][2].append(piece)
    items = []
    for when, anchor, pieces in entries:
        text = " ".join(pieces)
        if len(text) < 15:
            continue
        title = next((w for w in pieces if len(w) > 14), text)[:140]
        url = f"{page.url.split('#')[0]}#{anchor}"
        item = make_item(source, url, f"{source['name']}: {title}", text, when)
        item.id = short_id(f"{url} {text[:80]}")
        items.append(item)
    return items


def read_huggingface(source: Source, page: Page, now: datetime) -> list[Item]:
    items = []
    for model in json.loads(page.body):
        name = model["id"]
        tags = model.get("tags") or []
        licence = next((t.split(":", 1)[1] for t in tags if t.startswith("license:")), "not stated")
        text = f"New on Hugging Face: {name}. Task: {model.get('pipeline_tag') or 'not stated'}. Licence: {licence}."
        when = parse_stamp(model.get("createdAt"))
        items.append(
            make_item(
                source, f"https://huggingface.co/{name}", f"{name} published on Hugging Face", text, when
            )
        )
    return items


def read_papers(source: Source, page: Page, now: datetime) -> list[Item]:
    items = []
    for entry in json.loads(page.body):
        paper = entry.get("paper") or {}
        if paper.get("upvotes", 0) >= source.get("least", 20):
            url = f"https://huggingface.co/papers/{paper['id']}"
            when = parse_stamp(entry.get("publishedAt"))
            items.append(make_item(source, url, paper.get("title", ""), paper.get("summary", ""), when))
    return items


def read_hackernews(source: Source, page: Page, now: datetime) -> list[Item]:
    items = []
    for hit in json.loads(page.body)["hits"]:
        talk = f"https://news.ycombinator.com/item?id={hit['objectID']}"
        text = f"{hit.get('points', 0)} points and {hit.get('num_comments') or 0} comments on Hacker News. Discussion: {talk}"
        when = parse_stamp(hit.get("created_at"))
        items.append(make_item(source, hit.get("url") or talk, hit.get("title") or "", text, when))
    return items


def read_tencent(source: Source, page: Page, now: datetime) -> list[Item]:
    items = []
    for post in json.loads(page.body)["data"]["list"]:
        # The time shown is midnight in China, so it's a day and not a moment.
        day = datetime.fromtimestamp(post["displayPublishTime"], CHINA).date()
        when = datetime(day.year, day.month, day.day, tzinfo=UTC)
        url = f"https://hy.tencent.com/research/{post.get('customUrl') or post['id']}"
        # Pictures and buttons are written as @@@ blocks in the middle of the words.
        words = post.get("desc") or re.sub(r"@@@.*?@@@", " ", post.get("content") or "", flags=re.S)
        items.append(make_item(source, url, post["title"], words, when))
    return items


READERS: dict[str, Callable[[Source, Page, datetime], list[Item]]] = {
    "feed": read_feed,
    "links": read_links,
    "changelog": read_changelog,
    "huggingface": read_huggingface,
    "papers": read_papers,
    "hackernews": read_hackernews,
    "tencent": read_tencent,
}
MAY_BE_EMPTY = ("feed", "papers", "hackernews")  # a quiet day, or nothing with enough votes


async def open_source(
    fetcher: Fetcher, source: Source, since: datetime, headers: dict[str, str] | None = None
) -> Page:
    feed = source["kind"] == "feed"
    return await fetcher.get(
        source["url"].replace("{since}", str(int(since.timestamp()))),
        headers=headers,
        max_bytes=FEED_LIMIT if feed else 6_000_000,
        newest_part=feed,
        post=source.get("post"),
    )


def read(source: Source, page: Page, now: datetime) -> list[Item]:
    if page.status != 200:
        raise ValueError(f"the site answered {page.status}")
    items = READERS[source["kind"]](source, page, now)
    if not items and source["kind"] not in MAY_BE_EMPTY:
        # A page that opens but holds nothing has changed its layout. Say so, or nobody notices.
        raise ValueError("the page opened, but the app found no articles on it")
    return items


def find_feed(page: Page) -> str:
    """Many sites name their feed in the page itself. Used when someone adds a source."""
    if b"<rss" in page.body[:2000] or b"<feed" in page.body[:2000]:
        return page.url
    try:
        tree = lxml_html.fromstring(page.body)
    except (ValueError, lxml_html.etree.ParserError):
        return ""
    for link in tree.xpath("//link[@rel='alternate']"):
        if "rss" in (link.get("type") or "") or "atom" in (link.get("type") or ""):
            return urljoin(page.url, link.get("href") or "")
    return ""
