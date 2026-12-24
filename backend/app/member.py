"""The member's pages: send a claim, follow it, answer a question and question a decision.

A member only ever sees their own claims, and never the lane, the doubts or what
the staff wrote to each other.
"""

import re
from datetime import datetime, timedelta

from fastapi import APIRouter, UploadFile
from sqlmodel import Session, select

from . import claims, guards
from .claims import CAN_REFUSE, NOT_FOUND, TITLES, Db, add_audit, add_message, back_to_assessor, load_checks, load_claim
from .errors import RuleError
from .models import Claim, ClaimField
from .people import MEMBER
from .prepare import ClaimRecord, lines_of, new_claim
from .schemas import Deduction, MemberClaim, MessageIn

router = APIRouter(prefix="/member", tags=["member"])

MOST_BYTES = 5_000_000  # for one photo; the browser makes them smaller than this
STATUS = {"received": "received", "open": "checking", "referred": "checking", "waiting_for_member": "needs_reply"}


def own_claim(db: Session, claim_id: str) -> Claim:
    claim = load_claim(db, claim_id)
    if claim.sent_by != MEMBER.name:  # the same answer as for a claim that does not exist
        raise RuleError(404, "claim_not_found", f"There is no claim {claim_id}.")
    return claim


def next_working_day(moment: str) -> str:
    day = datetime.fromisoformat(moment).date() + timedelta(days=1)
    while day.weekday() >= 5:
        day += timedelta(days=1)
    return day.isoformat()


def for_member(db: Session, claim: Claim) -> MemberClaim:
    decided = claim.status in ("approved", "rejected")
    lines = [line for line in lines_of(claim) if line.covered < line.amount] if decided else []
    parts = [Deduction(label=f"{line.label}, not covered", amount=line.amount - line.covered) for line in lines]
    if claim.copay:
        parts.append(Deduction(label=f"Your {claim.copay_percent}% share", amount=claim.copay))
    if claim.over_limit:
        parts.append(Deduction(label="Above the limit for one visit", amount=claim.over_limit))
    texts = {check.clause: check.clause_text for check in load_checks(db, claim.id)}
    clauses = sorted({line.clause for line in lines if line.clause} | ({"4.3"} if claim.over_limit else set()))
    provider = db.get(ClaimField, (claim.id, "provider"))
    return MemberClaim(
        id=claim.id,
        status=STATUS.get(claim.status, claim.status),
        provider=provider.value if provider else None,
        received_at=claim.received_at,
        decided_at=claim.decided_at if decided else None,
        decided_by=claim.decided_by if decided else None,
        billed=claim.billed if decided else 0,
        deductions=parts if claim.status == "approved" else [],
        payable=claim.payable if claim.status == "approved" else 0,
        notes=[f"{texts[clause].rstrip('.')} (clause {clause})." for clause in clauses if clause in texts] if claim.status == "approved" else [],
        question=claim.decision_reason if claim.status == "waiting_for_member" else None,
        reason=claim.decision_reason if claim.status == "rejected" else None,
        expected_on=next_working_day(claim.decided_at) if claim.status == "approved" and claim.decided_at and claim.payable else None,
        account_ending=MEMBER.account_ending,
        questioned=claim.questioned,
    )


def next_number(db: Session) -> str:
    """One more than the highest number so far, counting photos that are still on disk."""
    names = [*db.exec(select(Claim.id)), *(path.name for path in claims.UPLOADS.glob("CLM-*"))]
    return f"CLM-{max(int(name[4:]) for name in names if re.fullmatch(r'CLM-\d+', name)) + 1}"


@router.get("/claims")
def my_claims(db: Db) -> list[MemberClaim]:
    mine = db.exec(select(Claim).where(Claim.sent_by == MEMBER.name).order_by(Claim.received_at.desc()))
    return [for_member(db, claim) for claim in mine]


@router.post("/claims", status_code=201)
def send_claim(receipt: UploadFile, invoice: UploadFile, summary: UploadFile, db: Db) -> MemberClaim:
    """Accept the three photos. They wait until an assessor has them read."""
    pictures = {}
    for page, upload in zip(TITLES, (receipt, invoice, summary), strict=True):
        picture = upload.file.read(MOST_BYTES + 1)  # never read more than needed to refuse it
        pictures[f"{page}.{guards.check_picture(TITLES[page].lower(), picture, MOST_BYTES)}"] = picture

    earlier = select(ClaimField.value).join(Claim).where(
        Claim.sent_by == MEMBER.name, Claim.status != "rejected", ClaimField.name == "invoice_number"
    )  # fmt: skip
    record = ClaimRecord(**MEMBER.model_dump(), earlier_invoices=[number for number in db.exec(earlier) if number])
    claim = new_claim(next_number(db), record, sent_by=MEMBER.name)
    db.add(claim)
    db.flush()  # a number that is taken fails here, before any photo is written
    add_audit(db, claim.id, "received", "Three photos from the member", actor=MEMBER.name)
    place = claims.UPLOADS / claim.id
    place.mkdir(parents=True)
    for name, picture in pictures.items():
        (place / name).write_bytes(picture)
    db.commit()
    return for_member(db, claim)


@router.get("/claims/{claim_id}", responses=NOT_FOUND)
def my_claim(claim_id: str, db: Db) -> MemberClaim:
    return for_member(db, own_claim(db, claim_id))


@router.post("/claims/{claim_id}/messages", responses=CAN_REFUSE)
def write(claim_id: str, message: MessageIn, db: Db) -> MemberClaim:
    """Answer the assessor's question, or question a decision."""
    claim = own_claim(db, claim_id)
    text = guards.clean_text(message.text)
    if claim.status == "waiting_for_member":
        back_to_assessor(claim)
        add_message(db, claim_id, "replied", text, MEMBER.name)
        add_audit(db, claim_id, "replied", text, actor=MEMBER.name)
    elif claim.status in ("approved", "rejected") and not claim.questioned:
        claim.questioned = True
        add_message(db, claim_id, "questioned", text, MEMBER.name)
        add_audit(db, claim_id, "questioned", text, actor=MEMBER.name)
    else:
        raise RuleError(409, "nothing_to_answer", "There is nothing to answer on this claim right now.")
    db.commit()
    return for_member(db, claim)
