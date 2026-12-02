"""Decide, claim by claim, whether an answer is backed by a reference document."""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass, field

from .text import Number, content_words, format_number, is_negated, numbers, split_claims

# All thresholds are shares of a claim's content words found in the evidence.
SUPPORTED = 0.8    # at or above this (and every number matches): supported
ON_TOPIC = 0.5     # below this: unsupported, the reference isn't talking about it
SECOND_LINE = 0.3  # a second reference line is only combined in if it covers this much by itself
OFF_TOPIC = 0.25   # whole answer: below this share of words found anywhere in the reference

VERDICT_ORDER = ["supported", "partial", "contradicted", "unsupported"]


@dataclass
class Line:
    """One clause of the reference document, ready to match against."""

    text: str
    words: dict[str, str]
    numbers: set[Number]
    negated: bool


@dataclass
class ClaimResult:
    text: str
    verdict: str  # supported | partial | contradicted | unsupported
    coverage: float
    evidence: list[str] = field(default_factory=list)
    not_found: list[str] = field(default_factory=list)  # claim words/numbers absent from the evidence
    conflicts: list[str] = field(default_factory=list)  # why it counts as contradicted


@dataclass
class Report:
    overall: str
    claims: list[ClaimResult]
    missing_facts: list[str]
    skipped: list[str]  # filler like "Yes." or "Sorry about that!" with no content words

    def counts(self) -> dict[str, int]:
        c = Counter(claim.verdict for claim in self.claims)
        return {v: c[v] for v in VERDICT_ORDER if c[v]}

    def to_dict(self) -> dict:
        return asdict(self)


def check(reference: str, answer: str, required: list[str] | None = None) -> Report:
    """Check `answer` against `reference`.

    `required` is an optional list of short facts the answer has to mention,
    e.g. ["5-10 business days"]. Any that are absent end up in missing_facts.
    """
    lines = parse_reference(reference)
    if not lines:
        raise ValueError("the reference document is empty")

    claims, skipped = [], []
    for text in split_claims(answer):
        if not content_words(text) and not numbers(text):
            skipped.append(text)
        else:
            claims.append(judge_claim(text, lines))

    answer_words = content_words(answer)
    answer_numbers = numbers(answer)
    missing = [f for f in (required or []) if not fact_present(f, answer_words, answer_numbers)]

    ref_words: dict[str, str] = {}
    for line in lines:
        ref_words.update(line.words)
    overlap = coverage(answer_words, ref_words) if answer_words else 0.0

    return Report(summarise(claims, overlap), claims, missing, skipped)


def parse_reference(text: str) -> list[Line]:
    """Split the reference into clauses. Each clause also gets the words of the
    markdown heading above it, so "Processed in 5 days" under "## Refunds" is
    still about refunds."""
    lines = []
    heading = ""
    for raw in text.splitlines():
        stripped = raw.strip()
        if stripped.startswith("#"):
            heading = stripped.lstrip("#").strip()
            continue
        for clause in split_claims(stripped):
            words = {**content_words(heading), **content_words(clause)}
            lines.append(Line(clause, words, numbers(clause), is_negated(clause)))
    return lines


def coverage(words: dict, against: dict) -> float:
    """Share of `words` that also appear in `against`."""
    if not words:
        return 1.0
    return len(words.keys() & against.keys()) / len(words)


def find_evidence(claim_words: dict, lines: list[Line]) -> list[Line]:
    """Best matching reference line, plus a second one if the claim draws on two."""
    if not lines:
        return []
    # Ties go to the tighter line: the one with fewer words the claim doesn't use.
    ranked = sorted(
        lines,
        key=lambda ln: (coverage(claim_words, ln.words), coverage(ln.words, claim_words)),
        reverse=True,
    )
    evidence = ranked[:1]
    if coverage(claim_words, ranked[0].words) < SUPPORTED and len(ranked) > 1:
        if coverage(claim_words, ranked[1].words) >= SECOND_LINE:
            evidence.append(ranked[1])
    return evidence


def judge_claim(text: str, lines: list[Line]) -> ClaimResult:
    words = content_words(text)
    evidence = find_evidence(words, lines)

    ev_words: dict[str, str] = {}
    ev_numbers: set[Number] = set()
    for line in evidence:
        ev_words.update(line.words)
        ev_numbers |= line.numbers

    cov = round(coverage(words, ev_words), 2)
    if not evidence or cov < ON_TOPIC:
        return ClaimResult(text, "unsupported", cov)

    unmatched, conflicts = compare_numbers(numbers(text), ev_numbers)

    best = evidence[0]
    if is_negated(text) != best.negated and coverage(words, best.words) >= ON_TOPIC:
        if best.negated:
            conflicts.append("opposite meaning: the reference line is negated, the answer isn't")
        else:
            conflicts.append("opposite meaning: the answer is negated, the reference line isn't")

    not_found = [surface for stem, surface in words.items() if stem not in ev_words]
    not_found += [format_number(n) for n in unmatched]

    if conflicts:
        verdict = "contradicted"
    elif cov >= SUPPORTED and not unmatched:
        verdict = "supported"
    else:
        verdict = "partial"
    evidence.sort(key=lines.index)  # show evidence in document order
    return ClaimResult(text, verdict, cov, [ln.text for ln in evidence], not_found, conflicts)


def number_found(n: Number, pool: set[Number]) -> bool:
    return any(p.value == n.value and (n.unit is None or p.unit is None or p.unit == n.unit) for p in pool)


def compare_numbers(claim_numbers: set[Number], ev_numbers: set[Number]):
    """Numbers in the claim that the evidence doesn't have. If the evidence has a
    different number in the same unit (3 days vs 5-10 days), that's a conflict;
    otherwise it's just an unsupported detail."""
    unmatched, conflicts = [], []
    for n in sorted(claim_numbers, key=lambda x: (x.value, x.unit or "")):
        if number_found(n, ev_numbers):
            continue
        same_unit = sorted(p for p in ev_numbers if n.unit and p.unit == n.unit)
        if same_unit:
            theirs = " / ".join(format_number(p) for p in same_unit)
            conflicts.append(f"answer says {format_number(n)}, reference says {theirs}")
        else:
            unmatched.append(n)
    return unmatched, conflicts


def fact_present(fact: str, answer_words: dict, answer_numbers: set[Number]) -> bool:
    words = content_words(fact)
    if words and coverage(words, answer_words) < SUPPORTED:
        return False
    return all(number_found(n, answer_numbers) for n in numbers(fact))


def summarise(claims: list[ClaimResult], overlap: float) -> str:
    if not claims:
        return "empty"
    verdicts = {c.verdict for c in claims}
    if "contradicted" in verdicts:
        return "contradicts reference"
    if verdicts == {"supported"}:
        return "grounded"
    if verdicts == {"unsupported"}:
        return "off topic" if overlap < OFF_TOPIC else "not grounded"
    return "partly grounded"
