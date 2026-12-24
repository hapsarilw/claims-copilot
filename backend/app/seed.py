"""One sample claim, typed in by hand. Every name and clinic is invented.

Run `python -m app.seed` to reset the demo to its starting point.
"""

from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel

from .db import engine as app_engine
from .models import AuditEvent, Claim, ClaimField, PolicyCheck
from .rules import Assessment, ClaimFacts, Item, assess

CLAIM_ID = "CLM-24817"

# The facts of the claim, as the AI will read them in week 3. The rules engine
# works out the amount, the policy checks and the lane from these.
FACTS = ClaimFacts(
    plan="Care Silver",
    policy_start="2026-01-01",
    policy_end="2026-12-31",
    visit_date="2026-12-14",
    diagnosis_code="A90",
    invoice_number="INV-20418",
    items=[
        Item(label="Konsultasi", category="consultation", amount=350_000),
        Item(label="Laboratorium", category="laboratory", amount=480_000),
        Item(label="Obat", category="medicine", amount=295_000),
        Item(label="Vitamin", category="vitamin", amount=125_000),
    ],
    receipt_total=1_250_000,
    tests=["NS1 dengue", "Darah lengkap"],
    unreadable=["visit_date"],
)


def sample_claim(result: Assessment) -> Claim:
    return Claim(
        id=CLAIM_ID,
        lane=result.lane,
        lane_reason=result.lane_reason,
        plan=FACTS.plan,
        provider="Klinik Melati",
        city="Makassar",
        **result.amount.model_dump(),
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

def fill(session: Session) -> None:
    result = assess(FACTS)
    session.add(sample_claim(result))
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
    for check in result.checks:
        session.add(PolicyCheck(claim_id=CLAIM_ID, **check.model_dump()))
    detail = f"14 fields read, {len(result.checks)} policy checks run by the rules engine; 1 field in doubt"
    session.add(AuditEvent(claim_id=CLAIM_ID, actor="Copilot", action="prepared", detail=detail))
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
