"""What every endpoint shares: finding a claim, adding to its record, and shaping the answer for the screen."""

from pathlib import Path
from typing import Annotated

from fastapi import Depends
from sqlmodel import Session, select

from . import guards, prepare
from .db import get_session
from .errors import RuleError
from .models import AuditEvent, Claim, ClaimField, Message, PolicyCheck
from .people import ASSESSOR
from .schemas import AmountOut, CheckOut, ClaimOut, DecisionOut, DocumentOut, ErrorOut, FieldOut, ItemOut, MessageOut

BACKEND = Path(__file__).resolve().parent.parent
DOCUMENTS = BACKEND / "documents"  # the sample claims
UPLOADS = BACKEND / "uploads"  # photos sent by members; never in git
TITLES = {"receipt": "Receipt", "invoice": "Invoice", "summary": "Medical summary"}

# FastAPI sees this type and passes a database session to the endpoint.
Db = Annotated[Session, Depends(get_session)]
NOT_FOUND = {404: {"model": ErrorOut}}
CAN_REFUSE = {404: {"model": ErrorOut}, 409: {"model": ErrorOut}}


def load_claim(db: Session, claim_id: str) -> Claim:
    claim = db.get(Claim, claim_id)
    if claim is None:
        raise RuleError(404, "claim_not_found", f"There is no claim {claim_id}.")
    return claim


def load_fields(db: Session, claim_id: str) -> list[ClaimField]:
    return list(db.exec(select(ClaimField).where(ClaimField.claim_id == claim_id).order_by(ClaimField.position)))


def load_checks(db: Session, claim_id: str) -> list[PolicyCheck]:
    return list(db.exec(select(PolicyCheck).where(PolicyCheck.claim_id == claim_id).order_by(PolicyCheck.clause)))


def load_messages(db: Session, claim_id: str) -> list[Message]:
    return list(db.exec(select(Message).where(Message.claim_id == claim_id).order_by(Message.id)))


def folder(claim_id: str) -> Path:
    """Where the pictures of a claim are. Only call it with the id of a claim that exists."""
    return UPLOADS / claim_id if (UPLOADS / claim_id).is_dir() else DOCUMENTS / claim_id


def add_audit(db: Session, claim_id: str, action: str, detail: str, actor: str = ASSESSOR) -> None:
    db.add(AuditEvent(claim_id=claim_id, actor=actor, action=action, detail=detail))


def add_message(db: Session, claim_id: str, kind: str, text: str, author: str = ASSESSOR) -> None:
    db.add(Message(claim_id=claim_id, author=author, kind=kind, text=text))


def back_to_assessor(claim: Claim) -> None:
    """Open the claim for a new decision. The earlier one stays in the record."""
    claim.status = "open"
    claim.decided_by = claim.decided_at = claim.decision_clause = claim.decision_reason = None
    claim.questioned = False


def to_response(db: Session, claim: Claim) -> ClaimOut:
    fields = load_fields(db, claim.id)
    decision = None
    if claim.decided_by and claim.decided_at:
        decision = DecisionOut(
            decided_by=claim.decided_by,
            decided_at=claim.decided_at,
            clause=claim.decision_clause,
            reason=claim.decision_reason,
        )
    return ClaimOut(
        **claim.model_dump(include={"id", "status", "lane", "lane_reason", "plan", "city", "read_by", "received_at", "questioned"}),
        provider=next((field.value for field in fields if field.name == "provider"), None) or "an unknown clinic",
        documents=[
            DocumentOut(page=page, title=title, url=f"/claims/{claim.id}/documents/{page}") for page, title in TITLES.items()
        ],
        fields=[FieldOut(**field.model_dump(), is_open_doubt=guards.is_open_doubt(field)) for field in fields],
        open_doubts=[field.name for field in fields if guards.is_open_doubt(field)],
        checks=[CheckOut(**check.model_dump()) for check in load_checks(db, claim.id)],
        amount=AmountOut(**claim.model_dump()),
        items=[ItemOut(**line.model_dump()) for line in prepare.lines_of(claim)],
        messages=[MessageOut(**message.model_dump()) for message in load_messages(db, claim.id)],
        medical=prepare.medical(claim, fields),
        decision=decision,
    )
