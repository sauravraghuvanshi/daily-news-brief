"""Whole runs, status, alerts and the API: what the app does when things go right and wrong.

The drills follow the failure table in docs/architecture.md, one test for each row.
"""

import asyncio
import base64
import json
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app import store
from app.agents.client import ModelFailed
from app.api.ask import named_by_number
from app.jobs import run_edition, scheduler, status_check, weekly
from app.jobs.run_edition import Run
from app.jobs.status_check import StatusDesk
from app.news.dates import iso
from app.profile import save
from app.store import library
from app.store.blobs import read_json
from tests.conftest import FakeAI, an_edition, fetcher

DAY = date(2027, 1, 4)
UNTIL = datetime(2027, 1, 4, 1, 0, tzinfo=UTC)
HEADERS = {"X-Requested-With": "daily-news-brief"}


# --- A small world with three sources ---------------------------------------------------------------


def rss(number: int, title: str, text: str) -> str:
    return (
        '<?xml version="1.0"?><rss version="2.0"><channel><title>x</title><item>'
        f"<title>{title}</title><link>https://site{number}.example/story</link>"
        f"<pubDate>Sun, 03 Jan 2027 08:00:00 GMT</pubDate><description>{text}</description></item></channel></rss>"
    )


TEXTS = {
    1: ("ExampleLab releases Example-1", "ExampleLab released Example-1 on 3 January. The coding model has open weights and costs $1 per million tokens in and $4 out. " * 4),
    2: ("CloudCo raises storage prices", "CloudCo raised storage prices by 12 percent on 3 January. The change starts on 1 February for every customer. " * 4),
    3: ("Agency finds water on a distant planet", "SpaceAgency found water vapour on a planet 40 light years away on 3 January. The telescope watched it for 30 hours. " * 4),
}  # fmt: skip


def world() -> dict:
    pages = {}
    for number, (title, text) in TEXTS.items():
        pages[f"https://site{number}.example/feed"] = rss(number, title, text)
        pages[f"https://site{number}.example/story"] = (
            f"<html><body><article><h1>{title}</h1><p>{text}</p></article></body></html>"
        )
    return pages


@pytest.fixture
def sources(profile, monkeypatch):
    listed = [
        {
            "id": f"site{n}",
            "name": f"Site {n}",
            "kind": "feed",
            "layer": "official" if n < 3 else "reporting",
            "topic": t,
            "url": f"https://site{n}.example/feed",
        }
        for n, t in ((1, "ai-labs"), (2, "cloud"), (3, "different"))
    ]

    async def no_wait(_):
        return None

    monkeypatch.setattr("app.news.collect.active_sources", lambda _: listed)
    monkeypatch.setattr(asyncio, "sleep", no_wait)  # a scheduled run waits for its cut-off
    profile["services"] = []
    return listed


def write_story(facts, texts):
    source = texts[0]
    number = next(n for n, (title, _) in TEXTS.items() if title.split()[0] in source["text"])
    body = {
        1: ("ExampleLab releases Example-1 with open weights", "ExampleLab released Example-1 on 3 January. The coding model has open weights, so anyone can run it. It costs $1 per million tokens in and $4 per million tokens out, the company says in its announcement.", "Example-1 costs $1 per million tokens in and $4 out."),
        2: ("CloudCo raises storage prices by 12 percent", "CloudCo raised storage prices by 12 percent on 3 January. The change starts on 1 February and applies to every customer. The company gave no reason for the increase in its short public notice.", "CloudCo raised storage prices by 12 percent."),
        3: ("SpaceAgency finds water vapour on a distant planet", "SpaceAgency found water vapour on a planet 40 light years away, it said on 3 January. The telescope watched the planet for 30 hours. It is the first such finding at that distance so far.", "The planet is 40 light years away."),
    }[number]  # fmt: skip
    story = {
        "event": "e", "topic": "", "kind": "release", "headline": body[0], "summary": body[1], "one_line": body[0] + ".",
        "why_it_matters": "A team that depends on this should check its plans and its costs.", "certainty": "confirmed",
        "company": body[0].split()[0], "happened_on": "2027-01-03", "began_on": "", "claims": [{"text": body[2], "source": source["id"]}],
        "sources": [{"id": source["id"], "role": "original"}], "release": None, "outage": None, "what_changed": "", "what_to_watch": "",
    }  # fmt: skip
    return {"choices": [], "stories": [story]}


def editor(facts, texts):
    if "Task: choose" in facts:
        chosen = [
            {"event": e["id"], "topic": e["topic"], "always": "none", "merge": [], "reason": ""}
            for e in texts
        ]
        return {"choices": chosen, "stories": []}
    return write_story(facts, texts)


def tags(message, _):
    rows = json.loads(message.split("<documents>\n")[1].split("\n</documents>")[0])
    topics = {"ExampleLab": "ai-labs", "CloudCo": "cloud", "Agency": "different"}
    return {
        "items": [
            {"n": r["n"], "topic": topics[r["title"].split()[0]], "kind": "release", "companies": [r["title"].split()[0]], "what": r["title"],
             "relevance": 0.8, "importance": 0.7, "always": "none"}
            for r in rows
        ],
        "left_out": [],
    }  # fmt: skip


