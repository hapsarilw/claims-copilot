"""The API. Each function below is one endpoint."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI
from fastapi.staticfiles import StaticFiles
from sqlmodel import Session, select

from . import guards, prepare, seed
from .db import engine, get_session
from .errors import RuleError, add_error_handlers
from .models import AuditEvent, Claim, ClaimField, PolicyCheck, now_utc
from .schemas import (
    AmountOut,
    AuditOut,
    CheckOut,
    ClaimOut,
    ClaimRow,
    DecisionIn,
    DecisionOut,
    DocumentOut,
    ErrorOut,
    FieldOut,
    FieldUpdate,
    ItemOut,
)

# There is no login yet, so the server names the person. It never trusts a name
# sent by the browser.
ASSESSOR = "Bima Prakoso"

DOCUMENTS = Path(__file__).resolve().parent.parent / "documents"
TITLES = {"receipt": "Receipt", "invoice": "Invoice", "summary": "Medical summary"}
NEW_STATUS = {"approve": "approved", "ask": "waiting_for_member", "refer": "referred", "reject": "rejected"}


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    seed.fill_if_empty(engine)  # runs once, when the server starts
    yield


app = FastAPI(
    title="Claims copilot",
    version="0.1.0",
    lifespan=lifespan,
    # Tells the docs, and so the TypeScript types, about our own error shape.
    responses={422: {"model": ErrorOut}},
)
app.mount("/documents", StaticFiles(directory=DOCUMENTS), name="documents")
add_error_handlers(app)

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


def add_audit(db: Session, claim_id: str, action: str, detail: str, actor: str = ASSESSOR) -> None:
    db.add(AuditEvent(claim_id=claim_id, actor=actor, action=action, detail=detail))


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
        **claim.model_dump(include={"id", "status", "lane", "lane_reason", "plan", "city", "read_by"}),
        provider=next((field.value for field in fields if field.name == "provider"), None) or "an unknown clinic",
        documents=[
            DocumentOut(page=page, title=title, url=f"/documents/{claim.id}/{page}.png") for page, title in TITLES.items()
        ],
        fields=[FieldOut(**field.model_dump(), is_open_doubt=guards.is_open_doubt(field)) for field in fields],
        open_doubts=[field.name for field in fields if guards.is_open_doubt(field)],
        checks=[CheckOut(**check.model_dump()) for check in load_checks(db, claim.id)],
        amount=AmountOut(**claim.model_dump()),
        items=[ItemOut(**line.model_dump()) for line in prepare.lines_of(claim)],
        decision=decision,
    )


@app.get("/claims")
def list_claims(db: Db) -> list[ClaimRow]:
    """Return a short row for every claim, for the claim picker."""
    names = {f.claim_id: f.value for f in db.exec(select(ClaimField).where(ClaimField.name == "member_name"))}
    claims = db.exec(select(Claim).order_by(Claim.id))
    return [ClaimRow(**claim.model_dump(), member=names.get(claim.id) or "Unknown member") for claim in claims]


@app.get("/claims/{claim_id}", responses=NOT_FOUND)
def get_claim(claim_id: str, db: Db) -> ClaimOut:
    """Return all the review screen needs in one call."""
    return to_response(db, load_claim(db, claim_id))


@app.patch("/claims/{claim_id}/fields/{name}", responses=CAN_REFUSE)
def confirm_field(claim_id: str, name: str, update: FieldUpdate, db: Db) -> ClaimOut:
    """Confirm a field, or correct it by sending a different value."""
    claim = load_claim(db, claim_id)
    guards.check_claim_is_open(claim)
    field = db.get(ClaimField, (claim_id, name))
    if field is None:
        raise RuleError(404, "field_not_found", f"There is no field called {name}.")

    old, new = field.value, guards.clean_value(field, update.value)
    field.value = new
    field.confirmed_by = ASSESSOR
    field.confirmed_at = now_utc()
    if old == new:
        add_audit(db, claim_id, "confirmed", f"{field.label}: {new}")
    else:
        add_audit(db, claim_id, "corrected", f"{field.label}: {old or 'empty'} changed to {new}")

    # A new date or total can change what is paid, so the engine works the claim out again.
    before = claim.payable
    prepare.work_out(db, claim, load_fields(db, claim_id))
    if claim.payable != before:
        add_audit(db, claim_id, "recalculated", f"Pay Rp {before:,} changed to Rp {claim.payable:,}", actor="Rules engine")
    db.commit()  # the field and its audit row are saved together, or not at all
    return to_response(db, claim)


@app.post("/claims/{claim_id}/decision", responses=CAN_REFUSE)
def decide(claim_id: str, decision: DecisionIn, db: Db) -> ClaimOut:
    """Approve, ask the member, refer to a medical adviser, or reject."""
    claim = load_claim(db, claim_id)
    guards.check_claim_is_open(claim)
    guards.check_decision(decision, load_fields(db, claim_id), load_checks(db, claim_id))

    claim.status = NEW_STATUS[decision.action]
    claim.decided_by = ASSESSOR
    claim.decided_at = now_utc()
    detail = f"Pay Rp {claim.payable:,}"
    if decision.action != "approve":
        claim.decision_reason = detail = (decision.reason or "").strip()
    if decision.action == "reject":
        claim.decision_clause = decision.clause
        detail = f"Clause {decision.clause}: {detail}"
    add_audit(db, claim_id, claim.status, detail)
    db.commit()
    return to_response(db, claim)


@app.get("/claims/{claim_id}/audit", responses=NOT_FOUND)
def get_audit(claim_id: str, db: Db) -> list[AuditOut]:
    """Return everything that happened to the claim, oldest first."""
    load_claim(db, claim_id)
    events = db.exec(select(AuditEvent).where(AuditEvent.claim_id == claim_id).order_by(AuditEvent.id))
    return [AuditOut(**event.model_dump()) for event in events]
