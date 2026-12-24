"""How the markets closed, and what named analysts said about shares."""

import asyncio
from datetime import UTC, date, datetime, timedelta

import pytest

from app import store
from app.agents.client import ModelFailed
from app.audio import script, voice
from app.audio.feed import feed
from app.jobs.run_edition import Run
from app.news import clean, markets
from app.news.collect import Collector
from app.news.dates import iso
from app.news.score import Taste
from app.news.sources import read
from app.news.write import Newsroom
from app.profile import topic
from app.security.fetch_guard import Page
from app.settings import config
from app.store import library
from app.store.models import Item
from tests.conftest import an_edition, fetcher

INDIA, US = config("markets")["exchanges"]
MORNING = datetime(2026, 12, 24, 23, 30, tzinfo=UTC)  # 5:00 am on Friday 25 December in India
CLOSE = (
    "The Sensex closed at 82,179.20 on Thursday, down 786.13 points, or 0.95%. The Nifty 50 ended at 25,280.40, "
    "down 245.60 points, or 0.96%. IT and consumer shares led the fall. " * 3
)
VIEW = (
    "Example Securities raised its target price for Example Motors to Rs 2,050 from Rs 1,900 on Thursday and kept its "
    "buy rating. The share closed at Rs 1,640. The broker expects the new electric model to lift sales next year. "
    * 3
)


def item(number, title, text="", when=None, source="wire", publisher="Example Wire"):
    stamp = iso(when or MORNING - timedelta(hours=13))
    return Item(source, publisher, "reporting", f"https://news{number}.example/{number}", title, text, stamp,
                topic="markets", owner=f"{publisher} {number}")  # fmt: skip


def page(text):
    return f"<html><body><article><h1>News</h1><p>{text}</p></article></body></html>"


def call(**changes):
    return {
        "stock": "Example Motors", "place": "India", "large": True, "side": "buy", "by": "Example Securities",
        "said": "Example Securities rates Example Motors a buy, with a target of ₹2,050 against a price of ₹1,640.",
        "why": "It expects the new electric model to lift sales next year.", "said_on": "2026-12-24", **changes,
    }  # fmt: skip


@pytest.fixture
def room(profile, ai):
    follow = ["Sensex", "Nifty", "S&P 500"]
    profile["topics"].append({"id": "markets", "name": "Markets", "stories": [1, 3], "follow": follow})

    def make(pages=None):
        taste = Taste([], {}, profile, MORNING)
        return Newsroom(ai, fetcher(pages or {}), profile, taste, MORNING - timedelta(days=1), MORNING)

    return make


# --- The close ------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("exchange", "until", "day"),
    [
        (INDIA, MORNING, date(2026, 12, 24)),
        (US, MORNING, date(2026, 12, 24)),
        (INDIA, datetime(2027, 1, 3, 23, 30, tzinfo=UTC), date(2027, 1, 1)),  # Monday looks back to Friday
        (
            US,
            datetime(2027, 7, 5, 23, 30, tzinfo=UTC),
            date(2027, 7, 5),
        ),  # New York is an hour closer in summer
        (
            US,
            datetime(2026, 12, 24, 21, 20, tzinfo=UTC),
            date(2026, 12, 23),
        ),  # closed, but not reported on yet
    ],
)
def test_the_last_close_is_the_last_session_anyone_has_reported(exchange, until, day):
    assert markets.last_close(exchange, until).date() == day


def test_a_report_is_matched_to_its_own_market_and_session():
    close = markets.last_close(INDIA, MORNING)
    reports = [
        item(1, "Sensex slips in early trade", when=close - timedelta(hours=5)),
        item(2, "Nifty falls 1% as IT shares slide", when=close + timedelta(hours=2)),
        item(3, "Closing bell: Sensex ends 786 points lower", when=close + timedelta(hours=3)),
        item(4, "S&P 500 closes at a record", when=close + timedelta(hours=1)),
        item(5, "Nifty outlook for next year", when=close + timedelta(hours=1)),
        item(6, "Sensex today live updates: Sensex drops 786 points at close", when=close),
    ]
    found = [i.title[:12] for i in markets.on_the_close(reports, INDIA, close)]
    assert found == ["Closing bell", "Nifty falls ", "Sensex today"], "a live page comes last"