def scriptwriter(facts, _):
    edition = library.edition(store.blobs(), "2027-01-04")
    lines = [{"story": "open", "speaker": "host", "text": "Good morning, Asha.", "claims": []}]
    lines += [
        {"story": s["id"], "speaker": "guest", "text": s["one_line"], "claims": []}
        for s in edition["stories"]
    ]
    return {"lines": [*lines, {"story": "close", "speaker": "host", "text": "Goodbye, Asha.", "claims": []}]}


@pytest.fixture
def desk_ai(ai):
    ai.replies = {
        "tag": tags, "scout": {"links": []}, "editor": editor, "checker": {"problems": [], "correction": None}, "scriptwriter": scriptwriter,
        "market": {"indices": [], "why": "", "why_source": ""}, "picks": {"picks": []}, "calls": {"calls": []},
    }  # fmt: skip
    return ai


def run_it(profile, ai, pages=None, kind="daily"):
    run = Run(
        kind,
        DAY,
        profile,
        store.blobs(),
        store.tables(),
        fetcher(pages if pages is not None else world()),
        ai,
    )
    run.until, run.since = UNTIL, UNTIL - timedelta(days=3)
    asyncio.run(run.go())
    return library.edition(store.blobs(), run.id)


def test_a_normal_run_publishes_text_and_audio(profile, sources, desk_ai):
    edition = run_it(profile, desk_ai)
    assert len(edition["stories"]) == 3
    assert edition["audio"]["seconds"] > 5 and edition["audio"]["chapters"][0]["story"] == "open"
    assert all(
        s["reason"] and s["score"]["total"] and s["claims"][0]["gates"]["support"] for s in edition["stories"]
    )
    assert "vector" not in edition["stories"][0]
    assert store.blobs().list("runs/2027-01-04/story-") == [], "article text goes when the run ends"


def test_running_twice_gives_one_edition_and_spends_once(profile, sources, desk_ai):
    run_it(profile, desk_ai)
    calls = len(desk_ai.calls)
    run_it(profile, desk_ai)
    assert len(library.index(store.blobs())) == 1
    assert desk_ai.calls[calls:].count("editor") == 0 and not any(
        c.startswith("speak") for c in desk_ai.calls[calls:]
    )


def test_a_restart_carries_on_from_the_last_finished_step(profile, sources, desk_ai):
    working = desk_ai.replies["scriptwriter"]
    desk_ai.replies["scriptwriter"] = RuntimeError("the app restarted")
    with pytest.raises(RuntimeError):
        run_it(profile, desk_ai)
    assert library.edition(store.blobs(), "2027-01-04")["audio"] is None, "the text is out before the audio"
    before = desk_ai.calls.count("editor")
    desk_ai.replies["scriptwriter"] = working
    assert run_it(profile, desk_ai)["audio"]
    assert desk_ai.calls.count("editor") == before


# --- The failure table ------------------------------------------------------------------------------


def test_drill_one_source_fails(profile, sources, desk_ai):
    pages = {**world(), "https://site2.example/feed": (500, "")}
    edition = run_it(profile, desk_ai, pages)
    assert len(edition["stories"]) == 2
    assert "One source didn't answer: Site 2." in edition["notes"]


def test_drill_web_search_fails(profile, sources, desk_ai):
    desk_ai.replies["scout"] = ModelFailed("search is down")
    assert len(run_it(profile, desk_ai)["stories"]) == 3


def test_drill_a_story_fails_its_check(profile, sources, desk_ai):
    def wrong(facts, texts):
        answer = editor(facts, texts)
        for story in answer["stories"]:
            if story["company"] == "CloudCo":
                story["summary"] = story["summary"].replace("12 percent", "21 percent")
        return answer

    desk_ai.replies["editor"] = wrong
    edition = run_it(profile, desk_ai)
    assert [s["company"] for s in edition["stories"]].count("CloudCo") == 0
    assert "We left out 1 story we couldn't confirm." in edition["notes"]


def test_old_news_is_sent_back_and_then_dropped(profile, sources, desk_ai):
    asked = []

    def old(facts, texts):
        answer = editor(facts, texts)
        for story in answer["stories"]:
            if story["company"] == "CloudCo":
                asked.append(facts)
                story["happened_on"] = "2026-12-20"
        return answer

    desk_ai.replies["editor"] = old
    edition = run_it(profile, desk_ai)
    assert "CloudCo" not in [s["company"] for s in edition["stories"]]
    assert len(asked) == 2 and "Old news: this happened on 20 December" in asked[1]


def test_drill_the_chosen_voices_fail(profile, sources, desk_ai):
    desk_ai.voice_down = {"hd"}
    edition = run_it(profile, desk_ai)
    assert edition["audio"] and "backup voices" in edition["audio_note"]


def test_drill_all_voices_fail(profile, sources, desk_ai):
    desk_ai.voice_down = {"hd", "mai"}
    edition = run_it(profile, desk_ai)
    assert (
        edition["audio"] is None and edition["stories"] and edition["audio_note"].startswith("No audio today")
    )


def test_drill_nothing_passes_so_nothing_is_published(profile, sources, desk_ai):
    desk_ai.sure = 0.0
    with pytest.raises(RuntimeError, match="nothing to publish"):
        run_it(profile, desk_ai)
    assert library.index(store.blobs()) == []


