"""Turns a reading into a claim: what was read, plus what the insurer knows, through the rules engine.

It runs once when a claim is prepared, and again each time a person confirms or
corrects a field. The amount and the lane then always follow from the values on
the screen.
"""

import json
import re
from datetime import date
from functools import cache

from pydantic import BaseModel, TypeAdapter
from sqlmodel import Session, select

from . import guards
from .models import Claim, ClaimField, PolicyCheck
from .rules import DATA, Category, ClaimFacts, EarlierTest, Item, Line, assess, load_expected_tests
from .scoring import normal

LINES = TypeAdapter(list[Line])


class ClaimRecord(BaseModel):
    """What the insurer's own systems know about the member. It is never read from the documents."""

    plan: str
    policy_start: date
    policy_end: date
    city: str
    earlier_invoices: list[str] = []
    earlier_tests: list[EarlierTest] = []


@cache
def item_words() -> dict[Category, list[str]]:
    return json.loads((DATA / "item_words.json").read_text(encoding="utf-8"))["words"]


def category(label: str) -> Category:
    """The kind of item, from the words on the bill. No match means a person decides."""
    for kind, words in item_words().items():
        if any(re.search(rf"\b{re.escape(word)}\b", label.casefold()) for word in words):
            return kind
    return "other"


def test_names(value: str | None) -> list[str]:
    """Split a list of tests, and spell each one as the rules engine does."""
    known = {normal(name): name for names in load_expected_tests().by_diagnosis_code.values() for name in names}
    return [known.get(normal(part), part.strip()) for part in (value or "").split(",") if part.strip()]


def as_date(value: str | None) -> date | None:
    try:
        return date.fromisoformat(value or "")
    except ValueError:
        return None


def as_amount(value: str | None) -> int | None:
    return int(value) if value and value.isascii() and value.isdigit() else None


def lines_of(claim: Claim) -> list[Line]:
    return LINES.validate_json(claim.lines)


def facts(claim: Claim, fields: list[ClaimField]) -> ClaimFacts:
    record = ClaimRecord.model_validate_json(claim.record)
    value = {field.name: field.value for field in fields}
    doubts = [field for field in fields if guards.is_open_doubt(field)]
    return ClaimFacts(
        **record.model_dump(exclude={"city"}),
        visit_date=as_date(value["visit_date"]),
        diagnosis_code=value["diagnosis_code"] or "",
        invoice_number=value["invoice_number"],
        items=[Item(label=line.label, amount=line.amount, category=category(line.label)) for line in lines_of(claim)],
        receipt_total=as_amount(value["total_billed"]),
        tests=test_names(value["tests_and_treatment"]),
        unreadable=[field.name for field in doubts if not field.readable],
        to_check=[field.name for field in doubts if field.readable],
    )


def work_out(db: Session, claim: Claim, fields: list[ClaimField]) -> int:
    """Run the rules engine on the claim as it stands now. Returns how many clauses were checked."""
    result = assess(facts(claim, fields))
    claim.lane, claim.lane_reason = result.lane, result.lane_reason
    claim.lines = LINES.dump_json(result.lines).decode()
    for name, value in result.amount.model_dump().items():
        setattr(claim, name, value)

    for check in db.exec(select(PolicyCheck).where(PolicyCheck.claim_id == claim.id)):
        db.delete(check)
    db.flush()  # the old checks must be gone before new ones take the same place
    for check in result.checks:
        db.add(PolicyCheck(claim_id=claim.id, **check.model_dump()))
    return len(result.checks)
