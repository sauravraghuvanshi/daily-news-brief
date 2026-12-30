"""The three gates, the script check and the finished sound."""

import asyncio
import io

import numpy as np
import pytest
from mutagen.id3 import ID3

from app.audio import mix, script, voice
from app.audio.feed import feed
from app.news.check import Source, check_story, in_sources
from tests.conftest import a_story, an_edition, tone

SOURCE = Source(
    "s1", "ExampleLab", "ExampleLab", "official", "original", "Introducing Example-1", "https://example.com/example-1", "2027-01-03T08:00:00Z",
    "ExampleLab released Example-1 on Sunday. The coding model has open weights. It costs $1 per million tokens in and $4 out. Revenue reached Rs 45 crore, up 12%.",
)  # fmt: skip


# --- Gate 1 ---------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "claim",
    ["Example-1 costs $1 per million tokens in and $4 out.", "Revenue was ₹45 crore on 3 January.", "Revenue grew twelve percent at ExampleLab.",
     "ExampleLab released it on 3 January 2027."],
)  # fmt: skip
def test_true_claims_pass_the_code_gate(claim):
    assert in_sources(claim, [SOURCE]) == []


@pytest.mark.parametrize(
    "claim, word",
    [("Example-1 costs $10 per million tokens in.", "10"), ("Revenue was ₹54 crore.", "540,000,000"), ("OtherLab released Example-1.", "OtherLab"),
     ("Example-2 has open weights.", "example2"), ("ExampleLab released it on 12 January.", "12/1"), ("Revenue was $45 crore.", "usd")],
)  # fmt: skip
def test_planted_mistakes_fail_the_code_gate(claim, word):
    problems = in_sources(claim, [SOURCE])
    assert problems and word in " ".join(problems)


def story():
    return {**a_story(), "certainty": "reported", "happened_on": "2027-01-03"}


def test_a_good_story_passes_all_three_gates(ai):
    ai.replies["checker"] = {"problems": [], "correction": None}
    good = story()
    assert asyncio.run(check_story(ai, good, [SOURCE], "Monday")) == []
    assert good["claims"][0]["gates"] == {"code": True, "support": 0.97, "second_reader": True}


def test_a_claim_the_source_does_not_support_is_caught(ai):
    ai.sure = lambda state, question: 0.2 if "Claim:" in question else 0.9
    assert "may not support" in asyncio.run(check_story(ai, story(), [SOURCE], "Monday"))[0]


def test_the_second_reader_can_stop_a_story(ai):
    ai.replies["checker"] = {
        "problems": [
            {
                "kind": "company_claim",
                "words": "is the best",
                "source_says": "the company says so",
                "fix": "say who says it",
                "serious": True,
            }
        ],
        "correction": None,
    }
    assert asyncio.run(check_story(ai, story(), [SOURCE], "Monday"))[0].startswith("Company claim")


def test_limits_a_schema_cannot_express(ai):
    long = story()
    long["headline"] = (
        "ExampleLab releases Example-1 with open weights and a very long headline that goes on and on"
    )
    long["summary"] = long["summary"] + " It came out yesterday."
    problems = " ".join(asyncio.run(check_story(ai, long, [SOURCE], "Monday")))
    assert "over 12 words" in problems and "Give the day" in problems


# --- The script -----------------------------------------------------------------------------------


def line(text, story_id="2027-01-04-01", speaker="guest"):
    return {"story": story_id, "speaker": speaker, "text": text, "claims": []}


FRAME = [line("Good morning, Asha.", "open", "host"), line("Goodbye.", "close", "host")]


def checked(ai, *lines, most=2000):
    edition = an_edition(stories=1)
    return asyncio.run(script.check_script(ai, script.tidy([*FRAME, *lines], edition), edition, "Asha", most))


def test_a_script_line_keeps_the_storys_numbers(ai):
    assert checked(ai, line("It costs a dollar per million tokens in, and four dollars out.")) == {}
    assert (
        "isn't in the approved story" in checked(ai, line("It costs three dollars per million tokens in."))[1]
    )


def test_long_turns_and_web_addresses_are_refused(ai):
    assert "over 40" in checked(ai, line("word " * 60))[1]
    assert "web address" in checked(ai, line("Read more at www.example.com now."))[1]


def test_questions_and_goodbyes_are_not_treated_as_facts(ai):
    ai.sure = 0.0
    assert checked(ai, line("What does it cost?", speaker="host")) == {}


def test_a_story_that_still_fails_is_read_from_its_approved_text(ai, profile):
    ai.sure = 0.0
    edition = an_edition(stories=1)
    ai.replies["scriptwriter"] = {
        "lines": [*FRAME, line("ExampleLab will surely win this year, analysts now all agree.")]
    }
    lines = asyncio.run(script.write_script(ai, edition, profile, 185))
    spoken = " ".join(x["text"] for x in lines if x["story"] == edition["stories"][0]["id"])
    assert "analysts" not in spoken and "$1 per million tokens" in spoken
    assert all(len(x["text"].split()) <= script.MOST_WORDS + 4 for x in lines)