def test_drill_the_spending_limit_stops_audio_but_not_text(profile, sources, desk_ai):
    desk_ai.usage.add("earlier", profile["limits"]["usd_per_day"])
    edition = run_it(profile, desk_ai)
    assert edition["stories"] and "spending limit" in edition["audio_note"]
    assert not desk_ai.usage.allows("talk") and desk_ai.usage.allows("text")


def test_talk_and_questions_leave_enough_for_the_editions_to_come(profile, ai, monkeypatch):
    monkeypatch.setattr("app.usage.Usage.today", lambda self: "2027-01-04")
    profile["limits"] |= {"usd_per_day": 100, "usd_per_month": 60}
    # In January, 19 more briefs, 4 Saturdays with a review and a list of reads, and $15.64 of fixed costs.
    left = 60 - 15.64 - 19 * 0.95 - 4 * (0.65 + 0.55)
    assert ai.usage.left_this_month() == pytest.approx(left)
    assert ai.usage.refusal("talk") == ai.usage.refusal("reads") == ""
    every_day = {**profile["schedule"], "edition_days": list(scheduler.DAYS)}
    monkeypatch.setattr(ai.usage, "_schedule", every_day)
    assert ai.usage.left_this_month() == pytest.approx(left - 8 * 0.95)  # weekend briefs come on top
    monkeypatch.setattr(ai.usage, "_schedule", {**profile["schedule"], "edition_days": []})
    assert ai.usage.left_this_month() == pytest.approx(60 - 15.64)  # paused, so nothing is coming
    monkeypatch.setattr(ai.usage, "_schedule", profile["schedule"])
    ai.usage.add("talk", 25)
    assert "until next month" in ai.usage.refusal("talk") and ai.usage.allows("audio")
    profile["limits"]["usd_per_month"] = 90
    assert ai.usage.refusal("questions") == ""


def test_defender_is_shown_on_its_own_and_takes_nothing_from_talk(profile, client, monkeypatch):
    before = client.get("/api/about").json()["cost"]
    monkeypatch.setattr("app.usage.settings", lambda: SimpleNamespace(private_network=False, defender=True))
    after = client.get("/api/about").json()["cost"]
    assert (before["defender_month"], after["defender_month"]) == (0, 30.38)
    assert after["defender_so_far"] > 0
    assert after["left_to_talk"] == before["left_to_talk"] and after["fixed_month"] == before["fixed_month"]


def test_a_correction_is_marked_and_carried(profile):
    old = an_edition("2027-01-01", 1)
    library.publish(store.blobs(), store.tables(), old)
    fix = {
        "wrong": "$1 per million",
        "right": "$2 per million",
        "sentence": "We said $1. It's $2.",
        "at": iso(UNTIL),
    }
    library.correct(store.blobs(), store.tables(), old["stories"][0], fix)
    fixed = library.edition(store.blobs(), "2027-01-01")["stories"][0]
    assert "$2 per million" in fixed["summary"] and fixed["corrected"]["sentence"] == "We said $1. It's $2."


# --- The clock --------------------------------------------------------------------------------------


def test_the_clock_starts_one_run_and_resumes_a_broken_one(profile, monkeypatch):
    clock = scheduler.Scheduler(store.blobs(), store.tables())
    started = []

    async def launch(entry):
        started.append(entry["id"])

    async def nothing(*_):
        return None

    monkeypatch.setattr(clock, "_launch", launch)
    monkeypatch.setattr(clock, "_status", nothing)
    monkeypatch.setattr(clock, "_daily", nothing)

    async def minutes(*times):
        for moment in times:
            clock._last.pop("launch", None)
            await clock.tick(moment)

    ready = datetime(2027, 1, 4, 2, 0, tzinfo=UTC)
    asyncio.run(minutes(ready - timedelta(hours=3)))
    assert started == []
    asyncio.run(minutes(ready - timedelta(minutes=89), ready - timedelta(minutes=60)))
    assert started == ["2027-01-04", "2027-01-04"], "started again because the first try never finished"
    store.blobs().write("runs/2027-01-04/state.json", json.dumps({"status": "done", "steps": {}}).encode())
    asyncio.run(minutes(ready - timedelta(minutes=30), ready))
    assert len(started) == 2, "a finished edition isn't built again"


def test_the_clock_gives_up_an_hour_after_the_edition_was_due(profile, monkeypatch):
    clock = scheduler.Scheduler(store.blobs(), store.tables())

    async def nothing(*_):
        return None

    for name in ("_launch", "_status", "_daily"):
        monkeypatch.setattr(clock, name, nothing)
    ready = datetime(2027, 1, 4, 2, 0, tzinfo=UTC)
    asyncio.run(clock.tick(ready - timedelta(minutes=10)))
    store.blobs().write("runs/2027-01-04/state.json", json.dumps({"status": "running", "steps": {}}).encode())
    asyncio.run(clock.tick(ready + timedelta(minutes=61)))
    assert read_json(store.blobs(), "runs/2027-01-04/state.json")["status"] == "failed"


