"""Read numbers, dates, versions and names out of text, so code can check them.

"$13 billion", "$13bn" and "thirteen billion dollars" all become the same amount. So do
"Rs 45 crore", "₹45 crore" and "forty-five crore rupees". The same reader compares a podcast
script with what was heard in the finished audio.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta

from .dates import MONTHS, parse_stamp

ONES = {
    word: number
    for number, word in enumerate(
        "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
        "sixteen seventeen eighteen nineteen".split()
    )
}
TENS = {
    word: (number + 2) * 10
    for number, word in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split())
}
ORDINALS = {
    "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9,
    "tenth": 10, "eleventh": 11, "twelfth": 12, "thirteenth": 13, "fourteenth": 14, "fifteenth": 15,
    "sixteenth": 16, "seventeenth": 17, "eighteenth": 18, "nineteenth": 19, "twentieth": 20,
    "thirtieth": 30,
}  # fmt: skip
SCALES = {
    "hundred": 1e2, "thousand": 1e3, "lakh": 1e5, "lakhs": 1e5, "lac": 1e5, "million": 1e6,
    "crore": 1e7, "crores": 1e7, "billion": 1e9, "trillion": 1e12,
}  # fmt: skip
SHORT_SCALES = {"k": 1e3, "mn": 1e6, "cr": 1e7, "bn": 1e9, "b": 1e9, "tn": 1e12}
UNITS = {
    "$": "usd", "dollar": "usd", "dollars": "usd", "usd": "usd", "₹": "inr", "rs": "inr",
    "rupee": "inr", "rupees": "inr", "inr": "inr", "€": "eur", "euro": "eur", "euros": "eur",
    "eur": "eur", "£": "gbp", "gbp": "gbp", "¥": "cny", "yuan": "cny", "rmb": "cny", "cny": "cny",
    "%": "%", "percent": "%", "pc": "%",
}  # fmt: skip

_TOKEN = re.compile(r"\d[\d,]*(?:\.\d+)?|[^\W\d_]+(?:['’][a-z]+)?|[$₹€£¥%]")


@dataclass(frozen=True)
class Amount:
    value: float
    unit: str = ""
    digits: int = 1  # how precisely it was written
    soft: bool = False  # a small plain word such as "two", which prose uses freely

    def same_as(self, other: Amount) -> bool:
        if self.unit and other.unit and self.unit != other.unit:
            return False
        if abs(self.value - other.value) <= 1e-9 * max(1.0, abs(self.value)):
            return True
        # Rounding is honest when it's close: $13 billion for $13.14 billion.
        near = abs(self.value - other.value) <= 0.05 * abs(other.value)
        return near and self.digits >= 2 and _round(other.value, self.digits) == _round(self.value, 12)


def _round(value: float, digits: int) -> float:
    return float(f"{value:.{max(digits, 1) - 1}e}")


@dataclass
class _Piece:
    """One token of text after numbers have been worked out."""

    text: str
    amount: Amount | None = None


def _tidy(text: str) -> str:
    text = re.sub(r"\bper\s+cent\b|\bpercentage points?\b", "percent", text, flags=re.I)
    text = re.sub(r"\bUS\s?\$", "$", text)
    text = re.sub(r"\bU\.?S\.?[ -](?=dollars?\b)|\bIndian (?=rupees?\b)", "", text, flags=re.I)
    text = re.sub(r"\bRs\.", "Rs ", text, flags=re.I)
    return text.replace("’", "'")


def text_between(text: str, found: list[tuple[str, int, int]], at: int) -> str:
    """Whatever stands between one token and the next."""
    return text[found[at][2] : found[at + 1][1]]


def _pieces(text: str) -> list[_Piece]:
    text = _tidy(text)
    found = [(m.group(), m.start(), m.end()) for m in _TOKEN.finditer(text)]
    words = [w for w, _, _ in found]
    low = [w.lower() for w in words]
    pieces: list[_Piece] = []
    at = 0
    while at < len(words):
        value, end, digits, plain = _number(words, low, found, at)
        if value is None:
            pieces.append(_Piece(low[at]))
            at += 1
            continue
        unit = ""
        if pieces and pieces[-1].amount is None and pieces[-1].text in UNITS:
            unit = UNITS[pieces.pop().text]
            value, end, digits = _with_cents(value, unit, words, low, found, end, digits)
        elif end < len(low) and low[end] in UNITS:
            unit = UNITS[low[end]]
            end += 1
            value, end, digits = _with_cents(value, unit, words, low, found, end, digits)
            # "One dollar twenty" is $1.20, as long as nothing comes between the words.
            joined = end < len(low) and not text_between(text, found, end - 1).strip()
            if unit in ("usd", "eur", "gbp") and joined and low[end] in {**TENS, **ONES}:
                extra, stop, _, _ = _words(low, end)
                if 10 <= extra <= 99:
                    value, end, digits = value + extra / 100, stop, 3
        elif end < len(low) and low[end] in ("cent", "cents", "paise"):
            value, unit = value / 100, "inr" if low[end] == "paise" else "usd"
            end += 1
        soft = plain and value <= 10 and not unit
        pieces.append(_Piece("", Amount(value, unit, digits, soft)))
        at = end
    return pieces


Found = list[tuple[str, int, int]]
SMALL_CHANGE = {"usd": ("cent", "cents"), "eur": ("cent", "cents"), "inr": ("paisa", "paise")}


def _after(low: list[str], found: Found, end: int) -> int:
    """Where the next number would start if it belongs to the one that ends here: after a space or
    an "and". A comma or a full stop comes between two separate amounts."""
    start = end + 1 if low[end : end + 1] == ["and"] else end
    near = start < len(low) and all(found[n + 1][1] - found[n][2] <= 1 for n in range(end - 1, start))
    return start if near else len(low)


def _with_cents(
    value: float, unit: str, words: list[str], low: list[str], found: Found, end: int, digits: int
) -> tuple[float, int, int]:
    """ "Three dollars and eighty cents" is one amount, and so is "$3 and 80 cents"."""
    start = _after(low, found, end)
    if unit in SMALL_CHANGE and start < len(low):
        cents, stop, _, _ = _number(words, low, found, start)
        if cents is not None and cents < 100 and stop < len(low) and low[stop] in SMALL_CHANGE[unit]:
            return value + cents / 100, stop + 1, 3
    return value, end, digits


def _with_rest(
    value: float, words: list[str], low: list[str], found: Found, end: int, digits: int
) -> tuple[float, int, int]:
    """ "218 crore 60 lakh" is one amount: so many crore, and then the rest in a smaller scale."""
    scale, start = SCALES.get(low[end - 1], 0.0), _after(low, found, end)
    if scale > 100 and start < len(low) and words[start][0].isdigit():
        rest, stop, _, _ = _number(words, low, found, start)
        if rest is not None and rest < scale and low[stop - 1] in SCALES:
            return value + rest, stop, max(digits, len(f"{value + rest:.0f}".rstrip("0")))
    return value, end, digits


def _number(
    words: list[str], low: list[str], found: list[tuple[str, int, int]], at: int
) -> tuple[float | None, int, int, bool]:
    """Read a number starting here. Returns its value, where it ends, its precision, and whether
    it was a plain word."""
    word = low[at]
    if words[at][0].isdigit():
        text = words[at].replace(",", "")
        value, end = float(text), at + 1
        digits = len(text.replace(".", "").lstrip("0")) or 1
        if "." not in text:
            digits = max(1, len(text.lstrip("0").rstrip("0")))
        touching = end < len(words) and found[end][1] == found[at][2]
        if touching and low[end] in ("st", "nd", "rd", "th"):
            return value, end + 1, digits, False
        if "." not in text and low[end : end + 1] == ["point"]:  # "2 point 7"
            decimals, stop = _decimals(low, found, end)
            if decimals:
                value, end = float(f"{text}.{decimals}"), stop
                digits = len(text.lstrip("0")) + len(decimals)
        value, end = _scaled(value, words, low, end, touching)
        value, end, digits = _with_rest(value, words, low, found, end, digits)
        return value, end, digits, False
    if (
        word == "half"
        and low[at + 1 : at + 2] in (["a"], ["an"])
        and low[at + 2 : at + 3]
        and low[at + 2] in SCALES
    ):
        return 0.5 * SCALES[low[at + 2]], at + 3, 1, True
    if word in ("a", "an") and at + 1 < len(low) and low[at + 1] in SCALES:
        value, end, digits, _ = _words([*low[:at], "one", *low[at + 1 :]], at)
        return value, end, digits, False
    if word in ONES or word in TENS or word in ORDINALS:
        return _words(low, at)
    return None, at, 0, False


def _decimals(low: list[str], found: Found, end: int) -> tuple[str, int]:
    """The digits after a spoken "point", and where they end. Empty when it was another word."""
    start = _after(low, found, end + 1)
    if start != end + 1 or start >= len(low):
        return "", end
    if low[start].isdigit():
        return low[start], start + 1
    decimals, stop = "", start
    while stop < len(low) and ONES.get(low[stop], 10) < 10:
        decimals, stop = decimals + str(ONES[low[stop]]), stop + 1
    return decimals, stop


def _scaled(value: float, words: list[str], low: list[str], end: int, touching: bool) -> tuple[float, int]:
    while end < len(low):
        if low[end] in SCALES:
            value *= SCALES[low[end]]
        elif low[end] in SHORT_SCALES and (touching or low[end] in ("mn", "bn", "tn", "cr")):
            value *= SHORT_SCALES[low[end]]
        elif touching and words[end] in ("M", "m"):
            value *= 1e6
        else:
            break
        end, touching = end + 1, False
    return value, end


def _words(low: list[str], at: int) -> tuple[float, int, int, bool]:
    """Read a number written in words, such as "three hundred and forty crore"."""
    total, group, end, start = 0.0, 0.0, at, at
    last = ""
    while end < len(low):
        word = low[end]
        if word in ONES and last not in ("ones", "ordinal"):
            if last == "tens" and ONES[word] >= 10:
                break
            group, last = group + ONES[word], "ones"
        elif word in TENS and last not in ("ones", "tens", "ordinal"):
            group, last = group + TENS[word], "tens"
        elif last == "tens" and word in ("first", "second"):
            # Alone, these are ordinary words. After "twenty", they are part of a number.
            group, last = group + (1 if word == "first" else 2), "ordinal"
        elif word in ORDINALS and last in ("", "tens", "scale") and (last != "tens" or ORDINALS[word] < 10):
            group, last = group + ORDINALS[word], "ordinal"
        elif word == "hundred" and last == "ones":
            group, last = group * 100, "scale"
        elif word in SCALES and last:
            total, group, last = total + max(group, 1.0) * SCALES[word], 0.0, "big"
            # "three hundred thousand crore": a scale right after another multiplies.
            while end + 1 < len(low) and low[end + 1] in SCALES:
                end += 1
                total *= SCALES[low[end]]
        elif word == "and" and last in ("scale", "big") and end + 1 < len(low):
            following = low[end + 1]
            if following not in ONES and following not in TENS and following not in ORDINALS:
                break
        else:
            break
        end += 1
    value = total + group
    # "twenty twenty-six" is a year, and "nineteen eighty-four" is too.
    if 10 <= value <= 20 and end == start + 1 and end < len(low) and low[end] in TENS:
        second, stop, _, _ = _words(low, end)
        if 10 <= second <= 99 and 1900 <= value * 100 + second <= 2099:
            return value * 100 + second, stop, 4, False
    if low[end : end + 1] == ["point"] and end + 1 < len(low) and low[end + 1] in ONES:
        decimals, end = "", end + 1
        while end < len(low) and low[end] in ONES and ONES[low[end]] < 10:
            decimals, end = decimals + str(ONES[low[end]]), end + 1
        value = float(f"{value:.0f}.{decimals or 0}")
        value, end = _scaled(value, low, low, end, False)
        return value, end, len(decimals) + 1, False
    if low[end : end + 3] == ["and", "a", "half"]:
        value, end = value + 0.5, end + 3
        value, end = _scaled(value, low, low, end, False)
        return value, end, 2, False
    digits = len(f"{value:.0f}".rstrip("0")) or 1
    return value, end, digits, end == start + 1


def amounts(text: str) -> list[Amount]:
    return [p.amount for p in _pieces(text) if p.amount]


def not_given(text: str, source: str) -> list[Amount]:
    """Amounts in a text that its source doesn't give.

    A price or a percentage must match an amount in the source. The 3 in "3 January" doesn't count.
    """
    firm = amounts(without_dates(source))
    loose = amounts(source)
    return [
        amount
        for amount in amounts(without_dates(text))
        if not amount.soft
        and not any(amount.same_as(other) for other in firm)
        and (amount.unit or not any(amount.same_as(other) for other in loose))
    ]


def as_heard(text: str) -> str:
    """What else the same sounds could be. "300 and 40" may be 340, and "to 0.8" may be 2.8."""
    text = re.sub(
        r"\b(\d[\d,]*00) and (\d{1,2})\b", lambda m: str(int(m[1].replace(",", "")) + int(m[2])), text
    )
    return re.sub(r"\bto 0?\.(?=\d)", "2.", text)


_SPELLED = "|".join([*ONES, *TENS, "hundred", "point"])
_SPELLED_VERSION = re.compile(rf"\b[A-Za-z]\w*(?:-(?:{_SPELLED}))+\b", re.I)


def without_versions(text: str) -> str:
    """Take out names such as "GPT-6.2" and "K-two-point-seven", so their digits aren't amounts."""
    text = _SPELLED_VERSION.sub(
        lambda m: m[0] if m[0].split("-")[0].lower() in {**ONES, **TENS} else " ", text
    )
    return _VERSION.sub(lambda m: m[0] if _SCALED.match(m[0]) else " ", text)


