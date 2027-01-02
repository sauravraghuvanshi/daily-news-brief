"""Weekly reads: what gets on a list, what is kept, and podcasts that are made only when asked for."""

import asyncio
import json
import re
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app import store
from app.audio import script
from app.jobs import reads as job
from app.jobs import scheduler
from app.settings import config
from app.store import library
from app.store import reads as shelf
from app.store.blobs import read_json
from app.store.models import without_tracking
from tests.conftest import fetcher

HEADERS = {"X-Requested-With": "daily-news-brief"}
NOW = datetime.now(UTC)
DAY = NOW.date()
ESSAY = (
    "Meera Rao, CTO of ExampleCloud, argues that a launch fails in its queues long before it fails in its model. In one bad week 400 customers "
    "arrived at once, and every retry made the wait longer. Her answer is to slow the work down on purpose. A second "
    "deployment cost less than one lost customer. The team practises a full queue once a month. "
)
GOOD = {
    "skip": "",
    "by": "Meera Rao, CTO of ExampleCloud",
    "summary": "Meera Rao argues that a launch fails in its queues long before it fails in its model. She describes one bad week, when 400 customers arrived at once and every retry made the wait longer. Her answer is to slow the work down on purpose.",
    "points": [
        "A second deployment cost less than one lost customer.",
        "The team practises a full queue once a month.",
        "Every retry made the wait longer.",
    ],
    "why": "Use her advice before you open a feature to everyone at once.",
}
SCRIPT = {
    "parts": [
        {
            "title": "What the launch taught",
            "lines": [
                {"speaker": "host", "text": "What does Meera Rao say went wrong?"},
                {
                    "speaker": "guest",
                    "text": "She argues that a launch fails in its queues before its model.",
                },
                {"speaker": "host", "text": "How bad did it get?"},
                {"speaker": "guest", "text": "Four hundred customers arrived at once in one bad week."},
            ],
        },
        {
            "title": "What to take from it",
            "lines": [
                {"speaker": "host", "text": "So what is her answer?"},
                {"speaker": "guest", "text": "Slow the work down on purpose, and practise a full queue."},
                {"speaker": "host", "text": "That's the piece, and the link is in the app."},
            ],
        },
    ]
}


def page(title: str, text: str = ESSAY * 8) -> str:
    return f"<html><head><title>{title}</title></head><body><article><h1>{title}</h1><p>{text}</p></article></body></html>"


def feed(site: str, *titles: str, days: int = 3) -> str:
    when = (NOW - timedelta(days=days)).strftime("%a, %d %b %Y %H:%M:%S GMT")
    items = "".join(
        f"<item><title>{t}</title><link>https://{site}/{t.lower().replace(' ', '-')}?utm_source=rss</link><pubDate>{when}</pubDate><description>About {t}.</description></item>"
        for t in titles
    )
    return f'<?xml version="1.0"?><rss version="2.0"><channel><title>x</title>{items}</channel></rss>'


@pytest.fixture
def world(monkeypatch):
    """Two groups with one blog each. The first belongs to one person."""
    groups = [
        {"id": "leaders", "name": "Leaders", "places": 2, "wanted": "their own words", "search": ["chief executives"],
         "sources": [{"id": "rao", "name": "Meera's blog", "who": "Meera Rao, CTO of ExampleCloud", "kind": "feed", "url": "https://rao.example/feed"}]},
        {"id": "builders", "name": "Builders", "places": 2, "wanted": "how it was built",
         "sources": [{"id": "lab", "name": "ExampleLab", "kind": "feed", "url": "https://lab.example/feed"}]},
    ]  # fmt: skip
    monkeypatch.setitem(config("reads"), "groups", groups)
    pages = {
        "https://rao.example/feed": feed("rao.example", "Launch week", "On queues", "Third thoughts"),
        "https://lab.example/feed": feed("lab.example", "How we built it"),
    }
    for site, path in (("rao.example", "launch-week"), ("rao.example", "on-queues"), ("rao.example", "third-thoughts"), ("lab.example", "how-we-built-it")):  # fmt: skip
        pages[f"https://{site}/{path}?utm_source=rss"] = page(path.replace("-", " ").capitalize())
    return pages


