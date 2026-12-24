"""The medical adviser's page: one question with its evidence. The adviser advises, and the assessor still decides."""

from fastapi import APIRouter
from sqlmodel import select

from . import guards
from .claims import CAN_REFUSE, Db, add_audit, add_message, back_to_assessor, load_claim, to_response
from .errors import RuleError
from .models import Claim
from .people import ADVISER
from .schemas import AdviceIn, ClaimOut, ReferralRow

router = APIRouter(tags=["adviser"])

ANSWERS = {"necessary": "Yes, it was necessary", "not_necessary": "No, it was not necessary", "more_information": "More information is needed"}


@router.get("/referrals")
def referrals(db: Db) -> list[ReferralRow]:
    """Return the questions that wait for an answer, the oldest first."""
    waiting = db.exec(select(Claim).where(Claim.status == "referred").order_by(Claim.decided_at))
    return [ReferralRow(id=c.id, question=c.decision_reason or "", sent_by=c.decided_by or "", sent_at=c.decided_at or "") for c in waiting]


@router.post("/claims/{claim_id}/advice", responses=CAN_REFUSE)
def advise(claim_id: str, advice: AdviceIn, db: Db) -> ClaimOut:
    """Answer the question and give the claim back to the assessor."""
    claim = load_claim(db, claim_id)
    if claim.status != "referred":
        raise RuleError(409, "not_referred", "This claim is not waiting for medical advice.")
    text = f"{ANSWERS[advice.answer]}. {guards.clean_text(advice.reason, 'Write a reason for the record.')}"
    back_to_assessor(claim)
    add_message(db, claim_id, "advised", text, ADVISER)
    add_audit(db, claim_id, "advised", text, actor=ADVISER)
    db.commit()
    return to_response(db, claim)