def test_a_close_keeps_only_the_figures_its_article_gives(room, ai):
    def index(name, level, change, source):
        return {"name": name, "level": level, "change": change, "source": source}

    ai.replies["market"] = {
        "indices": [
            index("Sensex", "82,179.20", "down 786.13 points, or 0.95%", "s1"),
            index("Nifty 50", "25,820.40", "down 0.96%", "s1"),
            index("Nifty 50", "25,280.40", "down 0.96%", "s2"),
            index("Nifty IT", "38,000", "down 2%", "s2"),
        ],
        "why": "Shares fell after Example Bank cut its forecast.",
        "why_source": "s1",
    }
    made = room({"https://news1.example/1": page(CLOSE), "https://news2.example/2": page(CLOSE)})
    reports = [item(n, "Closing bell: Sensex ends 786 points lower") for n in (1, 2)]
    found = asyncio.run(markets.closes(made, reports))[0]
    levels = [(i["name"], i["level"]) for i in found["indices"]]
    assert levels == [("Sensex", "82,179.20"), ("Nifty 50", "25,280.40")], "25,820.40 is in neither article"
    assert found["why"] == "", "neither article mentions Example Bank"
    assert found["as_of"] == "Close on Thursday, 24 December"
    assert [s["url"] for s in found["sources"]] == ["https://news1.example/1", "https://news2.example/2"]


# --- Views on shares --------------------------------------------------------------------------------


def views(room, ai, *found, follow=None, earlier=(), pages=None):
    ai.replies |= {"picks": {"picks": [0, 7, 0]}, "calls": {"calls": list(found)}}
    made = room(pages or {"https://news1.example/1": page(VIEW)})
    topic(made.profile, "markets")["follow"] += follow or []
    listed = [item(1, "Example Securities raises target price for Example Motors")]
    return asyncio.run(markets.calls(made, listed, list(earlier)))


def test_a_named_view_with_a_reason_is_reported_with_its_source(room, ai):
    found = views(room, ai, call())
    assert [(c["stock"], c["side"], c["by"]) for c in found] == [
        ("Example Motors", "buy", "Example Securities")
    ]
    assert (found[0]["publisher"], found[0]["url"]) == ("Example Wire", "https://news1.example/1")


@pytest.mark.parametrize(
    "wrong",
    [
        {"by": "Analysts", "said": "Analysts rate Example Motors a buy, with a target of ₹2,050."},
        {"by": "Other Bank", "said": "Other Bank rates Example Motors a buy, with a target of ₹2,050."},
        {"said": "Example Securities rates Example Motors a buy, with a target of ₹2,500."},
        {"said": "The broker rates Example Motors a buy, with a target of ₹2,050."},
        {"said": "Example Securities raised its target to ₹2,050 yesterday."},
        {"stock": "Example Steel"},
        {"why": "", "said": "Example Securities keeps its buy rating on Example Motors."},
        {"said_on": "2026-12-10"},
        {"place": "other"},
    ],
    ids=[
        "nobody",
        "another broker",
        "number",
        "unclear",
        "yesterday",
        "company",
        "no reason or target",
        "old",
        "elsewhere",
    ],
)
def test_a_view_with_anything_missing_or_wrong_is_left_out(room, ai, wrong):
    assert views(room, ai, call(**wrong)) == []


def test_a_view_the_article_does_not_support_is_left_out(room, ai):
    ai.sure = lambda state, question: 0.2 if "recommends selling" in question else 0.97
    assert views(room, ai, call(side="sell")) == []


def test_a_small_company_counts_only_when_the_reader_names_it(room, ai):
    assert views(room, ai, call(large=False)) == []
    assert len(views(room, ai, call(large=False), follow=["Example Motors"])) == 1


def test_the_same_view_is_told_once(room, ai):
    told = {"stock": "Example Motors Ltd", "by": "Example Securities", "side": "buy"}
    assert views(room, ai, call(), earlier=[told]) == []
    assert len(views(room, ai, call(), earlier=[{**told, "side": "hold"}])) == 1, "a new rating is news"


def test_the_readers_own_shares_come_first_and_each_market_gets_room():
    def held(place, n, why="A reason."):
        return {"stock": f"{place} {n}", "place": place, "by": "A", "side": "buy", "why": why}

    found = [held(place, n) for place in ("India", "US") for n in range(6)]
    kept = [c["stock"] for c in markets.choose(found, ["US 5", "Nifty"], [])]
    assert kept == ["US 5", "India 0", "India 1", "India 2", "US 0", "US 1"]
    bare = [held("US", n, why="") for n in range(3)]
    kept = [c["stock"] for c in markets.choose([*bare, *found[8:]], [], [])]
    assert kept[:3] == ["US 2", "US 3", "US 4"], "a view with a reason beats a bare target price"


