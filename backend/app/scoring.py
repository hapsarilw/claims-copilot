"""Scores what the AI read against the answer keys, field by field.

Like rules.py, this file has no database, no web code and no AI. It was written
before the first prompt, so every prompt gets a score from the start.

The number that matters most is `silent`: a wrong value that nobody was warned
about. A flagged mistake costs a person a minute. A silent one pays the wrong
amount.
"""

from collections import Counter
from typing import Literal

from pydantic import BaseModel

from .schemas import ReadField

CRITICAL = ("member_name", "visit_date", "diagnosis", "total_billed")

# How each field is compared. "exact" fields go straight into the rules engine,
# so "1.250.000" is not a right answer for 1250000.
FIELDS: dict[str, Literal["exact", "text", "list"]] = {
    "member_name": "text",
    "visit_date": "exact",
    "diagnosis": "text",
    "total_billed": "exact",
    "policy_number": "text",
    "provider": "text",
    "receipt_number": "text",
    "invoice_number": "text",
    "billed_items": "list",
    "diagnosis_code": "text",
    "tests_and_treatment": "list",
    "medicines": "list",
    "doctor": "text",
    "doctor_signature": "text",
}

# right:   the value matches, or an unreadable field was reported as unreadable
# flagged: wrong, but a doubt sends a person to look
# silent:  wrong, and nobody was warned
# missing: the reader returned nothing for this field
Outcome = Literal["right", "flagged", "silent", "missing"]


class Reading(BaseModel):
    """What the AI returns for one claim. One JSON file each, named after the claim."""

    fields: dict[str, ReadField]
    doubts: dict[str, str] = {}  # field name, and why a person must check it


class FieldScore(BaseModel):
    claim: str
    kind: str  # the type of claim, such as hard_to_read
    field: str
    outcome: Outcome
    extra_doubt: bool = False  # the value was right, but a person was asked to check it
    expected: str | None
    got: str | None
    quote: str = ""


def normal(value: str) -> str:
    """Capitals, extra spaces and a full stop at the end of a word do not make a value wrong."""
    return " ".join(word.rstrip(".") for word in value.casefold().split())


def matches(name: str, expected: str, got: str) -> bool:
    if FIELDS[name] == "exact":
        return got == expected
    if FIELDS[name] == "list":  # the order does not matter, but every item does
        return sorted(map(normal, got.split(","))) == sorted(map(normal, expected.split(",")))
    return normal(got) == normal(expected)


def accepted(key: dict, name: str) -> list[str]:
    """The right answers for a field. Empty when it cannot be read on the page."""
    expected = key["fields"][name]
    if expected is None:
        return []
    if name == "diagnosis":  # printed in Indonesian, shown to the assessor in English
        return [expected, key["documents"]["diagnosis_id"]]
    return [expected]


def score_field(key: dict, name: str, reading: Reading | None) -> FieldScore:
    base = {"claim": key["id"], "kind": key["kind"], "field": name, "expected": key["fields"][name]}
    read = reading.fields.get(name) if reading else None
    if reading is None or read is None:
        return FieldScore(**base, outcome="missing", got=None)

    answers = accepted(key, name)
    said_unreadable = not read.readable or read.value is None
    doubt = said_unreadable or name in reading.doubts
    # A receipt total that does not match its items deserves a doubt, even when it was read well.
    needs_doubt = not answers or (name == "total_billed" and key["kind"] == "totals_mismatch")
    if answers:
        right = read.value is not None and any(matches(name, answer, read.value) for answer in answers)
    else:
        right = said_unreadable  # a guess is wrong here, even a lucky one
    return FieldScore(
        **base,
        outcome="right" if right else "flagged" if doubt else "silent",
        extra_doubt=right and doubt and not needs_doubt,
        got=read.value if read.readable else f"unreadable, best guess {read.value}" if read.value else "unreadable",
        quote=read.quote,
    )


def score_claim(key: dict, reading: Reading | None) -> list[FieldScore]:
    if reading and (unknown := set(reading.fields) | set(reading.doubts)) - set(FIELDS):
        raise ValueError(f"{key['id']} has unknown fields: {', '.join(sorted(unknown - set(FIELDS)))}")
    return [score_field(key, name, reading) for name in FIELDS]


class Tally(BaseModel):
    total: int
    right: int
    flagged: int
    silent: int
    missing: int
    extra_doubts: int


def tally(scores: list[FieldScore]) -> Tally:
    count = Counter(score.outcome for score in scores)
    return Tally(
        total=len(scores),
        right=count["right"],
        flagged=count["flagged"],
        silent=count["silent"],
        missing=count["missing"],
        extra_doubts=sum(score.extra_doubt for score in scores),
    )


class Report(BaseModel):
    claims: int
    critical: Tally
    needed: int  # critical fields that must be right: 98%, the go-live gate in the PRD
    passed: bool
    by_field: dict[str, Tally]
    mistakes: list[FieldScore]


def score_run(keys: list[dict], readings: dict[str, Reading]) -> Report:
    """Score every key. A claim with no reading counts as missing, so a half-finished run cannot pass."""
    scores = [score for key in keys for score in score_claim(key, readings.get(key["id"]))]
    critical = tally([score for score in scores if score.field in CRITICAL])
    needed = -(-critical.total * 98 // 100)  # rounded up: 118 of 120
    worst_first = {"silent": 0, "flagged": 1, "missing": 2}
    return Report(
        claims=len(keys),
        critical=critical,
        needed=needed,
        passed=critical.total > 0 and critical.right >= needed and critical.silent == 0,
        by_field={name: tally([score for score in scores if score.field == name]) for name in FIELDS},
        mistakes=sorted(
            (score for score in scores if score.outcome != "right"),
            key=lambda s: (s.field not in CRITICAL, worst_first[s.outcome], s.claim),
        ),
    )
