"""Turns a reading into a claim: what was read, plus what the insurer knows, through the rules engine.

It runs once when a claim is prepared, and again each time a person confirms or
corrects a field. The amount and the lane then always follow from the values on
the screen.
"""

import json
import re
from datetime import date, timedelta
from functools import cache

from pydantic import BaseModel, TypeAdapter
from sqlmodel import Session, select

from . import guards
from .models import AuditEvent, Claim, ClaimField, PolicyCheck, WatchedClinic, now_utc
from .rules import DATA, Category, ClaimFacts, EarlierTest, Item, Line, assess, load_expected_tests, load_policy, total_problem
from .schemas import MedicalOut, ReadField
from .scoring import normal

LINES = TypeAdapter(list[Line])

# name, label, kind, critical: the 14 fields in the order of the screen
LAYOUT = [
    ("member_name", "Member name", "text", True),
    ("visit_date", "Visit date", "date", True),
    ("diagnosis", "Diagnosis", "text", True),
    ("total_billed", "Total billed", "money", True),
    ("policy_number", "Policy number", "text", False),
    ("provider", "Provider", "text", False),
    ("receipt_number", "Receipt number", "text", False),
    ("invoice_number", "Invoice number", "text", False),
    ("billed_items", "Billed items", "text", False),
    ("diagnosis_code", "Diagnosis code", "text", False),
    ("tests_and_treatment", "Tests and treatment", "text", False),
    ("medicines", "Medicines", "text", False),
    ("doctor", "Doctor", "text", False),
    ("doctor_signature", "Doctor's signature", "text", False),
]

# What the screen says about where the 14 fields came from. Answers that no AI
# gave must never look as if it did.
READ_BY = {
    "by hand": "Typed in by hand",
    "practice answers": "Practice answers, not read by AI",
    "claude-haiku-5-5": "Read by Claude Haiku 5.5",
    "claude-sonnet-5-6": "Read by Claude Sonnet 5.6",
    "claude-opus-5-6": "Read by Claude Opus 5.6",
}


class ClaimRecord(BaseModel):
    """What the insurer's own systems know about the member. It is never read from the documents."""

    plan: str
    policy_start: date
    policy_end: date
    city: str = ""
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


def split_tests(value: str | None) -> list[str]:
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


def facts(claim: Claim, fields: list[ClaimField], watched: list[str]) -> ClaimFacts:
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
        tests=split_tests(value["tests_and_treatment"]),
        vitamin_prescribed=any(category(name) == "vitamin" for name in (value["medicines"] or "").split(",")),
        unreadable=[field.name for field in doubts if not field.readable],
        to_check=[field.name for field in doubts if field.readable],
        watched_clinic=next((name for name in watched if normal(name) == normal(value["provider"] or "")), None),
    )


def medical(claim: Claim, fields: list[ClaimField]) -> list[MedicalOut]:
    """The tests a medical adviser may be asked about, with the same test claimed earlier if there is one."""
    if not fields:
        return []
    known, limit = facts(claim, fields, []), load_policy().repeat_test_days
    usual = load_expected_tests().by_diagnosis_code.get(known.diagnosis_code, [])
    rows = []
    for test in known.tests:
        days = [(known.visit_date - e.on).days for e in known.earlier_tests if e.name == test] if known.visit_date else []
        near = min((d for d in days if 0 < d <= limit), default=None)
        rows.append(
            MedicalOut(
                test=test,
                on=known.visit_date.isoformat() if known.visit_date else None,
                earlier_on=(known.visit_date - timedelta(days=near)).isoformat() if near else None,
                days=near,
                usual=test in usual,
            )
        )
    return rows


def work_out(db: Session, claim: Claim, fields: list[ClaimField]) -> int:
    """Run the rules engine on the claim as it stands now. Returns how many clauses were checked."""
    result = assess(facts(claim, fields, list(db.exec(select(WatchedClinic.name)))))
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


def correct_item(claim: Claim, fields: list[ClaimField], number: int, amount: int) -> Line | None:
    """Change the amount of one billed item. Returns the line as it was, or None when there is no such item."""
    lines = lines_of(claim)
    if not 0 <= number < len(lines):
        return None
    before = lines[number]
    lines[number] = before.model_copy(update={"amount": amount})
    claim.lines = LINES.dump_json(lines).decode()

    # An open doubt about the total names two amounts, and one of them just changed.
    total = next(field for field in fields if field.name == "total_billed")
    printed = as_amount(total.value)
    if guards.is_open_doubt(total) and total.readable and printed is not None and (total.doubt or "").startswith("The total "):
        total.doubt = total_problem(printed, sum(line.amount for line in lines))
    return before


def new_claim(claim_id: str, record: ClaimRecord, sent_by: str = "") -> Claim:
    """A claim whose documents nobody has read yet."""
    return Claim(
        id=claim_id, status="received", plan=record.plan, city=record.city, read_by="", record=record.model_dump_json(),
        lines="[]", sent_by=sent_by, lane="Check", lane_reason="the documents have not been read yet",
        billed=0, not_covered=0, copay_percent=0, copay=0, payable=0,
    )  # fmt: skip


def save_reading(
    db: Session, claim: Claim, bill: list[tuple[str, int]], fields: dict[str, ReadField], doubts: dict[str, str], read_by: str, at: str | None = None
) -> None:
    """Add what was read to a new claim, and open it for the assessor. `at` is only for sample claims from the past."""
    claim.status = "open"
    claim.read_by = READ_BY.get(read_by, f"Read by {read_by}")
    # The engine fills in what is covered.
    claim.lines = LINES.dump_json([Line(label=label, amount=amount, covered=0, clause=None, result="unclear") for label, amount in bill]).decode()
    db.add(claim)
    db.flush()  # the claim must exist before rows that point to it
    rows = [
        ClaimField(
            claim_id=claim.id, name=name, position=position, label=label, kind=kind, critical=critical,
            doubt=doubts.get(name), read_value=fields[name].value, **fields[name].model_dump(),
        )
        for position, (name, label, kind, critical) in enumerate(LAYOUT)
    ]  # fmt: skip
    db.add_all(rows)
    checks = work_out(db, claim, rows)
    doubtful = f"{len(doubts)} {'field' if len(doubts) == 1 else 'fields'} in doubt"
    db.add(AuditEvent(claim_id=claim.id, at=at or now_utc(), actor="Copilot", action="prepared", detail=f"{claim.read_by}. 14 fields, {checks} policy checks, {doubtful}"))