@pytest.fixture
def editor(ai):
    ai.replies = {
        "reads-scout": {"links": []},
        "reads-picks": lambda message, _: {
            "picks": [{"n": n, "group": "", "part": ""} for n in range(message.count('"n":'))]
        },
        "reads-writer": lambda message, _: dict(GOOD),
        "reads-script": SCRIPT,
    }
    return ai


def find(profile, ai, pages, day=DAY):
    finder = job.Finder(profile, store.blobs(), store.tables(), fetcher(pages), ai)
    return asyncio.run(finder.run(day))


# --- Making a list ------------------------------------------------------------------------------------


def test_a_list_takes_from_each_group_and_not_too_much_from_one_site(profile, editor, world):
    found = find(profile, editor, world)
    assert [(r["group"], r["title"]) for r in found] == [
        ("leaders", "Launch week"), ("leaders", "On queues"), ("builders", "How we built it"),
    ]  # fmt: skip
    first = found[0]
    assert first["by"] == "Meera Rao, CTO of ExampleCloud" and first["publisher"] == "Meera's blog"
    assert first["url"] == "https://rao.example/launch-week" and first["minutes"] == 2
    assert first["id"].startswith(DAY.isoformat()) and shelf.index(store.blobs())["weeks"] == [
        DAY.isoformat()
    ]


def test_a_read_that_was_listed_once_never_comes_back(profile, editor, world):
    find(profile, editor, world)
    later = find(profile, editor, world, DAY + timedelta(days=7))
    assert [r["title"] for r in later] == ["Third thoughts"]


def test_a_read_stays_away_when_its_site_moves_to_new_addresses(profile, editor, world):
    """India's central bank got a new website on 1 January 2027, and every speech a new address."""
    find(profile, editor, world)
    moved = "How we built it - Keynote Address by Meera Rao"
    world["https://lab.example/feed"] = feed("new.lab.example", moved, "What we built next")
    for title in (moved, "What we built next"):
        world[f"https://new.lab.example/{title.lower().replace(' ', '-')}?utm_source=rss"] = page(title)
    later = find(profile, editor, world, DAY + timedelta(days=7))
    assert [r["title"] for r in later if r["group"] == "builders"] == ["What we built next"]


def test_an_old_piece_and_a_second_copy_are_left_out(profile, editor, world):
    world["https://rao.example/feed"] = feed("rao.example", "Launch week", days=60)
    world["https://lab.example/feed"] = feed("lab.example", "How we built it", "How we built it")
    assert [r["title"] for r in find(profile, editor, world)] == ["How we built it"]


@pytest.mark.parametrize(
    "text, why",
    [
        (ESSAY, "too short to teach much"),
        (ESSAY * 8 + "This post is for paid subscribers", "the rest is for people who pay"),
    ],
)
def test_a_piece_that_cannot_be_read_in_full_is_left_out(profile, editor, world, text, why):
    world["https://lab.example/how-we-built-it?utm_source=rss"] = page("How we built it", text)
    assert "How we built it" not in [r["title"] for r in find(profile, editor, world)], why


def test_only_a_pages_own_text_is_read_when_it_carries_other_pieces(profile, editor, world):
    """An episode's page folds its own transcript away, and shows the next episode's."""
    config("reads")["groups"][1]["sources"][0]["inside"] = "said"
    own, other = "The queue held for a day. " * 60, "The next guest talks about cricket. " * 300
    world["https://lab.example/how-we-built-it?utm_source=rss"] = (
        f"<html><head><title>How we built it</title></head><body><h1>How we built it</h1>"
        f'<div class="audio player"><div class="said"><p>{own}</p></div></div>'
        f'<article><h2>Up next</h2><div class="said next"><p>{other}</p></div></article></body></html>'
    )
    told = []
    editor.replies["reads-writer"] = lambda message, _: told.append(message) or dict(GOOD)
    find(profile, editor, world)
    built = next(message for message in told if "ExampleLab" in message)
    assert "The queue held for a day." in built and "cricket" not in built