def spoken(text: str) -> list[str]:
    """Words for comparing a script with a transcript. Numbers and units become one token."""
    drop = {"the", "a", "an", "and", "s"}
    # "U.S." and "U A E" are how a voice reads "US" and "UAE".
    text = re.sub(r"\b[A-Z](?:(?:\. ?| )[A-Z]\b)+\.?", lambda m: re.sub(r"[. ]", "", m[0]), text)
    return [
        f"#{p.amount.value:.6g}{p.amount.unit}" if p.amount else p.text
        for p in _pieces(text.replace("&", " and "))
        if p.amount or p.text not in drop
    ]


# --- Dates, versions and names ---------------------------------------------------------------

_MONTH = "(?:" + "|".join(MONTHS) + ")[a-z]*"
_DAY_MONTH = re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?(?:\s+of)?\s+({_MONTH})\b\.?(?:,?\s+(20\d\d))?", re.I)
_MONTH_DAY = re.compile(rf"\b({_MONTH})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?\b(?:,?\s+(20\d\d))?", re.I)
_ISO = re.compile(r"\b(20\d\d)-(\d\d)-(\d\d)(?:T[\d:.]+(?:Z|[+-]\d\d:\d\d)?)?")
_CLOCK = re.compile(r"\b\d{1,2}(?::\d\d)+\s*(?:am|pm|a\.m\.|p\.m\.)?|\b\d{1,2}\s*(?:am|pm)\b", re.I)
_WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
# A letter and a digit in one word, or joined by a hyphen: GPT-6.2, K3.2, Qwen4, FY26, H100.
_VERSION = re.compile(r"\b(?=[\w.-]*[A-Za-z])(?=[\w.-]*\d)[A-Za-z][\w]*(?:[-.]\w+)*\b")


