"""The API. Each function below is one endpoint for the assessor. The other people have their own files."""

import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

import anthropic
from fastapi import Depends, FastAPI
from fastapi.responses import FileResponse
from sqlmodel import Session, select

from . import adviser, guards, member, prepare, reader, seed, team
from .claims import (
    BACKEND,
    CAN_REFUSE,
    NOT_FOUND,
    Db,
    add_audit,
    add_message,
    back_to_assessor,
    folder,
    load_checks,
    load_claim,
    load_fields,
    to_response,
)
from .db import engine
from .errors import RuleError, add_error_handlers
from .models import AuditEvent, Claim, ClaimField, now_utc
from .people import ASSESSOR
from .schemas import AuditOut, ClaimOut, ClaimRow, DecisionIn, ErrorOut, FieldUpdate, ItemUpdate, Page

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
app.include_router(member.router)
app.include_router(adviser.router)
app.include_router(team.router)
add_error_handlers(app)


@app.get("/claims")
def list_claims(db: Db) -> list[ClaimRow]:
    """Return every claim for the queue, the longest wait first."""
    names = {f.claim_id: f.value for f in db.exec(select(ClaimField).where(ClaimField.name == "member_name"))}
    claims = db.exec(select(Claim).order_by(Claim.received_at, Claim.id))
    return [ClaimRow(**claim.model_dump(), member=names.get(claim.id) or claim.sent_by or "Unknown member") for claim in claims]


@app.get("/claims/{claim_id}", responses=NOT_FOUND)
def get_claim(claim_id: str, db: Db) -> ClaimOut:
    """Return all the review screen needs in one call."""
    return to_response(db, load_claim(db, claim_id))


@app.get("/claims/{claim_id}/documents/{page}", responses=NOT_FOUND, response_class=FileResponse)
def get_document(claim_id: str, page: Page, db: Db) -> Path:
    """Return the picture of one page."""
    path = reader.find_page(folder(load_claim(db, claim_id).id), page)
    if not path.exists():
        raise RuleError(404, "no_picture", "This picture is missing. Draw the samples with tools.make_documents.")
    return path


def get_reader() -> anthropic.Anthropic:
    reader.load_env(BACKEND / ".env")
    return anthropic.Anthropic()


reading: set[str] = set()  # claims being read right now, so a double click does not pay twice
one_at_a_time = threading.Lock()


@app.post("/claims/{claim_id}/prepare", responses=CAN_REFUSE | {502: {"model": ErrorOut}})
def prepare_claim(claim_id: str, db: Db, client: Annotated[anthropic.Anthropic, Depends(get_reader)]) -> ClaimOut:
    """Read the documents with AI and run the rules engine. This costs money. A claim that was already read stays as it is."""
    claim = load_claim(db, claim_id)
    if claim.status != "received":
        return to_response(db, claim)
    with one_at_a_time:
        if claim_id in reading:
            raise RuleError(409, "being_read", "This claim is being read already.")
        reading.add(claim_id)
    try:
        db.refresh(claim)  # another request may have finished reading it a moment ago
        if claim.status != "received":
            return to_response(db, claim)
        result = reader.read_claim(client, folder(claim_id), reader.Spent())
        bill = [(line.label, line.amount) for line in result.lines]
        prepare.save_reading(db, claim, bill, result.fields, result.doubts, result.model)
        db.commit()
    except reader.ReadError as error:
        raise RuleError(502, "not_read", f"The documents could not be read: {error}.") from error
    except (anthropic.AnthropicError, TypeError) as error:
        if message := reader.trouble(error):
            raise RuleError(502, "ai_unavailable", message) from error
        raise
    finally:
        reading.discard(claim_id)
    return to_response(db, claim)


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

    recalculate(db, claim)
    db.commit()  # the field and its audit row are saved together, or not at all
    return to_response(db, claim)


def recalculate(db: Session, claim: Claim) -> None:
    """A corrected value can change what is paid, so the engine works the claim out again."""
    before = claim.payable
    prepare.work_out(db, claim, load_fields(db, claim.id))
    if claim.payable != before:
        add_audit(db, claim.id, "recalculated", f"Pay Rp {before:,} changed to Rp {claim.payable:,}", actor="Rules engine")


@app.patch("/claims/{claim_id}/items/{number}", responses=CAN_REFUSE)
def correct_item(claim_id: str, number: int, update: ItemUpdate, db: Db) -> ClaimOut:
    """Correct the amount of one billed item. Items are counted from 0, in the order of the invoice."""
    claim = load_claim(db, claim_id)
    guards.check_claim_is_open(claim)
    old = prepare.correct_item(claim, load_fields(db, claim_id), number, update.amount)
    if old is None:
        raise RuleError(404, "item_not_found", "There is no such item on this claim.")
    if old.amount != update.amount:
        add_audit(db, claim_id, "corrected", f"{old.label}: Rp {old.amount:,} changed to Rp {update.amount:,}")
        recalculate(db, claim)
    db.commit()
    return to_response(db, claim)


@app.post("/claims/{claim_id}/decision", responses=CAN_REFUSE)
def decide(claim_id: str, decision: DecisionIn, db: Db) -> ClaimOut:
    """Approve, ask the member, refer to a medical adviser, or reject."""
    claim = load_claim(db, claim_id)
    guards.check_claim_is_open(claim)
    guards.check_decision(decision, load_fields(db, claim_id), load_checks(db, claim_id), claim.payable)

    claim.status = NEW_STATUS[decision.action]
    claim.decided_by = ASSESSOR
    claim.decided_at = now_utc()
    detail = f"Pay Rp {claim.payable:,}"
    if decision.action != "approve":
        claim.decision_reason = detail = (decision.reason or "").strip()
    if decision.action == "reject":
        claim.decision_clause = decision.clause
        detail = f"Clause {decision.clause}: {detail}"
    if decision.action in ("ask", "refer"):
        add_message(db, claim_id, "asked" if decision.action == "ask" else "referred", detail)
    add_audit(db, claim_id, claim.status, detail)
    db.commit()
    return to_response(db, claim)


@app.post("/claims/{claim_id}/reopen", responses=CAN_REFUSE)
def reopen(claim_id: str, db: Db) -> ClaimOut:
    """Look at a decision again, after the member questioned it."""
    claim = load_claim(db, claim_id)
    if not claim.questioned:
        raise RuleError(409, "not_questioned", "Only a decision the member questioned can be opened again.")
    back_to_assessor(claim)
    add_audit(db, claim_id, "reopened", "The member questioned the decision")
    db.commit()
    return to_response(db, claim)


@app.get("/claims/{claim_id}/audit", responses=NOT_FOUND)
def get_audit(claim_id: str, db: Db) -> list[AuditOut]:
    """Return everything that happened to the claim, oldest first."""
    load_claim(db, claim_id)
    events = db.exec(select(AuditEvent).where(AuditEvent.claim_id == claim_id).order_by(AuditEvent.id))
    return [AuditOut(**event.model_dump()) for event in events]