@pytest.mark.parametrize(
    "change",
    [
        {"summary": GOOD["summary"].replace("400", "900")},
        {"by": "Someone Else"},
        {"points": ["Rao's team was praised by OtherCorp.", *GOOD["points"][:2]]},
        {"why": "You should buy ExampleCloud shares."},
        {"skip": "an advert"},
    ],
)
def test_a_summary_that_says_more_than_the_piece_never_appears(profile, editor, world, change):
    editor.replies["reads-writer"] = GOOD | change
    assert find(profile, editor, world) == [] and shelf.index(store.blobs())["weeks"] == []


def test_when_a_piece_cannot_be_read_the_next_best_takes_its_place(profile, editor, world):
    for group in config("reads")["groups"]:
        group["places"] = 1
    world["https://rao.example/launch-week?utm_source=rss"] = (403, "no")
    assert [r["title"] for r in find(profile, editor, world)] == ["On queues", "How we built it"]


@pytest.fixture
def digest(editor, world):
    """A site that always gets a place. It publishes every day, and the picks never include it."""
    titles = [f"Digest number {n}" for n in range(1, 9)]
    builders = config("reads")["groups"][1]
    builders["sources"].append({"id": "digest", "name": "ExampleDigest", "always": True, "kind": "feed", "url": "https://digest.example/feed"})  # fmt: skip
    world["https://digest.example/feed"] = feed("digest.example", *titles)
    for title in titles:
        world[f"https://digest.example/{title.lower().replace(' ', '-')}?utm_source=rss"] = page(title)
    seen = []

    def picks(message, _):
        seen[:] = [json.loads(row) for row in re.findall(r'\{"n":[^{}]*\}', message)]
        chosen = [p for p in seen if p["publisher"] != "ExampleDigest"]
        return {"picks": [{"n": p["n"], "group": p["group"], "part": ""} for p in chosen]}

    editor.replies["reads-picks"] = picks
    return SimpleNamespace(source=builders["sources"][-1], seen=seen)


def test_a_site_that_always_gets_a_place_gets_one_whatever_is_picked(profile, editor, world, digest):
    found = find(profile, editor, world)
    assert [r["publisher"] for r in found] == ["Meera's blog", "Meera's blog", "ExampleDigest", "ExampleLab"]
    assert {p.get("asked", "") for p in digest.seen} == {"", "ExampleDigest"}


def test_its_next_piece_gets_the_place_when_the_first_cannot_be_read(profile, editor, world, digest):
    world["https://digest.example/digest-number-1?utm_source=rss"] = (403, "no")
    assert "Digest number 2" in [r["title"] for r in find(profile, editor, world)]


def test_more_of_a_busy_site_can_be_looked_at(profile, editor, world, digest):
    def pieces():
        finder = job.Finder(profile, store.blobs(), store.tables(), fetcher(world), editor)
        return [p.title for p in asyncio.run(finder.collect()) if p.publisher == "ExampleDigest"]

    assert len(pieces()) == config("reads")["look_at"] < 8
    digest.source["look_at"] = 20
    assert len(pieces()) == 8


def test_more_pieces_without_a_day_can_be_opened(profile, editor, world):
    """An index can hold a dozen links with no day beside them. Only the pages know when they were written."""
    day = f'<head><meta property="article:published_time" content="{NOW - timedelta(days=3):%Y-%m-%d}">'
    essays = {f"essay-number-{n}": f"What essay number {n} says about long queues" for n in range(1, 7)}
    links = "".join(f'<li><a href="/{path}">{title}</a></li>' for path, title in essays.items())
    world["https://essays.example/all"] = f"<html><body><main><ul>{links}</ul></main></body></html>"
    for path, title in essays.items():
        world[f"https://essays.example/{path}"] = page(title).replace("<head>", day)
    source = {"id": "essays", "name": "Essays", "kind": "links", "match": "^/essay.+", "url": "https://essays.example/all"}  # fmt: skip
    config("reads")["groups"][1]["sources"] = [source]

    def pieces():
        finder = job.Finder(profile, store.blobs(), store.tables(), fetcher(world), editor)
        return [p.title for p in asyncio.run(finder.collect()) if p.publisher == "Essays"]

    assert len(pieces()) == job.UNDATED
    source["look_at"] = 6
    assert len(pieces()) == 6


