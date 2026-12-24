"""Keep a small copy of every source for the contract tests.

    python scripts/save_samples.py              all sources
    python scripts/save_samples.py qwen kimi    only these

A copy holds the first few items, cut short, without author names or styling. It's kept only if
the app reads the same items from it as from the full page. Run this after you add a source, or
when a site changes its layout and you've fixed the reader.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
from datetime import UTC, datetime, timedelta
from typing import Any

from common import ROOT
from lxml import etree
from lxml import html as lxml_html

sys.path.insert(0, str(ROOT))

from app.news.dates import find_date, iso
from app.news.sources import _HEADINGS, _address, article_links, open_source, read, tidy
from app.security.fetch_guard import Blocked, Fetcher, FetchFailed, Page
from app.settings import config

SAMPLES = ROOT / "tests" / "contract" / "samples"
WORDS = 160
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
LONG_ID = re.compile(r"\b[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\b", re.I)  # looks like an Azure ID
ENTRY_TAGS = {"title", "link", "id", "guid", "pubDate", "published", "updated", "date", "created"}
BODY_TAGS = {"description", "summary", "content", "encoded"}


def small_feed(source: dict, page: Page, items: list, now: datetime) -> str:
    root = etree.fromstring(page.body, etree.XMLParser(recover=True, no_network=True, resolve_entities=False))
    entries = root.xpath("//*[local-name()='item' or local-name()='entry']")
    keep = [
        e
        for e in entries
        if any(i.title == tidy(e.xpath("string(*[local-name()='title'])"))[:240] for i in items)
    ]
    for entry in entries:
        if entry not in keep[:3]:
            entry.getparent().remove(entry)
    for entry in keep[:3]:
        for child in list(entry):
            name = etree.QName(child).localname if isinstance(child.tag, str) else ""
            if name in BODY_TAGS:
                words = tidy(" ".join(child.itertext()))[:WORDS]
                for inner in list(child):
                    child.remove(inner)
                child.text = words
                child.attrib.clear()
            elif name not in ENTRY_TAGS:
                entry.remove(child)
    for parent in {e.getparent() for e in keep[:3]}:
        for child in list(parent):
            if child not in keep and etree.QName(child).localname not in ("title", "link"):
                parent.remove(child)
    return etree.tostring(root, encoding="unicode")


def shorten(tree: Any, keep: set[str]) -> str:
    """Drop styling and scripts, and cut long text."""
    for junk in tree.xpath("//script|//style|//svg|//img|//noscript|//comment()|//picture|//video|//iframe"):
        if junk.getparent() is not None:
            junk.drop_tree()
    for node in tree.iter():
        for name in list(node.attrib):
            if name not in keep:
                del node.attrib[name]
        node.text = node.text and re.sub(r"\s+", " ", node.text)[:WORDS]
        node.tail = node.tail and re.sub(r"\s+", " ", node.tail)[:WORDS]
    return '<meta charset="utf-8">' + lxml_html.tostring(tree, encoding="unicode")


def small_links(source: dict, page: Page, items: list, now: datetime) -> str:
    wanted = {i.url for i in items}
    keep: set[Any] = set()
    for link, boxes in article_links(source, page):
        if _address(link) in wanted:
            keep |= set(boxes[-1].iter()) | set(boxes[-1].iterancestors())
    tree = next(iter(keep)).getroottree().getroot()
    for node in list(tree.iter()):
        if node not in keep and node.getparent() is not None:
            node.getparent().remove(node)
    return shorten(tree, {"href", "datetime", "id"})


def small_changelog(source: dict, page: Page, items: list, now: datetime) -> str:
    if not page.body.lstrip().startswith(b"<") and "html" not in page.headers.get("content-type", ""):
        lines, dated = [], 0
        for line in page.text.splitlines():
            dated += line.startswith("#") and find_date(line, now) is not None
            if dated > len(items) + 1:
                break
            lines.append(line[:WORDS])
        return "\n".join(lines)
    tree = lxml_html.fromstring(page.body)
    for junk in tree.xpath("//nav|//footer|//head|//script|//style|//noscript"):
        junk.drop_tree()
    dates: list[datetime] = []
    for node in list(tree.iter()):
        if len(dates) > len(items) + 1 and node.getparent() is not None:
            node.getparent().remove(node)  # everything after the last entry we keep
            continue
        words = tidy(" ".join(node.itertext())) if node.tag in _HEADINGS else ""
        when = find_date(words, now) if words and len(words) < 120 else None
        if when and when not in dates:
            dates.append(when)
    return shorten(tree, {"id"})


def small_json(source: dict, page: Page, items: list, now: datetime) -> str:
    data = json.loads(page.body)
    if source["kind"] == "hackernews":
        fields = ("objectID", "title", "url", "points", "num_comments", "created_at")
        return json.dumps({"hits": [{k: h.get(k) for k in fields} for h in data["hits"][:3]]})
    if source["kind"] == "papers":
        rows = [d for d in data if d["paper"].get("upvotes", 0) >= source.get("least", 20)][:3]
        return json.dumps(
            [
                {
                    "publishedAt": d["publishedAt"],
                    "paper": {k: d["paper"].get(k) for k in ("id", "title", "upvotes")}
                    | {"summary": d["paper"].get("summary", "")[:WORDS]},
                }
                for d in rows
            ]
        )
    if source["kind"] == "tencent":
        fields = ("id", "customUrl", "title", "desc", "displayPublishTime")
        rows = [{k: p.get(k) for k in fields} for p in data["data"]["list"][:3]]
        return json.dumps({"data": {"list": [r | {"desc": (r["desc"] or "")[:WORDS]} for r in rows]}})
    fields = ("id", "pipeline_tag", "createdAt")
    return json.dumps(
        [
            {k: m.get(k) for k in fields}
            | {"tags": [t for t in m.get("tags", []) if t.startswith("license:")]}
            for m in data[:3]
        ]
    )


SMALL = {
    "feed": small_feed,
    "links": small_links,
    "changelog": small_changelog,
    "huggingface": small_json,
    "papers": small_json,
    "hackernews": small_json,
    "tencent": small_json,
}


def shown(items: list) -> list[list[str]]:
    return [[i.published, i.title, i.url] for i in items]


async def save_one(fetcher: Fetcher, source: dict, now: datetime) -> str:
    try:
        page = await open_source(fetcher, source, now - timedelta(days=1))
        every = read(source, page, now)
    except (Blocked, FetchFailed, ValueError, KeyError) as problem:
        return f"no copy: {problem}"
    return keep(source, page, every, now)


def keep(source: dict, page: Page, every: list, now: datetime) -> str:
    if not every:
        return "no copy: nothing on the page today"
    for count in (3, 2, 5, 8):
        items = every[:count]
        body = SMALL[source["kind"]](source, page, items, now)
        body = LONG_ID.sub("an-id", EMAIL.sub("name@example.com", body))
        small = Page(page.url, 200, {"content-type": page.headers.get("content-type", "")}, body.encode())
        again = read(source, small, now)[: len(items)]
        if shown(again) == shown(items) and len(body) < 40_000:
            sample = {"source": source["id"], "url": LONG_ID.sub("an-id", page.url), "type": page.headers.get("content-type", ""),
                      "read_at": iso(now), "items": shown(items), "body": body}  # fmt: skip
            SAMPLES.mkdir(parents=True, exist_ok=True)
            text = json.dumps(sample, ensure_ascii=False, indent=1) + "\n"
            (SAMPLES / f"{source['id']}.json").write_text(text, encoding="utf-8", newline="\n")
            return f"saved {len(items)} items, {len(text):,} letters"
    return (
        f"no copy: the small one reads differently\n   full  {shown(items)[:3]}\n   small {shown(again)[:3]}"
    )


async def main() -> None:
    options = argparse.ArgumentParser()
    options.add_argument("ids", nargs="*")
    chosen = options.parse_args().ids
    listed = config("sources")
    sources = [s for s in listed["sources"] + listed["check_sources"] if not chosen or s["id"] in chosen]
    now = datetime.now(UTC).replace(microsecond=0)
    fetcher = Fetcher()
    results = await asyncio.gather(*(save_one(fetcher, s, now) for s in sources))
    await fetcher.close()
    for source, result in zip(sources, results, strict=True):
        print(f"{source['id']} ({source['kind']}): {result}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    asyncio.run(main())
