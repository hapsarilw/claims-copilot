"""One sample claim, typed in by hand. Every name and clinic is invented.

Run `python -m app.seed` to reset the demo to its starting point.
"""

from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel

from .db import engine as app_engine
from .models import AuditEvent, Claim, ClaimField, PolicyCheck

CLAIM_ID = "CLM-24817"


def sample_claim() -> Claim:
    return Claim(
        id=CLAIM_ID,
        lane="Check",
        lane_reason="the receipt date is hard to read",
        plan="Care Silver",
        provider="Klinik Melati",
        city="Makassar",
        # Worked out by hand this week. The rules engine takes over in week 2.
        billed=1_250_000,
        not_covered=125_000,
        copay_percent=5,
        copay=56_250,
        payable=1_068_750,
    )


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
    ("billed_items", "Billed items", "text", False, "Consultation, laboratory, medicine, vitamins", "Konsultasi, Laboratorium, Obat, Vitamin", "invoice"),
    ("diagnosis_code", "Diagnosis code", "text", False, "A90", "Kode ICD-10: A90", "summary"),
    ("tests_and_treatment", "Tests and treatment", "text", False, "Dengue NS1 test, complete blood count", "Pemeriksaan: NS1 dengue, darah lengkap", "summary"),
    ("medicines", "Medicines", "text", False, "Paracetamol, oral rehydration salts", "Terapi: Parasetamol, oralit", "summary"),
    ("doctor", "Doctor", "text", False, "dr. Intan Permata", "Dokter: dr. Intan Permata", "summary"),
    ("doctor_signature", "Doctor's signature", "text", False, "Present", "Tanda tangan dokter", "summary"),
]

DOUBTS = {
    "visit_date": "The receipt could say 14 or 19 December. Compare it with the medical summary.",
}

# clause, result, summary, clause text
CHECKS = [
    ("2.1", "pass", "Policy was active on the visit date.", "Benefits are paid only for treatment received while the policy is active."),
    ("4.3", "pass", "Bill is under the Rp 1,500,000 limit per visit.", "Outpatient benefits are limited to Rp 1,500,000 per visit."),
    ("5.1", "pass", "Lab tests match the diagnosis.", "Laboratory tests are covered when they relate to the diagnosis."),
    ("7.2", "fail", "Vitamins, Rp 125,000, are not covered.", "Vitamins and supplements are excluded unless prescribed for a diagnosed deficiency."),
]


def fill(session: Session) -> None:
    session.add(sample_claim())
    session.flush()  # the claim must exist before rows that point to it
    for position, (name, label, kind, critical, value, quote, page) in enumerate(FIELDS):
        session.add(
            ClaimField(
                claim_id=CLAIM_ID,
                name=name,
                position=position,
                label=label,
                kind=kind,
                critical=critical,
                value=value,
                quote=quote,
                page=page,
                readable=name not in DOUBTS,
                doubt=DOUBTS.get(name),
            )
        )
    for clause, result, summary, clause_text in CHECKS:
        session.add(PolicyCheck(claim_id=CLAIM_ID, clause=clause, result=result, summary=summary, clause_text=clause_text))
    session.add(AuditEvent(claim_id=CLAIM_ID, actor="Copilot", action="prepared", detail="14 fields and 4 policy checks loaded; 1 field in doubt"))
    session.commit()


def fill_if_empty(engine: Engine) -> None:
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        if session.get(Claim, CLAIM_ID) is None:
            fill(session)


def reset(engine: Engine) -> None:
    SQLModel.metadata.drop_all(engine)
    fill_if_empty(engine)


if __name__ == "__main__":
    reset(app_engine)
    print(f"Demo reset. {CLAIM_ID} is open again.")