def test_a_piece_goes_in_the_group_it_fits_best(profile, editor, world):
    wanted = ((0, "Builders"), (1, "Leaders"), (1, "Builders"), (99, "Leaders"))
    editor.replies["reads-picks"] = {"picks": [{"n": n, "group": g, "part": ""} for n, g in wanted]}
    assert [(r["group"], r["title"]) for r in find(profile, editor, world)] == [
        ("leaders", "On queues"), ("builders", "Launch week"),
    ]  # fmt: skip


@pytest.fixture
def pick(editor, digest):
    """Choose what gets picked for the second group, best first. The group asks for two subjects."""
    digest.source["always"] = False
    config("reads")["groups"][1]["parts"] = {"india": "India's market", "memory": "memory chips"}

    def choose(*best_first):
        def picks(message, _):
            rows = {p["title"]: p["n"] for p in map(json.loads, re.findall(r'\{"n":[^{}]*\}', message))}
            return {"picks": [{"n": rows[t], "group": "Builders", "part": part} for t, part in best_first]}

        editor.replies["reads-picks"] = picks

    return choose


def test_each_part_of_a_group_keeps_its_own_place(profile, editor, world, pick):
    """When the first piece on a subject can't be opened, the next on that subject takes over."""
    pick(
        ("Digest number 1", "india"),
        ("Launch week", "memory"),
        ("How we built it", "memory"),
        ("On queues", "india"),
    )
    world["https://digest.example/digest-number-1?utm_source=rss"] = (403, "no")
    built = {r["title"]: r["subject"] for r in find(profile, editor, world)[:2]}
    assert built == {"Launch week": "memory", "On queues": "india"}


def test_a_second_run_takes_the_subject_the_list_lacks(profile, editor, world, pick):
    config("reads")["groups"][0]["places"] = 0
    pick(("Digest number 1", "india"))
    assert [r["subject"] for r in find(profile, editor, world)] == ["india"]
    pick(("Digest number 2", "india"), ("How we built it", "memory"))
    assert [r["title"] for r in find(profile, editor, world)] == ["How we built it"]


def test_a_second_piece_waits_until_every_other_site_has_had_one(profile, editor, world, pick):
    pick(("Launch week", ""), ("On queues", ""), ("How we built it", ""))
    found = [r["title"] for r in find(profile, editor, world)]
    assert found == ["Launch week", "How we built it", "On queues"]


def test_running_again_only_fills_the_places_that_are_empty(profile, editor, world, digest):
    feed_page, world["https://digest.example/feed"] = world["https://digest.example/feed"], (503, "busy")
    first = find(profile, editor, world)
    assert [r["title"] for r in first] == ["Launch week", "On queues", "How we built it"]

    world["https://digest.example/feed"] = feed_page
    added = find(profile, editor, world)
    assert [r["title"] for r in added] == ["Digest number 1"]
    assert shelf.week(store.blobs(), DAY.isoformat()) == [*first, *added]

    calls = len(editor.calls)
    assert find(profile, editor, world) == [] and len(editor.calls) == calls


def test_a_card_that_is_all_link_gets_the_title_of_its_page(profile, editor, world):
    lab = config("reads")["groups"][1]["sources"][0]
    lab |= {"kind": "links", "match": "^/how-.+", "url": "https://lab.example/news"}
    when = f"{NOW - timedelta(days=3):%d %B %Y}"
    world["https://lab.example/news"] = (
        f'<html><body><a href="/how-we-built-it">3/7 {when} How we built it A story of queues and retries</a></body></html>'
    )
    world["https://lab.example/how-we-built-it"] = page("How we built it")
    assert "How we built it" in [r["title"] for r in find(profile, editor, world)]


