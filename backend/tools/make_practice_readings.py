"""Write practice answers for the 20 tuning claims to data/practice/, so the screen works before any AI runs.

These are NOT read by AI. They are copied from the answer keys, with two reading
mistakes planted, and then go through the same comparison as a real reading. The
screen says "Practice answers, not read by AI". Never quote a score for them.

    .venv/bin/python -m tools.make_practice_readings
"""

from app import reader
from app.rules import DATA, load_answer_keys
from tools.make_documents import rupiah, tanggal

OUT = DATA / "practice"
LABELS = {
    "member_name": "Nama pasien", "diagnosis": "Diagnosis", "policy_number": "No. polis", "receipt_number": "Kwitansi",
    "invoice_number": "No. faktur", "diagnosis_code": "Kode ICD-10", "tests_and_treatment": "Pemeriksaan", "medicines": "Terapi",
    "doctor": "Dokter",
}  # fmt: skip

# The second reading of these fields goes wrong, as a model's might: a similar name, and a digit it cannot make out.
SECOND = {
    ("SC-009", "member_name"): {"value": "Budi Utomo", "quote": "Nama pasien: Budi Utomo"},
    ("SC-021", "invoice_number"): {"value": "", "quote": "No. faktur: INV-?????", "readable": False},
}


def quote(key: dict, name: str, value: str) -> str:
    """The words on the page, as make_documents.py prints them."""
    if name == "visit_date":
        return f"Tanggal: {tanggal(value)}" if value else "Tanggal: ?? ??? 2026"
    if name == "total_billed":
        return f"Total: Rp {rupiah(int(value))}" if value else "Total: Rp ?.???.???"
    if name == "doctor_signature":
        return "Tanda tangan dokter"
    return f"{LABELS[name]}: {value}" if name in LABELS else value


def answer(key: dict, second: bool) -> reader.Answer:
    fields = {}
    for name, (page, _) in reader.FIELDS.items():
        value = key["documents"]["diagnosis_id"] if name == "diagnosis" else key["fields"][name] or ""
        fields[name] = {"value": value, "quote": quote(key, name, value), "page": page, "readable": bool(value)}
        if second:
            fields[name] |= SECOND.get((key["id"], name), {})
    lines = [{"label": item["label"], "amount": item["amount"]} for item in key["facts"]["items"]]
    return reader.Answer.model_validate(fields | {"lines": lines})


def main() -> None:
    OUT.mkdir(exist_ok=True)
    keys = [key for key in load_answer_keys() if key["split"] == "tune"]  # the held-back claims stay out of sight
    for key in keys:
        first = answer(key, second=False)
        fields, doubts = reader.compare(first, answer(key, second=True))
        reading = reader.ClaimReading(
            fields=fields, doubts=doubts, lines=first.lines, model="practice answers", input_tokens=0, output_tokens=0, cost_usd=0
        )
        (OUT / f"{key['id']}.json").write_text(reading.model_dump_json(indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(keys)} practice readings.")


if __name__ == "__main__":
    main()
