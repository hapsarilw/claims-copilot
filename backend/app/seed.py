"""Fills the demo database. Every name and clinic is invented.

    python -m app.seed                                        # CLM-24817 and 20 claims with practice answers
    python -m app.seed --readings data/readings/first-prompt  # the same claims, as the AI read them

Both reset the demo: every decision and every photo sent so far is removed.
"""

import argparse
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import inspect
from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel

from . import prepare
from .db import engine as app_engine
from .models import AuditEvent, Claim, Message
from .people import ASSESSOR, MEMBER
from .reader import ClaimReading
from .rules import DATA, load_answer_keys
from .schemas import ReadField

CLAIM_ID = "CLM-24817"
PRACTICE = DATA / "practice"

# value, quote, page
FIELDS = {
    "member_name": ("Ratna Wibowo", "Nama pasien: Ratna Wibowo", "summary"),
    "visit_date": ("2026-12-14", "Tanggal: 1? Des 2026", "receipt"),
    "diagnosis": ("Dengue fever", "Diagnosis: Demam dengue", "summary"),
    "total_billed": ("1250000", "Total: Rp 1.250.000", "receipt"),
    "policy_number": ("CS-2048-7731", "No. polis: CS-2048-7731", "invoice"),
    "provider": ("Klinik Melati", "Klinik Melati", "receipt"),
    "receipt_number": ("KM-009312", "Kwitansi: KM-009312", "receipt"),
    "invoice_number": ("INV-20418", "No. faktur: INV-20418", "invoice"),
    "billed_items": ("Konsultasi, Laboratorium, Obat, Vitamin", "Konsultasi, Laboratorium, Obat, Vitamin", "invoice"),
    "diagnosis_code": ("A90", "Kode ICD-10: A90", "summary"),
    "tests_and_treatment": ("NS1 dengue, Darah lengkap", "Pemeriksaan: NS1 dengue, darah lengkap", "summary"),
    "medicines": ("Parasetamol, Oralit", "Terapi: Parasetamol, oralit", "summary"),
    "doctor": ("dr. Intan Permata", "Dokter: dr. Intan Permata", "summary"),
    "doctor_signature": ("Present", "Tanda tangan dokter", "summary"),
}

# The same clause that refuses the vitamins on CLM-24817 covers them here: the member
# has a diagnosed deficiency, and the medical summary prescribes them.
DEFICIENCY_ID = "CLM-24816"
DEFICIENCY = {
    "member_name": ("Dewi Kartika", "Nama pasien: Dewi Kartika", "summary"),
    "visit_date": ("2026-12-10", "Tanggal: 10 Des 2026", "receipt"),
    "diagnosis": ("Anemia defisiensi besi", "Diagnosis: Anemia defisiensi besi", "summary"),
    "total_billed": ("575000", "Total: Rp 575.000", "receipt"),
    "policy_number": ("CS-3310-4582", "No. polis: CS-3310-4582", "invoice"),
    "provider": ("Klinik Cempaka", "Klinik Cempaka", "receipt"),
    "receipt_number": ("C-771204", "Kwitansi: C-771204", "receipt"),
    "invoice_number": ("INV-20377", "No. faktur: INV-20377", "invoice"),
    "billed_items": ("Konsultasi dokter umum, Darah lengkap, Suplemen zat besi", "Konsultasi dokter umum, Darah lengkap, Suplemen zat besi", "invoice"),
    "diagnosis_code": ("D50.9", "Kode ICD-10: D50.9", "summary"),
    "tests_and_treatment": ("Darah lengkap", "Pemeriksaan: Darah lengkap", "summary"),
    "medicines": ("Suplemen zat besi", "Terapi: Suplemen zat besi", "summary"),
    "doctor": ("dr. Sinta Maharani", "Dokter: dr. Sinta Maharani", "summary"),
    "doctor_signature": ("Present", "Tanda tangan dokter", "summary"),
}
DEFICIENCY_RECORD = prepare.ClaimRecord(plan="Care Silver", policy_start="2026-01-01", policy_end="2026-12-31", city="Yogyakarta")
DEFICIENCY_BILL = [("Konsultasi dokter umum", 250_000), ("Darah lengkap", 145_000), ("Suplemen zat besi", 180_000)]

DOUBTS = {
    "visit_date": "The receipt could say 14 or 19 December. Compare it with the medical summary.",
}