def in_full(world, site, title, text=ESSAY * 8):
    """Make a site's feed carry the whole article, while its page keeps programs out."""
    address = f"https://{site}/{title.lower().replace(' ', '-')}?utm_source=rss"
    world[f"https://{site}/feed"] = feed(site, title).replace(f"About {title}.", text)
    world[address] = world[address.split("?")[0]] = (403, "Just a moment...")


def test_a_closed_page_is_read_from_its_own_feed(profile, editor, world):
    in_full(world, "lab.example", "How we built it")
    found = next(r for r in find(profile, editor, world) if r["title"] == "How we built it")
    made = narrate(profile, editor, world, found)
    assert found["minutes"] == 2 and made["state"] == "ready"


@pytest.mark.parametrize(
    "end", ["Continue reading on Medium »", "Read more", "This post is for paid subscribers"]
)
def test_the_opening_of_an_article_in_a_feed_is_not_enough(profile, editor, world, end):
    in_full(world, "lab.example", "How we built it", ESSAY * 8 + end)
    assert "How we built it" not in [r["title"] for r in find(profile, editor, world)]


def test_a_source_that_fails_costs_only_its_own_reads(profile, editor, world):
    world["https://rao.example/feed"] = (503, "busy")
    assert [r["title"] for r in find(profile, editor, world)] == ["How we built it"]


def test_only_ten_sites_are_asked_at_once(profile, editor, monkeypatch):
    """Asking them all together starved the small server, and 21 good sites timed out."""
    asking = most = 0

    async def newest(*_):
        nonlocal asking, most
        asking += 1
        most = max(most, asking)
        await asyncio.sleep(0)
        asking -= 1
        return []

    monkeypatch.setattr(job.Finder, "_newest", newest)
    asyncio.run(job.Finder(profile, store.blobs(), store.tables(), fetcher({}), editor).collect())
    assert most == 10


def test_a_search_never_brings_a_social_post_or_a_copied_page(profile, editor, world):
    link = {"title": "A long talk with a chief executive", "publisher": "x", "by": "Meera Rao", "published": f"{DAY}", "what": "."}  # fmt: skip
    addresses = (
        "https://www.linkedin.com/posts/1",
        "https://podscripts.co/a-talk",
        "https://paper.example/talk",
    )
    editor.replies["reads-scout"] = {"links": [{**link, "url": u, "title": f"{link['title']} {n}"} for n, u in enumerate(addresses)]}  # fmt: skip
    finder = job.Finder(profile, store.blobs(), store.tables(), fetcher(world), editor)
    assert [p.url for p in asyncio.run(finder.search([]))] == ["https://paper.example/talk"]


def test_dates_titles_and_links_are_tidied():
    now = datetime(2027, 1, 2, tzinfo=UTC)
    assert job.month_in("december 2026 A year in six stories") == "2026-12"
    assert job.latest("2026-12", now) == datetime(2026, 12, 31, tzinfo=UTC)
    assert job.latest("2027-01", now) == now
    speech = "India's Debt Markets: Shaping the Next Chapter - Address by Shri A B, Deputy Governor"
    assert job.short_title(speech) == "India's Debt Markets: Shaping the Next Chapter"
    assert (
        job.short_title("Address - 12th meeting of the committee")
        == "Address - 12th meeting of the committee"
    )
    assert (
        job.short_title("Smart Talk | Profits may grow 15% in 2027: Asha Nair")
        == "Profits may grow 15% in 2027: Asha Nair"
    )
    assert job.short_title("3/7 AI chip crunch pushes prices up") == "AI chip crunch pushes prices up"
    assert job.short_title("24/7 Support Is Over") == "24/7 Support Is Over"
    assert without_tracking("https://a.example/p?id=7&utm_source=rss#two") == "https://a.example/p?id=7#two"
    assert without_tracking("https://a.example/p?plain") == "https://a.example/p?plain"