def test_a_quiet_day_gets_a_shorter_script(profile):
    assert script.target_words(profile, 185, False, 4)[0] < script.target_words(profile, 185, False, 10)[0]


# --- Sound ----------------------------------------------------------------------------------------


def test_a_recording_is_judged_by_its_words_and_numbers():
    asked = "It costs four dollars per million tokens, and revenue was forty-five crore rupees."
    assert voice.compare(asked, "It costs $4 per million tokens and revenue was 45 crore rupees.") == (
        0.0,
        [],
    )
    different, missing = voice.compare(
        asked, "It costs $5 per million tokens and revenue was 45 crore rupees."
    )
    assert missing and different > 0


@pytest.mark.parametrize(
    "asked, heard",
    [
        ("The vote was three hundred and thirty-one to zero.", "The vote was 300 and 31 to 0."),
        ("It lost a hundred and two crore rupees.", "It lost 100 and 2 crore rupees."),
        ("It costs US$1.20 per million tokens.", "It costs $1 and 20 cents per million tokens."),
        ("Two hundred eighteen crore and sixty lakh rupees.", "218 crore 60 lakh rupees."),
        ("Revenue grew two point eight percent.", "Revenue grew to 0.8%."),
        # The digits in a name can be misheard without giving anyone a wrong figure.
        ("It runs Kimi K-two-point-seven Code.", "It runs Kimi K2 points, even code."),
    ],
)
def test_the_same_amount_heard_another_way_still_counts(asked, heard):
    assert voice.compare(asked, heard)[1] == []


def test_a_real_amount_is_still_missed_when_it_is_wrong():
    assert voice.compare("Revenue grew two point eight percent.", "Revenue grew 3.8%.")[1]
    assert voice.compare("It lost a hundred and two crore rupees.", "It lost 100 and 7 crore rupees.")[1]
    assert voice.compare("It holds seventy-two parts.", "It holds 27 parts.")[1]


def episode():
    parts = [
        mix.Part(
            s,
            f"Story {s}",
            mix.tighten(mix.read_wav(tone(8, level))),
            [line("One two three.", s, "host"), line("Four five six seven.", s)],
        )
        for s, level in (("open", 0.05), ("a", 0.3), ("close", 0.12))
    ]
    return mix.build(parts, "Test", "2027-01-04", b"\x89PNG")


def test_the_episode_meets_the_loudness_and_peak_targets():
    made = episode()
    assert abs(made.lufs - mix.LOUDNESS) <= 1.0
    assert made.peak_db <= -1.0


def test_chapters_cover_the_whole_file_in_order():
    made = episode()
    assert [c["story"] for c in made.chapters] == ["open", "a", "close"]
    assert made.chapters[0]["start"] == 0 and made.chapters[-1]["end"] == pytest.approx(
        made.seconds, abs=0.05
    )
    assert made.chapters[1]["start"] - made.chapters[0]["end"] == pytest.approx(mix.STORY_GAP, abs=0.02)
    tags = ID3(io.BytesIO(made.mp3))
    assert len(tags.getall("CHAP")) == 3 and tags.getall("APIC")


def test_transcript_times_run_forward():
    times = [(x["start"], x["end"]) for x in episode().lines]
    assert all(a < b for a, b in times) and times == sorted(times)
    assert mix.webvtt(episode().lines, {"host": "Ava", "guest": "Andrew"}).startswith(
        "WEBVTT\n\n00:00:00.000 --> "
    )


def test_long_pauses_are_shortened():
    quiet = np.zeros(mix.RATE * 2, dtype=np.int16)
    sound = mix.read_wav(tone(1.5))
    assert len(mix.tighten(np.concatenate([quiet, sound, quiet, sound, quiet]))) < len(sound) * 2 + mix.RATE


def test_the_feed_has_what_podcast_apps_need():
    edition = an_edition()
    edition["audio"] = {"seconds": 372.4, "bytes": 4_400_000, "ready_at": "2027-01-04T01:50:00Z"}
    text = feed("https://brief.example/podcast/KEY", "Asha", [edition], "en-IN")
    for needed in (
        '<enclosure url="https://brief.example/podcast/KEY/2027-01-04.mp3" length="4400000" type="audio/mpeg"/>',
        "<itunes:block>Yes",
        "daily-news-brief-2027-01-04",
        "<itunes:duration>6:12",
        "podcast:chapters",
        "cover.png",
    ):
        assert needed in text
    edition["audio"]["ready_at"] = "2027-01-06T09:00:00Z"  # built again, two days late
    late = feed("https://brief.example/podcast/KEY", "Asha", [edition], "en-IN")
    assert "<pubDate>Mon, 04 Jan 2027 23:59:00 GMT</pubDate>" in late
