"""The private podcast feed, as podcast apps expect it."""

from __future__ import annotations

from datetime import datetime, timedelta
from email.utils import format_datetime
from typing import Any
from xml.sax.saxutils import escape, quoteattr

from ..news.dates import parse_stamp

EPISODES = 30
READS = 20  # podcasts of weekly reads, beside the episodes of the brief


def _notes(edition: dict[str, Any]) -> str:
    """Show notes: every story with its first source."""
    rows = []
    for story in edition["stories"]:
        source = story["sources"][0]
        link = f"<a href={quoteattr(source['url'])}>{escape(source['publisher'])}</a>"
        rows.append(f"<li>{escape(story['headline'])}. {link}</li>")
    notes = f"<p>{escape(edition['status']['text'])}</p><ol>{''.join(rows)}</ol>"
    if calls := edition.get("calls"):
        views = [
            f"<li>{escape(c['said'])} <a href={quoteattr(c['url'])}>{escape(c['publisher'])}</a></li>"
            for c in calls
        ]
        notes += (
            f"<p>Stocks to watch. These are the analysts' own views, not advice.</p><ul>{''.join(views)}</ul>"
        )
    return notes


def _read_notes(read: dict[str, Any]) -> str:
    by = f" by {escape(read['by'])}" if read["by"] else ""
    link = f"<a href={quoteattr(read['url'])}>{escape(read['title'])}</a>"
    return f"<p>{escape(read['summary'])}</p><p>{link}{by}, {escape(read['publisher'])}</p>"


def _item(
    title: str, guid: str, when: datetime, notes: str, link: str, audio: dict[str, Any], language: str
) -> str:
    return f"""  <item>
    <title>{escape(title)}</title>
    <guid isPermaLink="false">daily-news-brief-{guid}</guid>
    <pubDate>{format_datetime(when, usegmt=True)}</pubDate>
    <description><![CDATA[{notes.replace("]]>", "]]&gt;")}]]></description>
    <enclosure url={quoteattr(link + ".mp3")} length="{audio["bytes"]}" type="audio/mpeg"/>
    <itunes:duration>{_clock(audio["seconds"])}</itunes:duration>
    <itunes:explicit>false</itunes:explicit>
    <podcast:chapters url={quoteattr(link + ".json")} type="application/json+chapters"/>
    <podcast:transcript url={quoteattr(link + ".vtt")} type="text/vtt" language="{language}"/>
  </item>"""


def _clock(seconds: float) -> str:
    whole = round(seconds)
    return f"{whole // 60}:{whole % 60:02d}"


def feed(
    base: str,
    name: str,
    editions: list[dict[str, Any]],
    language: str,
    reads: list[dict[str, Any]] | None = None,
) -> str:
    """`base` is the secret link without its last part. Every address in the feed starts with it."""
    items = []
    for edition in editions[:EPISODES]:
        audio = edition["audio"]
        when = parse_stamp(audio["ready_at"])
        day = parse_stamp(edition["date"])
        if when is None or day is None:
            continue
        # Podcast apps sort by this. An edition built late still belongs to its own day.
        when = min(when, day + timedelta(hours=23, minutes=59))
        kind = "Weekly review" if edition["kind"] == "weekly" else f"{day:%A}, {day.day} {day:%B}"
        title = f"{kind}: {edition['stories'][0]['headline']}"
        items.append(
            _item(title, edition["id"], when, _notes(edition), f"{base}/{edition['id']}", audio, language)
        )
    for made in (reads or [])[:READS]:
        when, own = parse_stamp(made["ready_at"]), f"read-{made['id']}"
        if when:
            title = f"Read: {made['read']['title']}"
            items.append(_item(title, own, when, _read_notes(made["read"]), f"{base}/{own}", made, language))
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd" xmlns:podcast="https://podcastindex.org/namespace/1.0" xmlns:atom="http://www.w3.org/2005/Atom">
<channel>
  <title>Daily News Brief</title>
  <link>{escape(base.rsplit("/podcast/", 1)[0])}</link>
  <atom:link href={quoteattr(base + "/feed.xml")} rel="self" type="application/rss+xml"/>
  <description>{escape(name)}'s private news brief. About ten checked stories, and then it ends.</description>
  <language>{language}</language>
  <itunes:author>Daily News Brief</itunes:author>
  <itunes:image href={quoteattr(base + "/cover.png")}/>
  <itunes:category text="News"><itunes:category text="Daily News"/></itunes:category>
  <itunes:explicit>false</itunes:explicit>
  <itunes:block>Yes</itunes:block>
  <podcast:locked>yes</podcast:locked>
{chr(10).join(items)}
</channel>
</rss>
"""