def test_the_shipped_list_is_complete():
    rules = config("reads")
    ids = [s["id"] for g in rules["groups"] for s in g["sources"]]
    assert len(ids) == len(set(ids)) and rules["day"] in scheduler.DAYS
    for group in rules["groups"]:
        assert group["name"] and group["wanted"] and group["places"] and len(group["sources"]) >= 10
        assert all(s["kind"] == "page" or s["kind"] == "feed" or s["match"] for s in group["sources"])
        assert len(group.get("parts", {})) <= group["places"], "each subject needs a place"


# --- Podcasts -----------------------------------------------------------------------------------------


@pytest.fixture
def listed(profile, editor, world):
    return find(profile, editor, world)


def narrate(profile, ai, pages, read):
    asyncio.run(job.Narrator(profile, store.blobs(), store.tables(), fetcher(pages), ai).run(read))
    return shelf.podcast(store.tables(), read["id"])


def test_a_podcast_has_sound_chapters_and_a_transcript(profile, editor, world, listed):
    pages = {k.replace("?utm_source=rss", ""): v for k, v in world.items()}
    made = narrate(profile, editor, pages, listed[0])
    assert made["state"] == "ready" and made["seconds"] > 5
    assert [c["title"] for c in made["chapters"]] == ["What the launch taught", "What to take from it"]
    assert made["lines"][0]["text"] == "What does Meera Rao say went wrong?"
    folder = shelf.folder(listed[0]["id"])
    assert store.blobs().read(f"{folder}/audio.mp3")[:3] == b"ID3"
    assert store.blobs().read(f"{folder}/transcript.vtt").startswith(b"WEBVTT")


def test_a_line_the_piece_does_not_support_is_cut_with_its_question(profile, editor, world, listed):
    wrong = {**SCRIPT["parts"][0], "lines": [dict(x) for x in SCRIPT["parts"][0]["lines"]]}
    wrong["lines"][3]["text"] = "Nine hundred customers arrived at once in one bad week."
    editor.replies["reads-script"] = {"parts": [wrong, SCRIPT["parts"][1]]}
    pages = {k.replace("?utm_source=rss", ""): v for k, v in world.items()}
    said = [line["text"] for line in narrate(profile, editor, pages, listed[0])["lines"]]
    assert "How bad did it get?" not in said and not any("hundred" in text for text in said)
    assert editor.calls.count("reads-script") == job.TRIES


def test_a_failure_is_told_in_plain_words(profile, editor, listed, monkeypatch):
    monkeypatch.setattr(job, "Foundry", lambda usage: editor)
    monkeypatch.setattr(job, "Fetcher", lambda: fetcher({}))
    asyncio.run(job.make_podcast(listed[0]["id"]))
    made = shelf.podcast(store.tables(), listed[0]["id"])
    assert made["state"] == "failed" and made["problem"].startswith("This one can't become a podcast")


# --- The API ------------------------------------------------------------------------------------------


@pytest.fixture
def client():
    from app.main import app

    with TestClient(app, headers=HEADERS) as opened:
        yield opened


@pytest.fixture
def clock(client, monkeypatch):
    """The clock, noting what it was asked to make instead of making it."""
    from app.main import app

    asked = []
    monkeypatch.setattr(app.state.clock, "start_reads", lambda read_id="": (asked.append(read_id), app.state.clock.reads.add(read_id)))  # fmt: skip
    return SimpleNamespace(asked=asked, reads=app.state.clock.reads)