def days(text: str) -> set[tuple[int, int]]:
    """Every date in the text as (month, day)."""
    found = {(int(m), int(d)) for _, m, d in _ISO.findall(text)}
    found |= {(MONTHS[m[:3].lower()], int(d)) for d, m, _ in _DAY_MONTH.findall(text)}
    found |= {(MONTHS[m[:3].lower()], int(d)) for m, d, _ in _MONTH_DAY.findall(text)}
    return {(m, d) for m, d in found if 1 <= d <= 31 and 1 <= m <= 12}


def days_known(text: str, published: str) -> set[tuple[int, int]]:
    """Dates a source gives, including the ones it gives as "on Tuesday" or "yesterday"."""
    found = days(text)
    when = parse_stamp(published)
    if not when:
        return found
    # Time zones can move a story by a day either way.
    near: list[datetime] = [when + timedelta(days=shift) for shift in (-1, 0, 1)]
    lower = text.lower()
    for name in _WEEKDAYS:
        if name in lower:
            back = (when.weekday() - _WEEKDAYS.index(name)) % 7
            near += [when - timedelta(days=back), when + timedelta(days=7 - back)]
    return found | {(d.month, d.day) for d in near}


def versions(text: str) -> set[str]:
    """Model names, product versions and periods, in one spelling: gpt6.2, k3.2, fy26."""
    return {
        re.sub(r"[-_\s]", "", v.lower()).strip(".") for v in _VERSION.findall(text) if not _SCALED.match(v)
    }