def test_a_podcast_cut_short_is_finished_when_the_app_is_back(profile, monkeypatch):
    """On 1 January 2027 Azure stopped the app while it was recording, and it was away for four hours."""
    clock, started = scheduler.Scheduler(store.blobs(), store.tables()), []

    async def launch(entry):
        started.append(entry["id"])

    async def nothing(*_):
        return None

    monkeypatch.setattr(clock, "_launch", launch)
    monkeypatch.setattr(clock, "_status", nothing)
    monkeypatch.setattr(clock, "_daily", nothing)
    ready = datetime(2027, 1, 4, 2, 0, tzinfo=UTC)

    def at(moment):
        clock._last.pop("launch", None)
        asyncio.run(clock.tick(moment))
        return len(started), (read_json(store.blobs(), "runs/2027-01-04/state.json") or {}).get("status")

    at(ready - timedelta(minutes=10))
    store.blobs().write("runs/2027-01-04/state.json", json.dumps({"status": "text", "steps": {}}).encode())
    back = ready + timedelta(hours=4)
    assert at(back) == (2, "text"), "the text is out, so it only records what's missing"
    assert at(back + timedelta(minutes=31)) == (2, "failed"), "and it tries that only once"


@pytest.mark.parametrize("wanted, sent", [(True, ["Your brief is ready"]), (False, [])])
def test_the_brief_is_announced_once_at_its_time_and_only_if_asked(profile, monkeypatch, wanted, sent):
    clock, told = scheduler.Scheduler(store.blobs(), store.tables()), []
    profile["alerts"]["brief_ready"] = wanted

    async def nothing(*_):
        return None

    for name in ("_launch", "_status", "_daily"):
        monkeypatch.setattr(clock, name, nothing)
    monkeypatch.setattr(scheduler, "load", lambda _: profile)
    monkeypatch.setattr(scheduler, "send", lambda tables, message: told.append(message["title"]))
    ready = datetime(2027, 1, 4, 2, 0, tzinfo=UTC)
    asyncio.run(clock.tick(ready - timedelta(minutes=80)))
    library.publish(store.blobs(), store.tables(), an_edition())
    store.blobs().write("runs/2027-01-04/state.json", json.dumps({"status": "done", "steps": {}}).encode())
    for minutes in (-40, -1):
        asyncio.run(clock.tick(ready + timedelta(minutes=minutes)))
    assert told == [], "never before the time the reader set"
    for minutes in (0, 1, 30):
        asyncio.run(clock.tick(ready + timedelta(minutes=minutes)))
    assert told == sent


