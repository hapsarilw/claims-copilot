"""The team lead's page: how well the copilot does, and one action for a clinic that needs attention."""

from datetime import datetime
from typing import Literal

from fastapi import APIRouter
from sqlmodel import Session, select

from . import quality
from .claims import NOT_FOUND, Db, add_audit, load_fields
from .errors import RuleError
from .models import AuditEvent, Claim, ClaimField, Message, WatchedClinic
from .people import LEAD
from .prepare import work_out
from .schemas import QualityOut, WatchIn, WatchOut
from .scoring import normal

router = APIRouter(tags=["team lead"])


def demo_rows(db: Session) -> list[quality.Row]:
    """The claims decided in this demo."""
    asked = set(db.exec(select(Message.claim_id).where(Message.kind == "asked")))
    reopened = set(db.exec(select(AuditEvent.claim_id).where(AuditEvent.action == "reopened")))
    rows = []
    for claim in db.exec(select(Claim).where(Claim.status.in_(("approved", "rejected"))).order_by(Claim.decided_at)):
        fields = load_fields(db, claim.id)
        critical = [field for field in fields if field.critical]
        waited = datetime.fromisoformat(claim.decided_at) - datetime.fromisoformat(claim.received_at)
        rows.append(
            quality.Row(
                week="This demo",
                clinic=next((field.value for field in fields if field.name == "provider"), None) or "Unknown clinic",
                days=waited.total_seconds() / 86_400,
                asked=claim.id in asked,
                reopened=claim.id in reopened,
                critical=len(critical),
                # A field reported as unreadable is not a wrong reading.
                critical_right=sum(field.read_value in (None, field.value) for field in critical),
                rejected_without_person=claim.status == "rejected" and not claim.decided_by,
            )
        )
    return rows


@router.get("/quality")
def get_quality(db: Db, source: Literal["sample", "demo"] = "sample") -> QualityOut:
    rows = quality.sample_rows() if source == "sample" else demo_rows(db)
    return quality.report(rows, source, set(db.exec(select(WatchedClinic.name))))


@router.put("/clinics/{name}/watch", responses=NOT_FOUND)
def watch(name: str, change: WatchIn, db: Db) -> WatchOut:
    """Send every open claim from a clinic to the Check lane, or stop doing so."""
    fields = [field for field in db.exec(select(ClaimField).where(ClaimField.name == "provider")) if normal(field.value or "") == normal(name)]
    if not fields and name not in {clinic for clinic, *_ in quality.SAMPLE_CLINICS}:
        raise RuleError(404, "clinic_not_found", f"There is no clinic called {name}.")

    row = db.get(WatchedClinic, name)
    if change.watched and row is None:
        db.add(WatchedClinic(name=name, by=LEAD))
    elif not change.watched and row is not None:
        db.delete(row)
    db.flush()

    changed = 0
    for field in fields:
        claim = db.get(Claim, field.claim_id)
        if claim.status != "open":
            continue  # a decision that was made is never touched
        before = claim.lane
        work_out(db, claim, load_fields(db, claim.id))
        if claim.lane != before:
            changed += 1
            add_audit(db, claim.id, "lane_changed", f"{before} to {claim.lane}: {claim.lane_reason}", actor=LEAD)
    db.commit()
    return WatchOut(name=name, watched=change.watched, claims_changed=changed)