def test_a_liked_read_outlives_its_list(client, listed):
    wanted, other = listed[0]["id"], listed[1]["id"]
    assert client.post(f"/api/reads/{wanted}/like").status_code == 200
    shown = client.get("/api/reads").json()
    assert [r["liked"] for r in shown["reads"]] == [True, False, False]

    for read in (wanted, other):
        shelf.set_podcast(store.tables(), read, state="ready", ready_at="2026-12-30T08:00:00Z", seconds=9)
        store.blobs().write(f"{shelf.folder(read)}/audio.mp3", b"ID3 sound")
    shelf.forget_old(store.blobs(), store.tables(), DAY + timedelta(days=366))
    assert client.get("/api/reads").json()["weeks"] == []
    kept = client.get("/api/reads?liked=true").json()
    assert [r["id"] for r in kept["reads"]] == [wanted] and kept["reads"][0]["points"] == GOOD["points"]
    assert client.get(f"/api/reads/{wanted}/audio.mp3").content == b"ID3 sound"
    assert client.get(f"/api/reads/{other}/audio.mp3").status_code == 404
    assert store.blobs().list(shelf.folder(other)) == []

    client.delete(f"/api/reads/{wanted}/like")
    assert client.get("/api/reads?liked=true").json()["total"] == 0


def test_a_new_list_never_replaces_an_older_one(client, listed):
    """Ten weeks on, the first list is still there, with its likes and podcasts."""
    client.post(f"/api/reads/{listed[0]['id']}/like")
    shelf.set_podcast(
        store.tables(), listed[1]["id"], state="ready", ready_at="2026-12-30T08:00:00Z", seconds=9
    )
    for week in range(1, 11):
        day = DAY + timedelta(days=7 * week)
        newer = {**listed[2], "id": shelf.read_id(day, f"https://x.example/{week}"), "title": f"Week {week}"}
        shelf.publish(store.blobs(), day, [newer])
        shelf.forget_old(store.blobs(), store.tables(), day)

    newest = client.get("/api/reads/weeks").json()
    assert (newest["total"], newest["pages"], len(newest["items"])) == (11, 2, 10)
    assert newest["items"][0]["titles"] == ["Week 10"]
    assert client.get("/api/reads/weeks?page=2").json()["items"] == [
        {"week": DAY.isoformat(), "titles": ["Launch week", "How we built it"], "reads": 3, "podcasts": 1, "liked": 1}
    ]  # fmt: skip
    assert [r["id"] for r in client.get(f"/api/reads?week={DAY}").json()["reads"]] == [
        r["id"] for r in listed
    ]


def test_a_podcast_starts_only_when_the_owner_asks_and_only_once(client, listed, clock):
    wanted = listed[0]["id"]
    assert [r["podcast"] for r in client.get("/api/reads").json()["reads"]] == [None, None, None]
    for _ in range(2):
        assert client.post(f"/api/reads/{wanted}/podcast").status_code == 200
    assert clock.asked == [wanted]
    assert client.get("/api/reads").json()["reads"][0]["podcast"]["state"] == "making"

    # After a restart nobody is making it, so the page must not wait for ever.
    clock.reads.clear()
    assert client.get("/api/reads").json()["reads"][0]["podcast"]["state"] == "failed"
    client.post(f"/api/reads/{wanted}/podcast")
    assert clock.asked == [wanted, wanted]


def test_the_spending_limit_stops_new_podcasts_with_a_reason(client, profile, listed, clock):
    from app.usage import Usage

    Usage(store.tables(), profile).add("earlier", profile["limits"]["usd_per_day"])
    reply = client.post(f"/api/reads/{listed[0]['id']}/podcast")
    assert reply.status_code == 429 and "off until tomorrow" in reply.json()["message"] and clock.asked == []


def test_the_first_list_can_be_asked_for(client, profile, clock):
    assert client.get("/api/reads").json()["reads"] == []
    assert client.post("/api/reads/find").status_code == 200
    assert client.post("/api/reads/find").status_code == 200
    assert clock.asked == [""] and client.get("/api/reads").json()["finding"] == "Getting started"


def test_the_page_never_misses_a_list_that_is_saved_as_it_looks(client, listed, monkeypatch):
    def ends_now(blobs):
        shelf.publish(blobs, DAY + timedelta(days=7), listed[:1])
        return ""

    monkeypatch.setattr(shelf, "finding", ends_now)
    shown = client.get("/api/reads").json()
    assert shown["finding"] == "" and shown["week"] == (DAY + timedelta(days=7)).isoformat()