def test_a_run_that_keeps_failing_waits_longer_each_time():
    assert [scheduler.try_again_after(n) // 60 for n in range(7)] == [1, 1, 2, 4, 8, 15, 15]


def test_no_edition_days_means_paused(profile):
    saturday, monday = date(2027, 1, 2), date(2027, 1, 4)
    assert [kind for kind, _ in scheduler.due_editions(profile, monday)] == ["daily"]
    assert [kind for kind, _ in scheduler.due_editions(profile, saturday)] == ["weekly"]
    profile["schedule"]["edition_days"] = []
    assert scheduler.due_editions(profile, monday) == scheduler.due_editions(profile, saturday) == []


def test_only_one_run_can_hold_the_lock():
    with store.blobs().lock(run_edition.LOCK) as first, store.blobs().lock(run_edition.LOCK) as second:
        assert first and not second


# --- Status and alerts -----------------------------------------------------------------------------

SUMMARY, INCIDENTS = (
    "https://status.openai.com/api/v2/summary.json",
    "https://status.openai.com/api/v2/incidents.json",
)
NOON = datetime(2027, 1, 4, 6, 30, tzinfo=UTC)


def openai(*incidents):
    return {
        SUMMARY: json.dumps({"components": [{"name": "Chat", "status": "operational"}]}),
        INCIDENTS: json.dumps({"incidents": list(incidents)}),
    }


def trouble(impact="major", status="investigating", started=NOON - timedelta(minutes=5)):
    return {
        "id": "i1",
        "name": "High error rates",
        "impact": impact,
        "status": status,
        "created_at": iso(started),
        "incident_updates": [{"body": "We are investigating."}],
    }


@pytest.fixture
def alerts(profile, monkeypatch):
    profile["services"] = [{"name": "OpenAI", "alert": True}]
    sent = []
    monkeypatch.setattr(status_check, "send", lambda tables, message: sent.append(message) or 1)

    async def no_wait(_):
        return None

    monkeypatch.setattr(status_check.asyncio, "sleep", no_wait)

    def look(pages, now=NOON):
        async def go():
            desk = StatusDesk(fetcher(pages), store.tables(), profile)
            rows = await desk.check()
            await desk.alerts(rows, now)
            return rows, desk

        return asyncio.run(go())

    return look, sent


def test_one_alert_when_it_starts_and_one_when_it_is_fixed(alerts):
    look, sent = alerts
    look(openai())
    look(openai(trouble()))
    look(openai(trouble()))
    look(openai())
    assert [m["title"] for m in sent] == ["OpenAI: High error rates", "OpenAI: fixed"]
    assert "Since 11:55 AM" in sent[0]["body"]


def test_a_small_problem_or_one_that_was_already_going_sends_nothing(alerts):
    look, sent = alerts
    look(openai(trouble()))
    assert sent == [], "it was going before we first looked"
    look(openai())
    look(openai({**trouble(impact="minor"), "id": "i2"}))
    assert sent == []


def test_quiet_hours_hold_an_alert_until_morning(alerts):
    look, sent = alerts
    night, morning = datetime(2027, 1, 4, 20, 0, tzinfo=UTC), datetime(2027, 1, 5, 1, 45, tzinfo=UTC)
    look(openai(), night)
    look(openai(trouble(started=night)), night)
    assert sent == []
    look(openai(trouble(started=night)), morning)
    assert len(sent) == 1


def test_after_the_days_limit_the_rest_share_one_notification(alerts, profile):
    look, sent = alerts
    profile["alerts"]["most_per_day"] = 1
    look(openai())
    look(openai(*({**trouble(), "id": f"i{n}", "name": f"Problem {n}"} for n in range(3))))
    assert [m["tag"] for m in sent] == ["i0", "more", "more"]


def test_drill_a_status_page_fails(alerts):
    look, _ = alerts
    look(openai())
    rows, desk = look({SUMMARY: (500, "")})
    assert rows[0]["stale"] and rows[0]["checked"]
    assert "couldn't check OpenAI" in desk.sentence(
        rows, NOON
    ) and "Nothing is down. All" not in desk.sentence(rows, NOON)


def test_the_sentence_puts_new_trouble_first(alerts):
    look, _ = alerts
    rows, desk = look(openai(trouble()))
    assert desk.sentence(rows, NOON) == "Yes. OpenAI: High error rates since 11:55 AM."


def test_an_old_outage_is_not_reported_as_news(alerts):
    look, _ = alerts
    rows, desk = look(openai(trouble(started=NOON - timedelta(days=60))))
    assert desk.sentence(rows, NOON).endswith("OpenAI still has trouble, since 5 November.")


# --- The API ---------------------------------------------------------------------------------------


@pytest.fixture
def client():
    from app.main import app

    with TestClient(app) as open_client:
        yield open_client


@pytest.fixture
def published(profile):
    edition = an_edition()
    edition["audio"] = {
        "seconds": 60,
        "bytes": 1000,
        "ready_at": "2027-01-04T01:50:00Z",
        "chapters": [],
        "lines": [],
        "bars": [],
    }
    library.publish(store.blobs(), store.tables(), edition)
    store.blobs().write("editions/2027-01-04/audio.mp3", bytes(range(250)) * 4, "audio/mpeg")
    return edition


def signed_in(who: str, email: str = "") -> dict[str, str]:
    claims = [
        {"typ": "http://schemas.microsoft.com/identity/claims/objectidentifier", "val": who},
        {"typ": "preferred_username", "val": email},
    ]
    return {
        "X-MS-CLIENT-PRINCIPAL": base64.b64encode(json.dumps({"claims": claims}).encode()).decode(),
        **HEADERS,
    }


def test_only_the_owner_and_invited_readers_get_in(client, published, monkeypatch):
    from tests.conftest import forget

    monkeypatch.setenv("WEBSITE_INSTANCE_ID", "azure")
    monkeypatch.setenv("OWNER_OBJECT_ID", "owner-1")
    forget()
    library.remember(store.blobs(), readers=["friend@example.com"])
    assert client.get("/api/editions/2027-01-04").status_code == 401
    assert (
        client.get("/api/editions/2027-01-04", headers=signed_in("stranger", "x@example.com")).status_code
        == 403
    )
    friend = signed_in("friend", "Friend@example.com")
    assert client.get("/api/editions/2027-01-04", headers=friend).status_code == 200
    vote = {"story": "2027-01-04-01", "vote": "like"}
    assert client.post("/api/votes", json=vote, headers=friend).status_code == 403
    assert client.post("/api/votes", json=vote, headers=signed_in("owner-1")).status_code == 200


def test_a_request_from_another_site_cannot_vote(client, published):
    vote = {"story": "2027-01-04-01", "vote": "like"}
    assert client.post("/api/votes", json=vote).status_code == 403
    assert client.post("/api/votes", json=vote, headers=HEADERS).status_code == 200


def test_a_vote_can_be_undone_and_a_new_one_replaces_it(client, published):
    for vote, reason in (("like", ""), ("dislike", "too_basic")):
        client.post(
            "/api/votes", json={"story": "2027-01-04-01", "vote": vote, "reason": reason}, headers=HEADERS
        )
    assert client.get("/api/editions/2027-01-04").json()["votes"] == {
        "2027-01-04-01": {"vote": "dislike", "reason": "too_basic"}
    }
    client.delete("/api/votes/2027-01-04-01", headers=HEADERS)
    assert client.get("/api/editions/2027-01-04").json()["votes"] == {}


def test_playing_a_liked_story_again_leaves_its_like_alone(client, published):
    for vote in ("like", "replay", "skip"):
        client.post("/api/votes", json={"story": "2027-01-04-01", "vote": vote}, headers=HEADERS)
    like = {"2027-01-04-01": {"vote": "like", "reason": ""}}
    assert client.get("/api/editions/2027-01-04").json()["votes"] == like
    assert client.get("/api/editions?liked=true").json()["votes"] == like


def test_a_liked_story_stays_for_good(client, published):
    def liked():
        return client.get("/api/editions?liked=true").json()

    for number, vote in ((1, "like"), (2, "dislike"), (3, "like")):
        client.post("/api/votes", json={"story": f"2027-01-04-0{number}", "vote": vote}, headers=HEADERS)
    client.delete("/api/votes/2027-01-04-03", headers=HEADERS)
    [story] = liked()["items"]
    assert (story["id"], story["here"]) == ("2027-01-04-01", True)
    assert story["summary"] and story["sources"] and "vector" not in story
    assert liked()["votes"] == {"2027-01-04-01": {"vote": "like", "reason": ""}}

    # A year later its edition has gone, and the whole story is still here.
    library.publish(store.blobs(), store.tables(), an_edition("2028-01-10"))
    library.forget_old(store.tables(), date(2028, 1, 10))
    assert liked()["items"] == [{**story, "here": False}]
    assert {s["edition"] for s in store.tables().rows("stories")} == {"2027-01-04", "2028-01-10"}

    # Without its like, it goes the next night.
    client.delete("/api/votes/2027-01-04-01", headers=HEADERS)
    library.forget_old(store.tables(), date(2028, 1, 11))
    assert liked()["total"] == 0
    assert {s["edition"] for s in store.tables().rows("stories")} == {"2028-01-10"}


def test_on_a_day_with_two_editions_the_brief_comes_first_and_points_to_the_review(client, profile):
    day = datetime.now(UTC).date()
    before, brief, review = f"{day - timedelta(days=1)}", f"{day}", f"{day}-weekly"

    def today():
        answer = client.get("/api/today").json()
        return answer["edition"]["id"], [e["id"] for e in answer["also"]]

    library.publish(store.blobs(), store.tables(), an_edition(before))
    library.publish(store.blobs(), store.tables(), an_edition(review, kind="weekly"))
    assert today() == (review, [])
    library.publish(store.blobs(), store.tables(), an_edition(brief))
    assert today() == (brief, [review])
    # Ask means the same edition as the page, and the alert for the review opens the review.
    assert named_by_number("What about story 2?")["edition"] == brief
    assert scheduler.ready_message(an_edition(brief))["url"] == "/"
    assert scheduler.ready_message(an_edition(review, kind="weekly"))["url"] == f"/archive/{review}"
    assert [e["id"] for e in client.get(f"/api/editions/{review}").json()["also"]] == [brief]
    assert [e["id"] for e in client.get("/api/editions?past=true").json()["items"]] == [before]
    assert client.get("/api/editions").json()["total"] == 3


def test_when_two_are_missing_the_brief_is_the_one_to_wait_for(client, profile):
    """Also when the review is due later, or a brief that failed couldn't be made again."""
    day = scheduler.DAYS[datetime.now(UTC).weekday()]
    profile["reader"]["timezone"] = "UTC"
    profile["schedule"] |= {
        "edition_days": [day],
        "ready_by": "00:00",
        "weekly_review": {"day": day, "ready_by": "23:59"},
    }
    save(store.blobs(), profile)
    answer = client.get("/api/today").json()
    assert answer["expects"] == "daily" and answer["state"] in ("late", "failed")


@pytest.mark.parametrize(
    "days, at, said",
    [("mon tue wed thu fri sat sun", "08:30", "every day by 8:30 am"), ("mon tue wed thu fri", "12:05", "every weekday by 12:05 pm"),
     ("sat", "00:15", "on Saturday by 12:15 am"), ("mon thu sat", "19:00", "on Monday, Thursday and Saturday by 7:00 pm"), ("", "07:30", "")],
)  # fmt: skip
def test_the_page_says_when_the_brief_comes(client, profile, days, at, said):
    profile["schedule"] |= {"edition_days": days.split(), "ready_by": at}
    save(store.blobs(), profile)
    assert client.get("/api/me").json()["comes"] == said


def test_a_site_can_have_several_topics(client, profile, monkeypatch):
    feed = {"https://blog.example/feed": rss(9, "What outbound data costs", "One invoice, explained.")}
    monkeypatch.setattr("app.api.profile.Fetcher", lambda: fetcher(feed))
    body = {"url": "https://blog.example/feed", "topics": ["different", "cloud", "agents"]}
    assert client.post("/api/sources", json=body, headers=HEADERS).status_code == 200
    [added] = client.get("/api/profile").json()["sources"]["added"]
    assert (added["topic"], added["topics"]) == ("cloud", ["cloud", "agents", "different"])
    [row] = [s for s in client.get("/api/taste").json()["sources"] if s["own"]]
    assert row["topics"] == added["topics"]


def test_saved_links_copy_as_plain_text(client, published):
    client.post("/api/saved", json={"story": "2027-01-04-01"}, headers=HEADERS)
    assert (
        client.get("/api/saved").json()["text"]
        == "ExampleLab releases Example-1 with open weights\nhttps://example.com/example-1"
    )


@pytest.mark.parametrize(
    "asked, status, size, where",
    [("bytes=0-99", 206, 100, "bytes 0-99/1000"), ("bytes=900-", 206, 100, "bytes 900-999/1000"), ("bytes=-10", 206, 10, "bytes 990-999/1000"),
     ("bytes=2000-", 416, 0, "bytes */1000"), ("", 200, 1000, None)],
)  # fmt: skip
def test_audio_is_served_in_the_pieces_a_player_asks_for(client, published, asked, status, size, where):
    reply = client.get("/api/editions/2027-01-04/audio.mp3", headers={"Range": asked} if asked else {})
    assert (reply.status_code, len(reply.content), reply.headers.get("content-range")) == (
        status,
        size,
        where,
    )
    assert reply.headers["accept-ranges"] == "bytes"


def test_the_podcast_link_is_secret_and_a_new_one_ends_the_old(client, published):
    old = client.get("/api/settings").json()["podcast_url"].replace("http://localhost:8000", "")
    assert client.get(old).status_code == 200 and "2027-01-04.mp3" in client.get(old).text
    head = client.head(old.replace("feed.xml", "2027-01-04.mp3"))
    assert head.status_code == 200 and head.headers["content-length"] == "1000" and not head.content
    assert client.get(old.replace("/podcast/", "/podcast/x")).status_code == 404
    new = (
        client.post("/api/podcast/new-link", headers=HEADERS)
        .json()["podcast_url"]
        .replace("http://localhost:8000", "")
    )
    assert client.get(old).status_code == 404 and client.get(new).status_code == 200


def test_pages_carry_the_security_headers(client, published):
    headers = client.get("/api/today").headers
    assert (
        "default-src 'self'" in headers["content-security-policy"]
        and "unsafe" not in headers["content-security-policy"]
    )
    assert headers["x-content-type-options"] == "nosniff" and headers["cache-control"] == "no-store"


def test_a_late_edition_is_never_shown_as_todays(client, published):
    today = client.get("/api/today").json()
    assert today["edition"] is None or today["edition"]["date"] <= datetime.now(UTC).date().isoformat()


def test_a_profile_can_go_out_and_come_back(client, profile):
    text = client.get("/api/profile/file").text
    assert (
        client.post("/api/profile/file", json={"text": text}, headers=HEADERS).json()["reader"]
        == profile["reader"]
    )
    bad = client.post(
        "/api/profile/file", json={"text": text.replace("Asia/Kolkata", "Mars/Base")}, headers=HEADERS
    )
    assert bad.status_code == 422 and "timezone" in bad.json()["message"]


def test_a_cost_from_before_dawn_is_cleared_up_like_any_other(profile, monkeypatch):
    """Ten past one in the morning in India is still the day before in London."""

    class Nothing:
        def __init__(self, *_):
            pass

        async def run(self, *_):
            return None

    async def nothing(*_):
        return None

    monkeypatch.setattr("app.news.collect.Collector", Nothing)
    monkeypatch.setattr(scheduler.retirements, "check", nothing)
    for day, at in (("2026-01-02", "2026-01-01T19:40:00+00:00"), ("2027-01-03", "2027-01-02T19:40:00+00:00")):
        store.tables().put("usage", day, "k1", {"at": at, "usd": 0.1, "key": "k1"})
    clock = scheduler.Scheduler(store.blobs(), store.tables())
    asyncio.run(clock._housekeeping(profile, date(2027, 1, 4)))
    assert [row["at"][:10] for row in store.tables().rows("usage")] == ["2027-01-02"]


def test_everything_can_be_deleted(client, published):
    store.tables().put(
        "usage", "2027-01-03", "k1", {"at": "2027-01-02T19:40:00+00:00", "usd": 0.1, "key": "k1"}
    )
    assert client.delete("/api/data", headers=HEADERS).status_code == 400
    assert client.get("/api/data").status_code == 200
    assert client.delete("/api/data?confirm=delete everything", headers=HEADERS).status_code == 200
    assert library.index(store.blobs()) == [] and store.tables().rows("stories") == []
    assert store.tables().rows("usage") == []
    assert client.get("/api/today").json()["state"] == "setup"


def test_a_crashed_model_uses_the_backup(profile, monkeypatch):
    """The main model fails, and the reader notices nothing."""
    import httpx

    from app.agents.client import Foundry
    from app.usage import Usage

    asked = []

    def reply(request):
        body = json.loads(request.content)
        asked.append(body.get("model", "agent"))
        if body.get("model") != "gpt-6.1-sol":
            return httpx.Response(500, text="down")
        answer = {"indices": [], "why": "", "why_source": ""}
        return httpx.Response(
            200,
            json={
                "model": "gpt-6.1-sol",
                "output": [{"type": "message", "content": [{"text": json.dumps(answer)}]}],
                "usage": {},
            },
        )

    monkeypatch.setitem(
        __import__("app.settings", fromlist=["config"]).config("models")["jobs"],
        "tag",
        {"use": "gpt-6.2-sol", "backup": "gpt-6.1-sol"},
    )

    class Key:
        def get_token(self, _):
            return type("T", (), {"token": "t", "expires_on": 9e12})

    foundry = Foundry(Usage(store.tables(), profile), Key(), httpx.MockTransport(reply), waits=())
    assert asyncio.run(foundry.ask("market", "x"))["indices"] == []
    assert asked == ["gpt-6.2-sol", "gpt-6.1-sol"]


def test_fake_ai_matches_the_real_one():
    """The stand-in must keep the same method names, or these tests prove nothing."""
    from app.agents.client import Foundry

    for name in ("agent", "ask", "yes_or_no", "embed", "speak", "transcribe", "close"):
        assert callable(getattr(Foundry, name)) and callable(getattr(FakeAI, name))


def test_every_address_the_pages_use_exists(client, published):
    """The voices page once shipped without its API. Each address in the web app must be a real one."""
    import re
    from pathlib import Path

    from app.main import app as brief

    known = [re.compile(re.sub(r"\{[^}]*\}", "[^/]+", path) + "$") for path in brief.openapi()["paths"]]
    used = set()
    for page in (Path(__file__).parents[2] / "web" / "src").rglob("*.ts*"):
        for address in re.findall(r"""['"`](/api/[^'"`?\s]*)""", page.read_text(encoding="utf-8")):
            used.add(re.sub(r"\$\{[^}]*\}", "2027-01-04", address))
    assert len(used) > 15
    assert [a for a in sorted(used) if not any(pattern.match(a) for pattern in known)] == []


def test_voice_samples_can_be_recorded_and_played(client, published, ai, monkeypatch):
    monkeypatch.setattr("app.api.voices.Foundry", lambda usage: ai)
    ai.voice_down = {"mai"}
    first = client.post("/api/voices/samples", headers=HEADERS).json()
    items = first["items"]
    assert first["missing"] == 2 and all(i["id"].startswith("hd-") for i in items), (
        "a pair that fails is left out"
    )
    ai.voice_down, ai.calls = set(), []
    assert client.post("/api/voices/samples", headers=HEADERS).json()["missing"] == 0
    assert ai.calls == ["speak-mai", "speak-mai"], "only the missing ones are recorded"
    assert client.get(items[0]["url"]).headers["content-type"] == "audio/mpeg"
    assert client.put("/api/voices/samples/mine", content=b"not audio", headers=HEADERS).status_code == 422


def test_answers_are_plain_words():
    from app.api.ask import plain

    said = "**Yes.** It costs $2. ([site.com](https://site.com/a))\n\n- See [the page](https://x.example) for more.\n## Next"
    assert plain(said) == "Yes. It costs $2.\n\nSee the page for more.\nNext"


def test_pages_and_data_are_compressed_but_sound_is_not(client, published):
    ask = {"Accept-Encoding": "gzip"}
    assert client.get("/api/editions/2027-01-04", headers=ask).headers["content-encoding"] == "gzip"
    sound = client.get("/api/editions/2027-01-04/audio.mp3", headers={**ask, "Range": "bytes=0-99"})
    assert "content-encoding" not in sound.headers and len(sound.content) == 100


def test_a_failed_sign_in_to_azure_is_an_ordinary_failure(profile):
    from app.agents.client import Foundry
    from app.usage import Usage

    class NoIdentity:
        def get_token(self, _):
            raise OSError("no identity here")

    foundry = Foundry(Usage(store.tables(), profile), NoIdentity(), waits=())
    with pytest.raises(ModelFailed, match="couldn't sign in to Azure"):
        asyncio.run(foundry.transcribe(b"mp3", 1))


def test_a_failed_run_says_why_in_plain_words():
    words = [
        run_edition.in_words(p) for p in (ModelFailed("503"), run_edition.NothingToPublish(), KeyError("x"))
    ]
    assert words[0].startswith("The AI service didn't answer") and "nothing to publish" in words[1]
    assert "KeyError" not in words[2]


def test_the_weekly_check_says_which_sources_it_could_not_read():
    said = weekly._count(40, 38, ["Import AI"])
    assert said == "40 big stories this week. We carried 38. We couldn't read Import AI."
    assert weekly._count(1, 1, []) == "1 big story this week. We carried 1."


def test_a_file_that_did_not_arrive_is_noticed(monkeypatch):
    from app.api import status

    for files, said in (
        (["app/main.py"], "ok"),
        (["app/main.py", "app/agents/prompts/gone.md"], "1 missing"),
    ):
        monkeypatch.setattr(status, "build_info", lambda files=files: {"commit": "abc", "files": files})
        assert status.files_here() == said


def test_a_typed_story_number_means_the_latest_edition(published):
    from app.api.ask import named_by_number

    third = named_by_number("Tell me more about story 3")
    assert third and third["id"] == "2027-01-04-03" and third["headline"]
    assert named_by_number("Tell me about story 12") is None and named_by_number("What's the story?") is None


@pytest.mark.parametrize("answer", [409, 412])
def test_a_lock_that_another_run_holds_is_not_an_error(answer):
    from azure.core.exceptions import HttpResponseError

    from app.store.blobs import AzureBlobs

    class Held:
        def upload_blob(self, *_, **__):
            raise HttpResponseError(response=SimpleNamespace(status_code=answer, reason="held"))

        def acquire_lease(self, _):
            raise HttpResponseError(response=SimpleNamespace(status_code=409, reason="leased"))

    blobs = object.__new__(AzureBlobs)
    blobs._blob = lambda name: Held()
    with blobs.lock("runs/lock") as mine:
        assert mine is False


def test_waiting_for_the_cut_off_does_not_count_as_work(profile, sources, desk_ai, monkeypatch):
    """The next start time comes from past runs. Counting the wait would move it earlier every day."""

    clock = SimpleNamespace(now=0.0)  # not the real one, so a slow machine can't fail this

    async def a_long_wait(seconds):
        if seconds > 60:  # only the cut-off is that far away
            clock.now += seconds

    monkeypatch.setattr(asyncio, "sleep", a_long_wait)
    monkeypatch.setattr(run_edition, "time", SimpleNamespace(monotonic=lambda: clock.now))
    run_it(profile, desk_ai)
    state = read_json(store.blobs(), "runs/2027-01-04/state.json")
    assert clock.now > 60 and state["steps"]["collect"] == 0
