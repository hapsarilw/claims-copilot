"""Fills the demo database. Every name and clinic is invented.

    python -m app.seed                                        # CLM-24817 and 20 claims with practice answers
    python -m app.seed --readings data/readings/first-prompt  # the same claims, as the AI read them

Both reset the demo: every decision made so far is removed.
"""

import argparse
import sys
from pathlib import Path

from sqlalchemy import inspect
from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel

from . import prepare
from .db import engine as app_engine
from .models import AuditEvent, Claim, ClaimField
from .reader import ClaimReading
from .rules import DATA, Line, load_answer_keys
from .schemas import ReadField

CLAIM_ID = "CLM-24817"
PRACTICE = DATA / "practice"

# What the screen says about where the 14 fields came from. Answers that no AI
# gave must never look as if it did.
READ_BY = {
    "by hand": "Typed in by hand",
    "practice answers": "Practice answers, not read by AI",
    "claude-haiku-5-5": "Read by Claude Haiku 5.5",
    "claude-sonnet-5-6": "Read by Claude Sonnet 5.6",
    "claude-opus-5-6": "Read by Claude Opus 5.6",
}

# name, label, kind, critical, value, quote, page
FIELDS = [
    ("member_name", "Member name", "text", True, "Ratna Wibowo", "Nama pasien: Ratna Wibowo", "summary"),
    ("visit_date", "Visit date", "date", True, "2026-12-14", "Tanggal: 1? Des 2026", "receipt"),
    ("diagnosis", "Diagnosis", "text", True, "Dengue fever", "Diagnosis: Demam dengue", "summary"),
    ("total_billed", "Total billed", "money", True, "1250000", "Total: Rp 1.250.000", "receipt"),
    ("policy_number", "Policy number", "text", False, "CS-2048-7731", "No. polis: CS-2048-7731", "invoice"),
    ("provider", "Provider", "text", False, "Klinik Melati", "Klinik Melati", "receipt"),
    ("receipt_number", "Receipt number", "text", False, "KM-009312", "Kwitansi: KM-009312", "receipt"),
    ("invoice_number", "Invoice number", "text", False, "INV-20418", "No. faktur: INV-20418", "invoice"),
    ("billed_items", "Billed items", "text", False, "Konsultasi, Laboratorium, Obat, Vitamin", "Konsultasi, Laboratorium, Obat, Vitamin", "invoice"),
    ("diagnosis_code", "Diagnosis code", "text", False, "A90", "Kode ICD-10: A90", "summary"),
    ("tests_and_treatment", "Tests and treatment", "text", False, "NS1 dengue, Darah lengkap", "Pemeriksaan: NS1 dengue, darah lengkap", "summary"),
    ("medicines", "Medicines", "text", False, "Parasetamol, Oralit", "Terapi: Parasetamol, oralit", "summary"),
    ("doctor", "Doctor", "text", False, "dr. Intan Permata", "Dokter: dr. Intan Permata", "summary"),
    ("doctor_signature", "Doctor's signature", "text", False, "Present", "Tanda tangan dokter", "summary"),
]

DOUBTS = {
    "visit_date": "The receipt could say 14 or 19 December. Compare it with the medical summary.",
}

RECORD = prepare.ClaimRecord(plan="Care Silver", policy_start="2026-01-01", policy_end="2026-12-31", city="Makassar")
BILL = [("Konsultasi", 350_000), ("Laboratorium", 480_000), ("Obat", 295_000), ("Vitamin", 125_000)]


def add_claim(
    session: Session,
    claim_id: str,
    record: prepare.ClaimRecord,
    bill: list[tuple[str, int]],
    fields: dict[str, ReadField],
    doubts: dict[str, str],
    read_by: str,
) -> None:
    """Save one claim as the copilot prepared it, before any person has looked."""
    claim = Claim(
        id=claim_id,
        plan=record.plan,
        city=record.city,
        read_by=READ_BY.get(read_by, f"Read by {read_by}"),
        record=record.model_dump_json(),
        # The engine fills in the rest below.
        lines=prepare.LINES.dump_json([Line(label=label, amount=amount, covered=0, clause=None, result="unclear") for label, amount in bill]).decode(),
        lane="Check",
        lane_reason="",
        billed=0,
        not_covered=0,
        copay_percent=0,
        copay=0,
        payable=0,
    )
    session.add(claim)
    session.flush()  # the claim must exist before rows that point to it
    rows = [
        ClaimField(claim_id=claim_id, name=name, position=position, label=label, kind=kind, critical=critical, doubt=doubts.get(name), **fields[name].model_dump())
        for position, (name, label, kind, critical, *_) in enumerate(FIELDS)
    ]
    session.add_all(rows)
    checks = prepare.work_out(session, claim, rows)
    doubtful = f"{len(doubts)} {'field' if len(doubts) == 1 else 'fields'} in doubt"
    detail = f"{claim.read_by}. 14 fields, {checks} policy checks, {doubtful}"
    session.add(AuditEvent(claim_id=claim_id, actor="Copilot", action="prepared", detail=detail))


def add_sample_claim(session: Session) -> None:
    fields = {
        name: ReadField(value=value, quote=quote, page=page, readable=name not in DOUBTS)
        for name, _, _, _, value, quote, page in FIELDS
    }
    add_claim(session, CLAIM_ID, RECORD, BILL, fields, DOUBTS, "by hand")


def add_readings(session: Session, folder: Path) -> int:
    """Save each reading in a folder as a claim. Only the member's record comes from the answer key, never an answer."""
    added = 0
    for key in load_answer_keys():
        path = folder / f"{key['id']}.json"
        if not path.exists():
            continue
        reading = ClaimReading.model_validate_json(path.read_text(encoding="utf-8"))
        record = prepare.ClaimRecord(**key["facts"], city=key["documents"]["city"])
        bill = [(line.label, line.amount) for line in reading.lines]
        add_claim(session, key["id"], record, bill, reading.fields, reading.doubts, reading.model)
        added += 1
    return added


def fill(session: Session, folder: Path) -> int:
    add_sample_claim(session)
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
    print(f"Demo reset. {CLAIM_ID} is open again, with {count} claims from {chosen.name}.")
    if not (DATA.parent / "documents" / "SC-001").exists():
        print("Their pictures are missing. Draw them with: .venv/bin/python -m tools.make_documents")