def test_a_target_price_without_a_reason_is_still_worth_telling(room, ai):
    found = views(room, ai, call(why=""))
    assert found[0]["why"] == "" and "₹2,050" in found[0]["said"]


def test_only_reports_about_shares_are_opened():
    listed = [
        item(1, "Three stocks to buy for intraday gains"),
        item(2, "Example Bank upgrades Example Chips to buy"),
        item(3, "Example City opens a park"),
        item(4, "Example Bank maintains Example Foods at Equal-Weight"),
        item(2, "Example Bank upgrades Example Chips to buy"),
    ]
    assert [i.title[13:21] for i in markets.about_shares(listed)] == ["upgrades", "maintain"]


# --- In the brief ------------------------------------------------------------------------------------

CLOSED = {
    "place": "India", "as_of": "Close on Thursday, 24 December", "why": "IT and consumer shares led the fall.",
    "indices": [{"name": "Sensex", "level": "82,179.20", "change": "down 786.13 points, or 0.95%"}],
    "sources": [{"publisher": "Example Wire", "url": "https://news1.example/1"}],
}  # fmt: skip
TOLD = {k: v for k, v in call().items() if k != "large"} | {
    "publisher": "Example Wire",
    "url": "https://news1.example/2",
}


def test_trouble_with_the_markets_never_stops_the_brief(profile, ai, monkeypatch):
    async def broken(*_):
        raise ModelFailed("no answer")

    monkeypatch.setattr(markets, "calls", broken)
    run = Run("daily", date(2026, 12, 25), profile, store.blobs(), store.tables(), fetcher({}), ai)
    assert asyncio.run(run._markets(run._newsroom())) == {"markets": [], "calls": []}


def test_last_weeks_views_are_remembered(profile, ai, monkeypatch):
    seen = []

    async def note(room, items, earlier):
        seen.extend(earlier)
        return []

    monkeypatch.setattr(markets, "calls", note)
    for day, stock in (("2026-12-10", "Old"), ("2026-12-23", "Recent")):
        library.publish(store.blobs(), store.tables(), an_edition(day, 1, calls=[{**TOLD, "stock": stock}]))
    run = Run("daily", date(2026, 12, 25), profile, store.blobs(), store.tables(), fetcher({}), ai)
    asyncio.run(run._markets(run._newsroom()))
    assert [c["stock"] for c in seen] == ["Recent"]


def spoken(part, speaker, text):
    return {"story": part, "speaker": speaker, "text": text, "claims": []}


OWN = spoken("markets", "host", "Those are the analysts' own views, not advice.")


def test_the_podcast_has_a_part_on_the_markets_before_the_close(profile, ai):
    edition = an_edition(stories=1, markets=[CLOSED], calls=[TOLD])
    first = edition["stories"][0]["id"]
    assert script.order_of(edition) == ["open", first, "markets", "close"]
    assert script.order_of(an_edition(stories=1)) == ["open", first, "close"]

    def said(text, last=OWN):
        lines = [spoken(p, "host", "Goodbye.") for p in ("open", first, "close")]
        lines += [spoken("markets", "guest", text), last]
        return asyncio.run(script.check_script(ai, script.tidy(lines, edition), edition, "Asha", 2000))

    right = "Example Securities has a target of two thousand and fifty rupees."
    assert said(right) == {}
    assert (
        "isn't in the approved story" in said("Example Securities has a target of three thousand rupees.")[2]
    )
    assert "not advice" in said(right, last=spoken("markets", "host", "And that's the markets."))[3]


def test_a_misread_figure_costs_one_share_and_not_the_whole_part(ai):
    lines = [
        spoken("open", "host", "Good morning, Asha."),
        spoken("markets", "host", "What does Example Securities think of Example Motors?"),
        spoken("markets", "guest", "Its target is one thousand and twenty rupees."),
        spoken("markets", "host", "And of Example Chips?"),
        spoken("markets", "guest", "Its target is sixteen hundred rupees."),
        OWN,
    ]
    hear = ai.transcribe

    async def misheard(mp3, seconds):
        return (await hear(mp3, seconds)).replace("one thousand and twenty", "eleven hundred and twenty")

    ai.transcribe = misheard
    parts, _, left_out = asyncio.run(voice.record(ai, lines, "hd-us"))
    kept = " ".join(x["text"] for p in parts if p.story == "markets" for x in p.lines)
    assert "Example Chips" in kept and "Example Motors" not in kept and kept.endswith("not advice.")
    assert left_out == []


