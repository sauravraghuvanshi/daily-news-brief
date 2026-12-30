"""Dates, windows, scores, taste, grouping and limits."""

import asyncio
import json
from datetime import UTC, date, datetime, timedelta

import pytest

from app.agents.client import ModelFailed
from app.jobs.scheduler import due_editions, lead_time
from app.news.clean import group, relevant
from app.news.collect import in_window, is_social, pages_closed, publisher_of
from app.news.dates import find_date, iso
from app.news.score import Taste, reason, score
from app.news.write import Newsroom, which_to_keep
from app.profile import at, last_edition_day
from app.store.models import Event, Item, clean_url
from tests.conftest import a_story, fetcher

NOW = datetime(2027, 1, 4, 1, 0, tzinfo=UTC)


def item(number=1, owner="Example News", layer="reporting", when=None, url=""):
    stamp = iso(when or NOW - timedelta(hours=2))
    return Item(
        "src",
        owner,
        layer,
        url or f"https://{owner.lower().replace(' ', '')}.example/{number}",
        f"Title {number}",
        "text",
        stamp,
        owner=owner,
    )


def event(
    number=1,
    topic="ai-labs",
    total=0.5,
    always="",
    items=None,
    vector=None,
    companies=("ExampleLab",),
    title=None,
):
    return Event(
        f"e{number}",
        title or f"Event number {number} happened",
        items or [item(number)],
        topic,
        "release",
        list(companies),
        0.8,
        0.6,
        always,
        {"total": total},
        vector or [],
    )


# --- Dates ----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text, expected",
    [("Posted December 22, 2026", (2026, 12, 22)), ("22 Dec 2026", (2026, 12, 22)), ("2026-12-22", (2026, 12, 22)),
     ("2026年12月16日", (2026, 12, 16)), ("Dec 28", (2026, 12, 28)), ("3 hours ago", (2027, 1, 3)), ("Jan 3rd, 2027", (2027, 1, 3))],
)  # fmt: skip
def test_dates_are_found_however_they_are_written(text, expected):
    found = find_date(text, NOW)
    assert found and (found.year, found.month, found.day) == expected


def test_text_without_a_date_has_none():
    assert find_date("Version 3.2 is out, with 45 fixes", NOW) is None


def test_monday_looks_back_to_friday(profile):
    assert last_edition_day(profile, date(2027, 1, 4)) == date(2027, 1, 1)
    assert last_edition_day(profile, date(2027, 1, 5)) == date(2027, 1, 4)


def test_times_come_from_the_profile_and_not_the_server(profile):
    assert at(profile, date(2027, 1, 4), "07:30").astimezone(UTC) == datetime(2027, 1, 4, 2, 0, tzinfo=UTC)


def test_an_item_with_only_a_day_counts_for_that_whole_day():
    since, until = datetime(2027, 1, 3, 1, tzinfo=UTC), NOW
    early = item(when=datetime(2027, 1, 3, tzinfo=UTC))
    assert not in_window(early, since, until)
    early.day_only = True
    assert in_window(early, since, until)


def test_a_start_time_is_learned_from_past_runs():
    assert lead_time([8] * 9) == timedelta(minutes=90)
    assert lead_time([8] * 12) == timedelta(minutes=45)
    assert lead_time([20] * 12) == timedelta(minutes=60)
    assert lead_time([8] * 11 + [120]) == timedelta(minutes=45), "one bad morning shouldn't move the rest"


def test_saturday_has_a_review_and_sunday_has_nothing(profile):
    assert [k for k, _ in due_editions(profile, date(2027, 1, 4))] == ["daily"]
    assert [k for k, _ in due_editions(profile, date(2027, 1, 9))] == ["weekly"]
    assert due_editions(profile, date(2027, 1, 10)) == []


# --- Scores ---------------------------------------------------------------------------------------


def votes(count, vote="like", reason_="", days=0, **features):
    when = iso(NOW - timedelta(days=days))
    base = {"topic": "ai-labs", "company": "ExampleLab", "kind": "release", "source": "Example News"}
    return [
        {"story": f"s{n}", "vote": vote, "reason": reason_, "at": when, "features": {**base, **features}}
        for n in range(count)
    ]


def test_the_score_is_the_published_formula(profile):
    taste = Taste([], {}, profile, NOW)
    e = event(items=[item(n, owner=f"Outlet {n}", when=NOW - timedelta(hours=12)) for n in range(2)])
    parts = score(e, taste, NOW - timedelta(hours=24), NOW)
    assert parts == {
        "relevance": 0.8,
        "importance": 0.6,
        "pickup": 0.4,
        "freshness": 0.5,
        "taste": 0.5,
        "total": pytest.approx(0.61),
    }