_SCALED = re.compile(r"^(?:Rs|USD|INR)?\d", re.I)


def without_dates(text: str) -> str:
    """Take out dates, times and versions, so their digits aren't read as amounts."""
    for pattern in (_ISO, _DAY_MONTH, _MONTH_DAY, _CLOCK, _VERSION):
        text = pattern.sub(" ", text)
    return text


_QUOTE = re.compile(r"[\"“”]([^\"“”]{8,400})[\"“”]")


def made_up_quotes(text: str, source: str) -> list[str]:
    """Quotes that aren't in the source word for word. A name in quotation marks is too short to count."""

    def flat(words: str) -> str:
        return re.sub(r"[^a-z0-9]+", " ", words.lower().replace("’", "'").replace("'", "")).strip()

    known = flat(source)
    found = []
    for quote in _QUOTE.findall(text):
        # "We will [...] double it" is honest when each part is there.
        pieces = [p for p in re.split(r"…|\.\.\.|\[[^\]]*\]", quote) if len(p.split()) >= 2]
        if len(quote.split()) >= 4 and not all(flat(p) in known for p in pieces):
            found.append(quote.strip())
    return found


_COMMON = set(
    "ai api apis ceo cto cfo ipo gpu gpus cpu llm llms ml it ok pdf sdk url usd inr rs i the a an in on at by "
    "for from with and or but if as of to it its is are was were be this that these those there here "
    "january february march april may june july august september october november december jan feb mar "
    "apr jun jul aug sep sept oct nov dec monday tuesday wednesday thursday friday saturday sunday "
    "indian chinese american european british french german japanese korean english western asian "
    "mr ms mrs dr crore lakh".split()
)
ALIASES = {
    "us": ("u.s.", "united states", "american", "america", "washington"),
    "uk": ("u.k.", "united kingdom", "britain", "british"),
    "eu": ("european union", "european", "brussels"),
    "un": ("united nations",),
    "uae": ("united arab emirates", "emirati"),
    "sebi": ("securities and exchange board",),
    "rbi": ("reserve bank of india",),
    "fed": ("federal reserve",),
    "federal": (" fed ", "fed's", "fed’s"),
    "reserve": (" fed ", "fed's", "fed’s"),
    "aws": ("amazon web services",),
    "gcp": ("google cloud",),
    "bse": ("bombay stock exchange", "sensex"),
    "nse": ("national stock exchange", "nifty"),
    "china": ("chinese", "beijing"),
    "india": ("indian", "delhi", "mumbai", "bengaluru"),
    "z.ai": ("zhipu", "glm"),
    "microsoft": ("azure",),
}


