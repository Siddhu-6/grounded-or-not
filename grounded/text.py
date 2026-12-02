"""Text helpers: splitting into claims, reducing to content words, pulling out numbers."""

from __future__ import annotations

import re
from typing import NamedTuple

STOPWORDS = set("""
a about above after again all also am an and any are as at be been before being below between both
but by can could did do does doing done during each either else every everything few for from
further had has have having he her here hers him his how i if in into is it its itself just like
may me might more most much must my need needs needed of off on once only onto or other our ours
out over own per please plus same shall she should so some such than that the their theirs them
then there these they this those through to too under until up upon us very was we were what when
where whether which whichever while who whom why will with within would yes you your yours yourself
get gets got getting go goes going went make makes made take takes took back way
sorry thanks thank hope help glad happy hi hello hey let know question questions anything great
welcome assist
""".split())

# A negation flips the meaning of a claim. These are not counted as content words;
# they are checked separately (see is_negated).
NEGATIONS = {"not", "no", "never", "cannot", "nor", "without", "non", "none", "nothing"}

# A few words that mean the same thing in support answers. Deliberately short.
SYNONYMS = {
    "bought": "buy", "purchase": "buy", "purchased": "buy", "purchases": "buy",
    "reimburse": "refund", "reimbursed": "refund", "reimbursement": "refund",
    "complimentary": "free", "sent": "send", "shipped": "ship",
}

NUMBER_WORDS = {
    "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "ten": 10, "eleven": 11, "twelve": 12, "fourteen": 14, "fifteen": 15, "twenty": 20,
    "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "ninety": 90, "hundred": 100,
}

UNITS = {
    "day": "day", "days": "day", "week": "week", "weeks": "week", "month": "month",
    "months": "month", "year": "year", "years": "year", "hour": "hour", "hours": "hour",
    "minute": "minute", "minutes": "minute", "percent": "%", "dollar": "$", "dollars": "$",
}

WORD_RE = re.compile(r"[a-z]+(?:'[a-z]+)?")
NUMBER_TOKEN_RE = re.compile(r"\$?\d+(?:\.\d+)?%?|[a-z]+")
SENTENCE_END_RE = re.compile(r"(?<=[.!?])\s+(?=[\"'A-Z0-9$])")
# Split compound sentences into separate claims: on semicolons, on ", but", and on
# "and"/"but" when a new subject follows ("..., and you do not need to...").
# A plain list like "unused, clean, and boxed" is left alone.
CLAUSE_RE = re.compile(
    r";\s+|,\s+but\s+|,?\s+(?:and|but)\s+(?=(?:i|we|you|they|it|there|your|our)\b)",
    re.IGNORECASE,
)
BULLET_RE = re.compile(r"^(?:[-*+]|\d+[.)])\s+")


class Number(NamedTuple):
    value: float
    unit: str | None  # "day", "hour", "$", "%", ... or None


def normalise(text: str) -> str:
    return text.lower().replace("’", "'").replace("‘", "'")


def stem(word: str) -> str:
    """Very rough suffix stripping. It only needs to be consistent, not correct."""
    if len(word) <= 3:
        return word
    for suffix, repl in (("ies", "y"), ("able", ""), ("ing", ""), ("ed", ""), ("es", ""), ("ly", "")):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            word = word[: -len(suffix)] + repl
            break
    else:
        if word.endswith("s") and not word.endswith("ss"):
            word = word[:-1]
    if len(word) > 3 and word.endswith("e"):
        word = word[:-1]
    # shipp -> ship, stopp -> stop
    if len(word) > 3 and word[-1] == word[-2] and word[-1] not in "lsz":
        word = word[:-1]
    return word


def content_words(text: str) -> dict[str, str]:
    """Map of stem -> first surface form, for every word that carries meaning."""
    words: dict[str, str] = {}
    for token in WORD_RE.findall(normalise(text)):
        if token in NEGATIONS or token.endswith("n't"):
            continue
        token = token.split("'")[0]  # they're -> they, item's -> item
        if len(token) < 2 or token in NUMBER_WORDS:
            continue
        token = SYNONYMS.get(token, token)
        stemmed = stem(token)
        if token in STOPWORDS or stemmed in STOPWORDS:  # catches "helps", "questions"
            continue
        words.setdefault(stemmed, token)
    return words


def is_negated(text: str) -> bool:
    return any(t in NEGATIONS or t.endswith("n't") for t in WORD_RE.findall(normalise(text)))


def numbers(text: str) -> set[Number]:
    """Numbers with the unit that follows them: "$6.95", "5-10 business days", "two weeks"."""
    tokens = NUMBER_TOKEN_RE.findall(normalise(text))
    found = set()
    for i, token in enumerate(tokens):
        if token in NUMBER_WORDS:
            value, unit = float(NUMBER_WORDS[token]), None
        elif token[0].isdigit() or token[0] == "$":
            value, unit = float(token.strip("$%")), None
            if token.startswith("$"):
                unit = "$"
            elif token.endswith("%"):
                unit = "%"
        else:
            continue
        if unit is None:
            # look a few tokens ahead, so "5-10 business days" gives 5 days and 10 days
            for nxt in tokens[i + 1 : i + 4]:
                if nxt in UNITS:
                    unit = UNITS[nxt]
                    break
        if unit == "week":  # two weeks == 14 days
            value, unit = value * 7, "day"
        found.add(Number(value, unit))
    return found


def split_claims(text: str) -> list[str]:
    """Break text into sentences, then into clauses. Markdown bullets are stripped."""
    claims = []
    for line in text.splitlines():
        line = BULLET_RE.sub("", line.strip())
        if not line:
            continue
        for sentence in SENTENCE_END_RE.split(line):
            for clause in CLAUSE_RE.split(sentence):
                clause = clause.strip()
                if clause:
                    claims.append(clause)
    return claims


def format_number(n: Number) -> str:
    v = f"{n.value:g}"
    if n.unit == "$":
        return f"${v}"
    if n.unit == "%":
        return f"{v}%"
    if n.unit is None:
        return v
    return f"{v} {n.unit}" + ("" if n.value == 1 else "s")