def test_taste_waits_for_three_votes_on_the_same_thing(profile):
    key = ("topic", "ai-labs")
    assert Taste(votes(2), {}, profile, NOW).of(key) == 0.5
    assert Taste(votes(3), {}, profile, NOW).of(key) == pytest.approx(4 / 5)


def test_old_votes_fade_by_half_in_thirty_days(profile):
    taste = Taste(votes(4, days=30), {}, profile, NOW)
    assert taste.likes[("topic", "ai-labs")] == pytest.approx(2.0)


def test_a_dislike_teaches_only_what_its_reason_says(profile):
    knew = Taste(votes(4, "dislike", "already_knew"), {}, profile, NOW)
    assert knew.of(("topic", "ai-labs")) == 0.5 and knew.wants_earlier("ai-labs")
    basic = Taste(votes(4, "dislike", "too_basic"), {}, profile, NOW)
    assert basic.of(("company", "ExampleLab")) == 0.5 and basic.wants_depth("ai-labs")
    doubt = Taste(votes(1, "dislike", "distrust_source"), {}, profile, NOW)
    assert doubt.distrusts("Example News") and doubt.of(("topic", "ai-labs")) == 0.5


def test_a_skip_counts_for_less_and_can_be_turned_off(profile):
    assert Taste(votes(1, "skip"), {}, profile, NOW).dislikes[("topic", "ai-labs")] == pytest.approx(0.3)
    profile["learning"]["learn_from_skips"] = False
    assert Taste(votes(5, "skip"), {}, profile, NOW).counts == {}


def test_what_was_learned_reads_as_a_sentence(profile):
    found = Taste(votes(8), {"paused": ["kind|release"]}, profile, NOW).sentences(profile)
    texts = {f["key"]: f for f in found}
    assert texts["topic|ai-labs"]["text"] == "You like AI models and labs (8 likes)."
    assert texts["kind|release"]["paused"] and not texts["kind|release"]["active"]


def test_the_reason_is_true(profile):
    taste = Taste([], {}, profile, NOW)
    e = event(items=[item(n, owner=f"Outlet {n}") for n in range(3)], companies=("OpenAI",))
    story = a_story(company="OpenAI", sources=[{"owner": "Outlet 1", "role": "independent"}])
    assert reason(story, e, profile, taste) == "You follow OpenAI. Three outlets covered it."


# --- Grouping and sources -------------------------------------------------------------------------


def test_tracking_marks_do_not_make_a_new_story():
    assert clean_url("https://www.News.example/a/?utm_source=x&id=7") == clean_url(
        "http://news.example/a?id=7"
    )


def test_reports_of_one_event_become_one():
    near, far = [1.0, 0.2, 0.0], [0.0, 0.1, 1.0]
    same = [
        event(1, vector=near),
        event(2, vector=[1.0, 0.25, 0.0], items=[item(2, "Other Paper")]),
        event(3, vector=far),
    ]
    found = group(same)
    assert len(found) == 2
    assert {i.owner for i in found[0].items} == {"Example News", "Other Paper"}


def test_similar_news_about_different_companies_stays_apart():
    a = event(1, vector=[1.0, 0.3], companies=("Alpha",), title="Alpha raises $10 million in new funding")
    b = event(2, vector=[1.0, 0.5], companies=("Beta",), title="Beta raises $12 million in new funding")
    assert len(group([a, b])) == 2


def test_a_companys_other_sites_still_belong_to_it():
    assert publisher_of("https://platform.kimi.ai/docs/pricing")[1:] == ("Moonshot AI", "official")
    assert publisher_of("https://techcrunch.com/2027/01/03/x")[2] == "reporting"
    assert publisher_of("https://unknown.example/x") == ("unknown.example", "unknown.example", "reporting")


def test_social_networks_are_recognised():
    assert (
        is_social("https://www.reddit.com/r/x")
        and is_social("https://x.com/a")
        and is_social("https://in.linkedin.com/in/a")
    )
    assert not is_social("https://netflix.com/") and not is_social("https://spacexsi.com/news")


def test_only_the_part_that_matters_is_sent():
    text = "\n".join(
        [f"Paragraph {n} is about gardens and rivers." for n in range(80)]
        + ["The price is $4 per million tokens."]
    )
    part = relevant(text, "price per million tokens", 900, lead=200)
    assert len(part) <= 900 and "$4 per million" in part and part.startswith("Paragraph 0")