RECORD = prepare.ClaimRecord(**MEMBER.model_dump(), city="Makassar")
BILL = [("Konsultasi", 350_000), ("Laboratorium", 480_000), ("Obat", 295_000), ("Vitamin", 125_000)]


def hours_ago(hours: float) -> str:
    return (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat(timespec="seconds")


def add_sample_claim(session: Session) -> None:
    fields = {name: ReadField(value=value, quote=quote, page=page, readable=name not in DOUBTS) for name, (value, quote, page) in FIELDS.items()}
    claim = prepare.new_claim(CLAIM_ID, RECORD, sent_by=MEMBER.name)
    claim.received_at = hours_ago(6)
    prepare.save_reading(session, claim, BILL, fields, DOUBTS, "by hand", claim.received_at)


def add_deficiency_claim(session: Session) -> None:
    fields = {name: ReadField(value=value, quote=quote, page=page, readable=True) for name, (value, quote, page) in DEFICIENCY.items()}
    claim = prepare.new_claim(DEFICIENCY_ID, DEFICIENCY_RECORD)
    claim.received_at = hours_ago(5.8)
    prepare.save_reading(session, claim, DEFICIENCY_BILL, fields, {}, "by hand", claim.received_at)


def add_readings(session: Session, folder: Path) -> int:
    """Save each reading in a folder as a claim. Only the member's record comes from the answer key, never an answer."""
    added = 0
    referred = False
    for key in load_answer_keys():
        path = folder / f"{key['id']}.json"
        if not path.exists():
            continue
        reading = ClaimReading.model_validate_json(path.read_text(encoding="utf-8"))
        claim = prepare.new_claim(key["id"], prepare.ClaimRecord(**key["facts"], city=key["documents"]["city"]))
        claim.received_at = hours_ago(max(0.2, 5.6 - 0.27 * added))  # so the queue has different waits
        bill = [(line.label, line.amount) for line in reading.lines]
        prepare.save_reading(session, claim, bill, reading.fields, reading.doubts, reading.model, claim.received_at)
        if claim.lane == "Refer" and not referred:
            referred = True
            refer_sample(session, claim)
        added += 1
    return added


def refer_sample(session: Session, claim: Claim) -> None:
    """Send one claim to the medical adviser, so that page has something to show."""
    question = f"{claim.lane_reason[0].upper()}{claim.lane_reason[1:]}. Was it medically necessary?"
    claim.status, claim.decision_reason = "referred", question
    claim.decided_by, claim.decided_at = ASSESSOR, hours_ago(0.5)
    session.add(Message(claim_id=claim.id, at=claim.decided_at, author=ASSESSOR, kind="referred", text=question))
    session.add(AuditEvent(claim_id=claim.id, at=claim.decided_at, actor=ASSESSOR, action="referred", detail=question))


def fill(session: Session, folder: Path) -> int:
    add_sample_claim(session)
    add_deficiency_claim(session)
    added = add_readings(session, folder)
    session.commit()
    return added


def check_columns(engine: Engine) -> None:
    """Say what to do when the database is from an earlier version, instead of failing on a missing column."""
    found = inspect(engine)
    for table in SQLModel.metadata.sorted_tables:
        if found.has_table(table.name) and {c.name for c in table.columns} - {c["name"] for c in found.get_columns(table.name)}:
            raise SystemExit("claims.db is from an earlier version. Reset the demo with: .venv/bin/python -m app.seed")


def fill_if_empty(engine: Engine, folder: Path = PRACTICE) -> None:
    check_columns(engine)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        if session.get(Claim, CLAIM_ID) is None:
            fill(session, folder)


def reset(engine: Engine, folder: Path = PRACTICE) -> int:
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        return fill(session, folder)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Reset the demo database.")
    parser.add_argument("--readings", type=Path, default=PRACTICE, help="folder with readings, such as data/readings/first-prompt")
    chosen = parser.parse_args().readings
    if not any(chosen.glob("SC-*.json")):
        sys.exit(f"{chosen} has no readings.")
    count = reset(app_engine, chosen)
    shutil.rmtree(DATA.parent / "uploads", ignore_errors=True)  # photos of claims that no longer exist
    print(f"Demo reset. {CLAIM_ID} is open again, with {DEFICIENCY_ID} and {count} claims from {chosen.name}.")
    if not (DATA.parent / "documents" / "SC-001").exists():
        print("Their pictures are missing. Draw them with: .venv/bin/python -m tools.make_documents")
