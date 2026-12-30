"""Numbers, dates, versions and names read out of text."""

import pytest

from app.news.facts import (
    amounts,
    days,
    days_known,
    made_up_quotes,
    name_known,
    names,
    not_given,
    spoken,
    versions,
    without_dates,
)


def one(text: str):
    found = amounts(text)
    assert len(found) == 1, found
    return found[0]


@pytest.mark.parametrize(
    "a, b",
    [
        ("$13 billion", "$13bn"),
        ("$13 billion", "thirteen billion dollars"),
        ("US$13 billion", "$13,000,000,000"),
        ("Rs 45 crore", "forty-five crore rupees"),
        ("₹45 crore", "Rs. 450 million"),
        ("₹1 lakh crore", "Rs 1 trillion"),
        ("340 crore", "three hundred and forty crore"),
        ("2.5 lakh", "250,000"),
        ("two and a half million", "2.5 million"),
        ("half a million", "500,000"),
        ("a hundred and four crore", "104 crore"),
        ("3.5%", "3.5 per cent"),
        ("3.5%", "three point five percent"),
        ("262K", "262,000"),
        ("$1M", "a million dollars"),
        ("$0.10", "ten cents"),
        ("2026", "twenty twenty-six"),
        ("1984", "nineteen eighty-four"),
        ("$4b", "four billion dollars"),
        ("1,166", "one thousand one hundred and sixty-six"),
        ("$1.20", "one dollar twenty"),
        ("$3.80", "three US dollars and eighty cents"),
        ("$11.99", "eleven dollars and ninety-nine cents"),
        ("22nd", "twenty-second"),
        ("21st", "twenty-first"),
        ("$1.20", "$1 and 20 cents"),
        ("₹5.50", "5 rupees 50 paise"),
        ("₹218.6 crore", "218 crore 60 lakh rupees"),
        ("₹218.6 crore", "two hundred eighteen crore and sixty lakh rupees"),
        ("₹218.6 crore", "₹218 crore and 60 lakh"),
        ("2.7", "2 point 7"),
        ("2.75%", "2 point seven five percent"),
    ],
)
def test_same_amount_written_two_ways(a, b):
    assert one(a).same_as(one(b)) and one(b).same_as(one(a))


@pytest.mark.parametrize(
    "a, b",
    [
        ("$13 billion", "$31 billion"),
        ("$13 billion", "₹13 billion"),
        ("45 crore", "45 lakh"),
        ("3.5%", "35%"),
        ("$13 million", "$13 billion"),
        ("12%", "$12"),
        ("$1 billion", "$1.4 billion"),
        ("8,000", "80,000"),
    ],
)
def test_different_amounts_stay_different(a, b):
    assert not one(a).same_as(one(b))


def test_close_rounding_is_honest_only_one_way():
    assert one("$13 billion").same_as(one("$13.14 billion"))
    assert not one("$13.14 billion").same_as(one("$13 billion"))


def test_small_words_are_soft_but_digits_and_units_are_not():
    assert one("two").soft
    assert not one("2").soft
    assert not one("two dollars").soft
    assert not one("twelve").soft


def test_a_new_sentence_is_not_part_of_the_price():
    assert [a.value for a in amounts("It costs one dollar. Twenty people tried it.")] == [1, 20]


def test_two_amounts_side_by_side_stay_two():
    assert [a.value for a in amounts("It raised ₹5 crore, 60 lakh more than planned.")] == [5e7, 6e6]
    assert [a.value for a in amounts("Between 60 lakh and 1 crore people use it.")] == [6e6, 1e7]
    assert [a.value for a in amounts("It fell 1 point. 5 funds sold.")] == [1, 5]
    assert [a.value for a in amounts("It costs $3 and 80 people paid.")] == [3, 80]
    assert [a.value for a in amounts("It costs $300 and 40 people paid.")] == [300, 40]


def test_dates_and_versions_are_not_read_as_amounts():
    text = "On 21 December 2026 at 5:30 pm, OpenAI cut GPT-6.2 prices by 20% in FY26."
    assert [a.value for a in amounts(without_dates(text))] == [20]


def test_dates_in_every_common_form():
    assert days("21 December 2026, Dec 22, 2026-12-23 and the 24th of December") == {
        (12, 21), (12, 22), (12, 23), (12, 24),
    }  # fmt: skip


def test_a_weekday_counts_as_a_date_the_source_gave():
    known = days_known("The company said on Monday it would close.", "2026-12-23T10:00:00Z")
    assert (12, 21) in known
    assert (12, 15) not in known


def test_versions_in_one_spelling():
    assert versions("GPT-6.2 and Kimi K3.2, Qwen4-Max, FY26, Rs45 crore") == {
        "gpt6.2", "k3.2", "qwen4max", "fy26",
    }  # fmt: skip


def test_names_skip_ordinary_sentence_starts():
    assert names("Revenue rose at Sarvam AI. OpenAI said so. Moonshot AI agreed.") == {
        "Sarvam", "OpenAI", "Moonshot",
    }  # fmt: skip
    assert names("It checks GitHub-hosted skills from AI-powered shops and Coca-Cola.") == {
        "GitHub",
        "Coca-Cola",
    }


def test_names_match_their_other_forms():
    assert name_known("SEBI", "The Securities and Exchange Board of India said")
    assert name_known("US", "Officials in Washington said")
    assert not name_known("Anthropic", "OpenAI cut its prices")


def test_script_and_transcript_match_when_only_the_spelling_differs():
    script = "Forty-five crore rupees of revenue. And it costs four dollars, up twelve percent, on the twenty-third."
    heard = "45 crore rupees of revenue, and it costs $4, up 12%, on the 23rd."
    assert spoken(script) == spoken(heard)


def test_initials_match_however_a_voice_reads_them():
    assert spoken("The U.S. and the U A E signed it.") == spoken("The US and the UAE signed it.")
    assert spoken("He got a B. She got an A.") == ["he", "got", "b", "she", "got"]


def test_a_price_never_matches_a_date_or_a_version():
    source = "On 3 January, Example-4 launched at $1. It has 45 parameters."
    assert [a.value for a in not_given("It costs $3, or $4 with support.", source)] == [3, 4]
    assert not_given("It has 45 parameters and costs $1.", source) == []


def test_a_quote_must_be_word_for_word():
    source = "“We got this wrong, and we’re sorry,” she wrote. The “Help desk” opens in May."
    assert made_up_quotes('She wrote: "We got this wrong, and we\'re sorry."', source) == []
    assert made_up_quotes('She wrote: "We got this wrong ... we\'re sorry."', source) == []
    assert made_up_quotes('The "Help desk" opens in May.', source) == []
    assert made_up_quotes('She wrote: "Nobody was ever at risk."', source) == ["Nobody was ever at risk."]


def test_the_fed_and_the_federal_reserve_are_one_name():
    assert all(name_known(word, "The US Fed may raise rates.") for word in ("Federal", "Reserve"))
    assert name_known("Fed", "The Federal Reserve may raise rates.")
    assert not name_known("Federal", "FedEx raised its prices.")