# --- Limits on an edition -------------------------------------------------------------------------


def room(profile):
    return Newsroom(None, None, profile, Taste([], {}, profile, NOW), NOW - timedelta(days=1), NOW)


def choice(number, topic="ai-labs", always="none", merge=()):
    return {"event": f"e{number}", "topic": topic, "always": always, "merge": list(merge), "reason": ""}


def test_three_from_a_topic_at_most_but_always_stories_are_exempt(profile):
    events = [event(n) for n in range(1, 8)]
    picked = room(profile).settle(
        [choice(n) for n in range(1, 6)] + [choice(6, always="pricing"), choice(7, always="outage")],
        events,
        10,
    )
    assert [e.id for e in picked] == ["e1", "e2", "e3", "e6", "e7"]


def test_when_too_many_qualify_the_ones_that_must_get_in_stay(profile):
    events = [event(n, topic=f"t{n}") for n in range(1, 13)]
    choices = [choice(n, topic=f"t{n}") for n in range(1, 10)] + [
        choice(n, topic=f"t{n}", always="law") for n in range(10, 13)
    ]
    picked = room(profile).settle(choices, events, 5)
    assert len(picked) == 5 and {"e10", "e11", "e12"} <= {e.id for e in picked}


def test_one_story_always_comes_from_outside_the_usual_topics(profile):
    events = [event(1), event(2, "different", 0.4), event(3, "different", 0.6), event(4)]
    events.append(event(5, "different", 0.9))
    for e in events[1:3]:
        e.items[0].topic = "different"  # from a science page. Event 5 is only tagged that way
    picked = room(profile).settle([choice(1), choice(4)], events, 10)
    assert [e.id for e in picked] == ["e1", "e4", "e3"]
    chosen = room(profile).settle([choice(2, "different"), choice(1)], events, 10)
    assert [e.id for e in chosen] == ["e2", "e1"]


def test_cutting_to_ten_keeps_the_story_from_outside():
    marks = [("ai-labs", "")] * 9 + [("security", "security"), ("cloud", ""), ("different", "")]
    assert which_to_keep(marks, 10) == [0, 1, 2, 3, 4, 5, 6, 7, 9, 11]
    assert which_to_keep(marks[:3], 10) == [0, 1, 2]


def test_an_item_the_model_forgot_is_asked_about_again(profile):
    asked = []

    class Desk:
        async def ask(self, job, message):
            rows = json.loads(message.split("<documents>\n")[1].split("\n</documents>")[0])
            asked.append([r["title"] for r in rows])
            tag = {"n": 0, "topic": "ai-labs", "relevance": 0.8, "always": "none"}
            return {"items": [tag], "left_out": [1] if len(rows) == 3 else []}

    news = room(profile)
    news.ai = Desk()
    kept = asyncio.run(news._tag_batch([item(1), item(2), item(3)]))
    assert asked == [["Title 1", "Title 2", "Title 3"], ["Title 3"]]
    assert {i.title for i, _ in kept} == {"Title 1", "Title 3"}


def test_the_sorter_is_told_which_topics_the_reader_ticked_for_a_site(profile):
    class Desk:
        async def ask(self, job, message):
            self.rows = json.loads(message.split("<documents>\n")[1].split("\n</documents>")[0])
            return {"items": [], "left_out": [0, 1]}

    profile["sources"]["added"] = [{"id": "own-1", "topic": "cloud", "topics": ["cloud", "agents"]}]
    news, mine = room(profile), item(2)
    news.ai, mine.source = Desk(), "own-1"
    asyncio.run(news._tag_batch([item(1), mine]))
    assert [row.get("site_topics") for row in news.ai.rows] == [None, "cloud, agents"]


def test_the_editor_is_told_what_votes_taught(profile):
    class Desk:
        async def agent(self, name, facts, rows):
            self.facts = facts
            return {"choices": []}

    for count, told in ((2, False), (3, True)):
        news = room(profile)
        news.ai, news.taste = Desk(), Taste(votes(count, "dislike", "not_for_me"), {}, profile, NOW)
        asyncio.run(news.choose(news.shortlist([event(1)]), 10))
        assert ("You want less of" in news.ai.facts) == told


def test_merged_events_share_their_sources_and_unknown_ids_are_ignored(profile):
    events = [event(1), event(2, items=[item(2, "Other Paper")])]
    picked = room(profile).settle([choice(1, merge=["e2"]), choice(2), choice(99)], events, 10)
    assert len(picked) == 1 and len(picked[0].items) == 2