def test_views_never_play_without_saying_whose_they_are(ai):
    async def lost(mp3, seconds):
        return "" if "own views" in ai._said else ai._said

    ai.transcribe = lost
    lines = [
        spoken("markets", "host", "What does Example Securities think of Example Motors?"),
        spoken("markets", "guest", "Its target is sixteen hundred rupees."),
        OWN,
    ]
    assert asyncio.run(voice.record_markets(ai, lines, voice.pair("hd-us"))) is None


def test_a_failed_markets_part_is_read_as_written_and_says_whose_views_they_are(profile, ai):
    ai.replies["scriptwriter"] = ModelFailed("no answer")
    edition = an_edition(stories=1, markets=[CLOSED], calls=[TOLD])
    lines = asyncio.run(script.write_script(ai, edition, profile, 185))
    spoken = " ".join(x["text"] for x in lines if x["story"] == "markets")
    assert "Sensex closed at 82,179.20" in spoken and TOLD["said"] in spoken
    assert spoken.endswith("Those are the analysts' own views, not advice from this brief.")


def test_a_question_about_shares_gets_what_the_brief_reported():
    editions = [an_edition("2026-12-26-weekly"), an_edition("2026-12-25", markets=[CLOSED], calls=[TOLD])]
    found = markets.for_question("Should I buy anything?", editions)
    assert found and "Buy, says Example Securities, 2026-12-24" in found["markets_and_analysts"]
    assert {s["url"] for s in found["sources"]} == {"https://news1.example/1", "https://news1.example/2"}
    assert markets.for_question("What about Example Motors?", editions)
    assert markets.for_question("Who found water on a planet?", editions) is None


def test_podcast_notes_carry_each_view_with_its_link():
    audio = {"ready_at": "2026-12-25T00:40:00Z", "seconds": 60, "bytes": 1000}
    notes = feed(
        "https://app.example/podcast/x",
        "Asha",
        [an_edition("2026-12-25", 1, calls=[TOLD], audio=audio)],
        "en",
    )
    assert TOLD["said"] in notes and 'href="https://news1.example/2"' in notes and "not advice" in notes


# --- Reading pages -----------------------------------------------------------------------------------


def test_what_a_page_keeps_for_subscribers_is_not_read():
    marked = (
        '{"isAccessibleForFree": false, "hasPart": {"@type": "WebPageElement",'
        ' "isAccessibleForFree": %s, "cssSelector": ".rest"}}'
    )
    free, paid = (
        "Example Bank named its new chief on Thursday. ",
        "Subscribers learn that the pay is secret. ",
    )

    def text(open_to_all, opening=12, rest=8):
        body = (
            f'<html><head><script type="application/ld+json">{marked % open_to_all}</script></head><body><article>'
            f'<h1>News</h1><p>{free * opening}</p><div class="more rest"><p>{paid * rest}</p></div></article></body></html>'
        )
        return clean.article(
            Page("https://news.example/a", 200, {"content-type": "text/html"}, body.encode())
        ).text

    assert "new chief" in text("false") and "secret" not in text("false")
    assert "secret" in text("true")
    with pytest.raises(ValueError, match="for subscribers"):
        text("false", opening=1, rest=40)


def test_letters_survive_a_page_that_names_its_encoding_only_in_the_reply():
    body = '<html><body><a href="/news/a-1">L’Oréal’s target price raised to €450 by Example Bank</a></body></html>'
    source = {"id": "x", "name": "X", "kind": "links", "layer": "reporting", "match": "^/news/"}
    reply = Page("https://news.example/", 200, {"content-type": "text/html; charset=utf-8"}, body.encode())
    assert read(source, reply, MORNING)[0].title == "L’Oréal’s target price raised to €450 by Example Bank"


def list_of(*rows):
    links = "".join(
        f'<li><a href="/news/{n}">{ago} ago Example Wire Example Bank rates Example {n} a buy</a></li>'
        for n, ago in rows
    )
    return f"<html><body><ul>{links}</ul></body></html>"


def test_what_scrolls_off_a_busy_list_is_kept_until_morning():
    source = {"id": "x", "name": "Example Wire", "kind": "links", "layer": "reporting", "topic": "markets", "often": True,
              "match": "^/news/", "url": "https://news.example/list"}  # fmt: skip
    now = datetime.now(UTC)
    for shown in (list_of((1, "2 hours"), (2, "50m")), list_of((3, "10 minutes"))):
        reader = Collector(fetcher({source["url"]: shown}), store.blobs(), store.tables())
        found = asyncio.run(reader.one(source, now - timedelta(days=1), now))
    assert [i.title for i in found] == [f"Example Bank rates Example {n} a buy" for n in (3, 2, 1)]
    assert all(i.published for i in found), "50m ago is a time too"