def test_asking_again_fills_what_is_empty_and_is_refused_when_nothing_is(client, profile, listed, clock):
    today = datetime.now(scheduler.zone(profile)).date()
    shelf.publish(store.blobs(), today, listed)
    assert client.post("/api/reads/find").status_code == 200 and clock.asked == [""]
    shelf.set_finding(store.blobs(), "", "done")
    config("reads")["groups"][1]["places"] = 1
    assert client.post("/api/reads/find").status_code == 409 and clock.asked == [""]


@pytest.mark.parametrize("wrong", ["../profile", "2026-12-30", "2026-12-30-zzzzzzzz", "x" * 40])
def test_an_unknown_read_is_not_found(client, listed, wrong):
    assert client.post(f"/api/reads/{wrong}/like").status_code in (404, 405)


def test_podcasts_of_reads_join_the_private_feed(client, profile, editor, world, listed):
    from app.api.profile import podcast_url

    pages = {k.replace("?utm_source=rss", ""): v for k, v in world.items()}
    narrate(profile, editor, pages, listed[0])
    path = podcast_url().removeprefix("http://localhost:8000")
    text = client.get(path).text
    assert "<title>Read: Launch week</title>" in text and f"daily-news-brief-read-{listed[0]['id']}" in text
    sound = client.get(path.replace("feed.xml", f"read-{listed[0]['id']}.mp3"))
    assert sound.status_code == 200 and sound.content[:3] == b"ID3"
    assert client.get(path.replace("feed.xml", f"read-{listed[1]['id']}.mp3")).status_code == 404


def test_reads_leave_with_the_readers_data_and_are_deleted_with_it(client, listed):
    import io
    import zipfile

    client.post(f"/api/reads/{listed[0]['id']}/like")
    names = zipfile.ZipFile(io.BytesIO(client.get("/api/data").content)).namelist()
    assert "reads.json" in names and f"reads/{DAY}.json" in names
    client.delete("/api/data?confirm=delete everything")
    assert store.blobs().list("reads/") == [] and store.tables().rows("reads") == []


# --- The clock ----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "local, expected",
    [
        ("2027-01-02T04:29", []),  # a Saturday
        ("2027-01-02T04:31", ["at"]),
        ("2027-01-02T10:01", ["at", "again"]),
        ("2027-01-03T10:01", []),
    ],
)
def test_a_new_list_comes_once_a_week(profile, monkeypatch, local, expected):
    clock, started = scheduler.Scheduler(store.blobs(), store.tables()), []

    async def once(name, module):
        if module == "app.jobs.reads":
            started.append(name.rsplit("-", 1)[-1])

    async def nothing(*_):
        return None

    for name in ("_status", "_busy_lists", "_editions", "_daily"):
        monkeypatch.setattr(clock, name, nothing)
    monkeypatch.setattr(clock, "_once", once)
    when = datetime.fromisoformat(local).replace(tzinfo=scheduler.zone(profile)).astimezone(UTC)
    asyncio.run(clock.tick(when))
    assert started == expected


def test_podcasts_are_made_one_at_a_time(profile, monkeypatch):
    busy, most = 0, 0

    async def start(*command, cwd):
        async def wait():
            nonlocal busy, most
            busy += 1
            most = max(most, busy)
            await asyncio.sleep(0.01)
            busy -= 1

        return SimpleNamespace(pid=1, wait=wait)

    async def ask_for_three():
        clock = scheduler.Scheduler(store.blobs(), store.tables())
        for read_id in ("a", "b", "c"):
            clock.start_reads(read_id)
        assert clock.reads == {"a", "b", "c"}
        await asyncio.gather(*clock._tasks)
        return clock.reads

    monkeypatch.setattr(asyncio, "create_subprocess_exec", start)
    assert asyncio.run(ask_for_three()) == set() and most == 1


def test_a_read_never_counts_as_an_edition(profile, listed):
    assert library.index(store.blobs()) == []
    assert read_json(store.blobs(), "editions/index.json") is None
    assert script.MOST_WORDS == 40 and isinstance(date.fromisoformat(listed[0]["id"][:10]), date)
