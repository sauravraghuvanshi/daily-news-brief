"""Test every source with the same code the app uses, and print a table.

python scripts/test_sources.py              all sources
python scripts/test_sources.py qwen kimi    only these
python scripts/test_sources.py --reads      the sources of Weekly reads instead
python scripts/test_sources.py --show 5     print the newest items too
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.news.dates import iso
from app.news.sources import open_source, read
from app.security.fetch_guard import Blocked, Fetcher, FetchFailed
from app.settings import config


async def try_one(fetcher: Fetcher, source: dict, now: datetime) -> dict:
    result = {"id": source["id"], "kind": source["kind"], "url": source["url"], "items": []}
    try:
        page = await open_source(fetcher, source, now - timedelta(days=1))
        items = read(source, page, now)
        items.sort(key=lambda i: i.published, reverse=True)
        week = iso(now - timedelta(days=7))
        dated = [i for i in items if i.published]
        result |= {
            "items": items,
            "newest": dated[0].published[:10] if dated else "no dates",
            "week": sum(i.published >= week for i in dated),
            "result": "opened",
        }
    except (Blocked, FetchFailed, ValueError, KeyError) as problem:
        result |= {"newest": "", "week": 0, "result": f"failed: {problem}"}
    except Exception as problem:  # a broken reader is a result worth seeing
        result |= {"newest": "", "week": 0, "result": f"broke: {type(problem).__name__}: {problem}"}
    return result


async def main() -> None:
    options = argparse.ArgumentParser()
    options.add_argument("ids", nargs="*")
    options.add_argument("--show", type=int, default=0)
    options.add_argument("--reads", action="store_true")
    args = options.parse_args()
    listed = config("sources")
    sources = listed["sources"] + listed["check_sources"]
    if args.reads:
        groups = config("reads")["groups"]
        sources = [{**s, "layer": "official"} for g in groups for s in g["sources"] if s["kind"] != "page"]
    if args.ids:
        sources = [s for s in sources if s["id"] in args.ids]
    now = datetime.now(UTC)
    fetcher = Fetcher()
    results = await asyncio.gather(*(try_one(fetcher, s, now) for s in sources))
    await fetcher.close()
    print("| Source | Kind | Result | Items | Newest | Last 7 days |")
    print("|---|---|---|---|---|---|")
    for r in results:
        print(
            f"| {r['id']} | {r['kind']} | {r['result']} | {len(r['items'])} | {r['newest']} | {r['week']} |"
        )
        for item in r["items"][: args.show]:
            print(f"|   | | {item.published[:16] or '?'} {item.title[:90]} {item.url[:90]} | | | |")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    asyncio.run(main())