def names(text: str) -> set[str]:
    """Capitalised words that look like names. The first word of a sentence is ordinary unless
    it has a capital inside, or another name follows it."""
    found = set()
    for sentence in re.split(r"(?<=[.!?:])\s+|\n", text):
        words = re.findall(r"[^\W\d_][\w.&'’-]*", sentence)
        for place, word in enumerate(words):
            plain = re.sub(r"['’]s?$", "", word).strip(".-'’")
            plain = re.sub(r"(-[a-z]+)+$", "", plain)  # "GitHub-hosted" names GitHub
            if len(plain) < 2 or not plain[0].isupper() or plain.lower() in _COMMON:
                continue
            inside = any(c.isupper() for c in plain[1:])
            next_is_name = place + 1 < len(words) and words[place + 1][0].isupper()
            if place == 0 and not inside and not next_is_name:
                continue
            found.add(plain)
    return found


def name_known(name: str, source: str) -> bool:
    """Is this name in the source, in this or another common form?"""
    low, text = name.lower(), source.lower()
    if low in text or low.replace("-", " ") in text or low.replace("-", "") in text.replace("-", ""):
        return True
    if any(other in text for other in ALIASES.get(low, ())):
        return True
    # Possessives and plurals: "startups'" or "Indians".
    return low.endswith("s") and low[:-1] in text