def test_dislikes_cannot_remove_a_story_that_always_gets_in(profile):
    hater = Taste(votes(30, "dislike", "not_for_me"), {}, profile, NOW)
    news = Newsroom(None, None, profile, hater, NOW - timedelta(days=1), NOW)
    crowd = [event(n, topic="cloud", companies=(f"Co{n}",)) for n in range(2, 60)]
    kept = news.shortlist([event(1, always="outage"), *crowd])
    assert "e1" in {e.id for e in kept}


# --- Sources and facts about models -----------------------------------------------------------------


def test_a_clouds_own_feed_fills_in_where_a_model_runs(profile):
    news = room(profile)
    aws = Item(
        "aws-new",
        "AWS",
        "official",
        "https://aws.example/1",
        "Example-1 is now available in Amazon Bedrock",
        "",
        iso(NOW),
        owner="Amazon",
    )
    azure = Item(
        "azure-updates",
        "Azure",
        "official",
        "https://azure.example/1",
        "How we tested Example-1",
        "",
        iso(NOW),
        owner="Microsoft",
    )
    other = Item(
        "gcp-notes",
        "Google Cloud",
        "official",
        "https://gcp.example/1",
        "Other-2 is available",
        "",
        iso(NOW),
        owner="Google",
    )
    news.seen = [aws, azure, other]
    places = ("maker_api", "microsoft_foundry", "amazon_bedrock", "google_cloud", "hugging_face")
    release = {"model": "Example 1", "runs_on": dict.fromkeys(places, "not checked")}
    extra = news._complete_release(release, event(), [])
    assert release["runs_on"]["amazon_bedrock"] == "yes" and [s.url for s in extra] == [
        "https://aws.example/1"
    ]
    assert release["runs_on"]["microsoft_foundry"] == release["runs_on"]["google_cloud"] == "not checked"


def test_two_searches_are_kept_for_stories_that_need_the_original_most(profile, ai):
    news = room(profile)
    news.ai, news.searches_left = ai, 2
    small, must = event(1), event(2, always="law")
    small.kind = must.kind = "company"
    assert not news._may_search(small) and news._may_search(must)
    small.kind = "release"
    assert news._may_search(small)


# --- Newsletters -------------------------------------------------------------------------------------


def newsroom(profile, ai, pages=None):
    taste = Taste([], {}, profile, NOW)
    return Newsroom(ai, fetcher(pages or {}), profile, taste, NOW - timedelta(days=1), NOW)


def issue():
    text = "ExampleLab opened its models. CloudCo raised its storage prices by 12 percent. Goodbye."
    return Item(
        "generative-ai", "Generative AI", "discussion", "https://letters.example/p/1", "A big day", text
    )


def test_a_newsletter_becomes_the_stories_it_tells(profile, ai):
    told = [{"what": "ExampleLab opened its models"}, {"what": "CloudCo raised storage prices"}]
    ai.replies = {"digest": {"events": told}}
    found = asyncio.run(newsroom(profile, ai).unfold([issue(), item()]))
    assert [i.title for i in found] == [
        "Title 1",
        "ExampleLab opened its models",
        "CloudCo raised storage prices",
    ]
    assert len({i.id for i in found}) == 3 and found[1].layer == "discussion"
    assert "12 percent" in found[2].text


def test_a_newsletter_that_cannot_be_split_stays_whole(profile, ai):
    ai.replies = {"digest": ModelFailed("busy")}
    assert [i.title for i in asyncio.run(newsroom(profile, ai).unfold([issue()]))] == ["A big day"]


def test_a_paid_site_is_read_from_its_public_feed_alone(profile, ai):
    """Its pages open, but hold only an invitation to subscribe. That must never pass for the article."""
    url = "https://www.theinformation.com/articles/example"
    invitation = "Follow the conversation with people who are serious about technology and business. " * 6
    pages = {url: f"<html><body><article><p>{invitation}</p></article></body></html>"}
    paid = Item("the-information", "The Information", "reporting", url, "ExampleLab files to list", "ExampleLab filed to list its shares. " * 5, iso(NOW))  # fmt: skip
    opened = asyncio.run(newsroom(profile, ai, pages).open_reports([paid], [], 1))
    assert "filed to list its shares" in opened[0].text and "serious about" not in opened[0].text
    assert (
        opened[0].partial and pages_closed(url) and not pages_closed("https://example.com/articles/example")
    )
