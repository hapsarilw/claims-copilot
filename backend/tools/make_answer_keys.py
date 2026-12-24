"""Write the 50 sample claims to data/answer_keys/, one JSON file each.

Every person, clinic and number is invented. The mix follows the build plan:
28 Ready, 17 Check and 5 Refer, with 20 claims for tuning and 30 held back.

Each claim is built on purpose: when this script adds a vitamin, it knows the
vitamin is not covered. It works out the expected amount itself, with its own
arithmetic, and never calls app/rules.py. The engine must reach the same answer
from the policy alone; that is what tests/test_rules.py checks.

Run it from the backend folder. The seed is fixed, so the files come out the same:

    .venv/bin/python -m tools.make_answer_keys
"""

import json
import random
from datetime import date, timedelta
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "data" / "answer_keys"
rng = random.Random(24817)

# kind, tune, held back, right lane (the table in the build plan)
KINDS = [
    ("clean", 7, 11, "Ready"),
    ("one_not_covered", 4, 6, "Ready"),
    ("hard_to_read", 3, 3, "Check"),
    ("totals_mismatch", 1, 2, "Check"),
    ("no_clause", 1, 2, "Check"),
    ("policy_inactive", 1, 2, "Check"),
    ("invoice_used", 1, 1, "Check"),
    ("medical_question", 2, 3, "Refer"),
]

# The policy, written out again by hand on purpose. If data/policy.json and
# these numbers ever disagree, the test fails and a person looks.
PLANS = {"Care Bronze": (10, 1_000_000), "Care Silver": (5, 1_500_000), "Care Gold": (0, 2_500_000)}
PLAN_PREFIX = {"Care Bronze": "CB", "Care Silver": "CS", "Care Gold": "CG"}
CONSULTATION_LIMIT = 400_000
EXCLUDED = {"vitamin": "7.2", "cosmetic": "7.1", "admin": "7.3"}

# code, English, Indonesian, usual tests, medicines
DIAGNOSES = [
    ("A90", "Dengue fever", "Demam dengue", ["NS1 dengue", "Darah lengkap"], ["Parasetamol", "Oralit"]),
    ("A01.0", "Typhoid fever", "Demam tifoid", ["Widal", "Darah lengkap"], ["Sefiksim", "Parasetamol"]),
    ("J06.9", "Acute upper respiratory infection", "ISPA", ["Darah lengkap"], ["Parasetamol", "Ambroksol"]),
    ("K29.7", "Gastritis", "Gastritis", ["Darah lengkap"], ["Omeprazol", "Antasida"]),
    ("N39.0", "Urinary tract infection", "Infeksi saluran kemih", ["Urinalisis", "Darah lengkap"], ["Siprofloksasin"]),
    ("E11.9", "Type 2 diabetes", "Diabetes melitus tipe 2", ["Gula darah", "Kolesterol total", "HbA1c"], ["Metformin"]),
    ("J18.9", "Pneumonia", "Pneumonia", ["Rontgen dada", "Darah lengkap"], ["Amoksisilin", "Parasetamol"]),
]

# label, category, lowest and highest price in thousands of rupiah
PRICES = {
    "Darah lengkap": ("laboratory", 120, 180),
    "NS1 dengue": ("laboratory", 250, 350),
    "Widal": ("laboratory", 90, 150),
    "Urinalisis": ("laboratory", 60, 100),
    "Gula darah": ("laboratory", 40, 80),
    "Kolesterol total": ("laboratory", 60, 90),
    "HbA1c": ("laboratory", 150, 250),
    "Rontgen dada": ("imaging", 200, 300),
    "USG abdomen": ("imaging", 350, 500),
    "Vitamin C 1000 mg": ("vitamin", 60, 150),
    "Multivitamin": ("vitamin", 80, 200),
    "Krim pencerah wajah": ("cosmetic", 150, 300),
    "Perawatan facial": ("cosmetic", 250, 400),
    "Biaya administrasi": ("admin", 20, 50),
    "Kartu berobat": ("admin", 15, 30),
    "Fisioterapi": ("other", 200, 350),
    "Akupunktur": ("other", 250, 400),
    "Tongkat jalan": ("other", 150, 250),
}

# name, city, layout. Every address in the documents is "Jl. Contoh".
CLINICS = [
    ("Klinik Melati", "Makassar", "a"),
    ("Klinik Kenanga Medika", "Bandung", "b"),
    ("Klinik Sehat Bersama", "Surabaya", "c"),
    ("Klinik Cempaka", "Yogyakarta", "a"),
    ("Klinik Anggrek Husada", "Medan", "b"),
    ("Klinik Teratai", "Semarang", "c"),
]
FIRST = ["Ratna", "Dewi", "Agus", "Sri", "Budi", "Putri", "Rizky", "Ayu", "Hendra", "Nur", "Wulan", "Fajar",
         "Indah", "Yusuf", "Sari", "Dimas", "Lestari", "Arif", "Maya", "Joko", "Citra", "Bayu", "Rina", "Eko"]
LAST = ["Wibowo", "Santoso", "Lestari", "Pratama", "Hidayat", "Saputra", "Kusuma", "Nugroho", "Rahayu",
        "Siregar", "Hasibuan", "Wijaya", "Setiawan", "Maharani", "Gunawan", "Permana", "Utami", "Halim"]
DOCTORS = ["dr. Intan Permata", "dr. Bagus Ramadhan", "dr. Sinta Maharani", "dr. Yoga Aditya",
           "dr. Lina Kartika", "dr. Taufik Hidayat", "dr. Melinda Sari"]

used_numbers: set[str] = set()


def unique(make) -> str:
    while (value := make()) in used_numbers:
        pass
    used_numbers.add(value)
    return value


def price(label: str) -> int:
    _, low, high = PRICES[label]
    return rng.randrange(low, high + 1, 5) * 1000


def item(label: str, category: str | None = None, amount: int | None = None) -> dict:
    return {"label": label, "category": category or PRICES[label][0], "amount": amount or price(label)}


def build(number: int, kind: str, variant: int, split: str, lane: str) -> dict:
    plan = list(PLANS)[number % 3]
    clinic, city, layout = CLINICS[number % len(CLINICS)]
    code, diagnosis_en, diagnosis_id, usual, medicines = DIAGNOSES[number % len(DIAGNOSES)]
    visit = date(2026, 10, 1) + timedelta(days=rng.randrange(0, 80))
    start, end = date(2026, 1, 1), date(2026, 12, 31)
    flagged: dict[str, str] = {}
    unreadable: list[str] = []
    earlier_tests: list[dict] = []

    tests = sorted(rng.sample(usual, k=min(len(usual), rng.choice([1, 2]))), key=usual.index)
    consult = rng.choice(["Konsultasi dokter umum", "Konsultasi dokter spesialis"])
    consult_price = rng.randrange(150, 301, 5) * 1000 if consult.endswith("umum") else rng.randrange(300, 401, 5) * 1000
    items = [item(consult, "consultation", consult_price)]
    items += [item(test) for test in tests]
    items.append(item("Obat", "medicine", rng.randrange(60, 451, 5) * 1000))

    # What makes this claim the kind it is.
    if kind == "clean" and variant < 2:
        # A big bill on Care Bronze: every item is covered, but the visit limit cuts the payment.
        plan = "Care Bronze"
        code, diagnosis_en, diagnosis_id, usual, medicines = DIAGNOSES[6]
        tests = usual
        items = [item("Konsultasi dokter spesialis", "consultation", 400_000)]
        items += [item(test) for test in tests]
        items.append(item("Obat", "medicine", rng.randrange(450, 601, 5) * 1000))  # always over the limit
    elif kind == "clean" and variant == 2:
        # The same test 15 days earlier is one day too old to count as a repeat.
        earlier_tests.append({"name": tests[0], "on": (visit - timedelta(days=15)).isoformat()})
    elif kind == "one_not_covered":
        extra = ["Vitamin C 1000 mg", "Biaya administrasi", "Krim pencerah wajah", None, "Multivitamin", "Kartu berobat",
                 "Perawatan facial", None, "Vitamin C 1000 mg", "Biaya administrasi"][variant]
        if extra:
            items.insert(-1, item(extra))
        else:
            # A specialist above the consultation limit: only part of the fee is covered.
            items[0] = item("Konsultasi dokter spesialis", "consultation", rng.randrange(450, 601, 5) * 1000)
    elif kind == "hard_to_read":
        unreadable.append("visit_date" if variant % 2 == 0 else "total_billed")
    elif kind == "no_clause":
        items.insert(-1, item(["Fisioterapi", "Akupunktur", "Tongkat jalan"][variant]))
    elif kind == "policy_inactive":
        if variant == 1:
            start = visit + timedelta(days=rng.randrange(3, 20))  # bought after the visit
        else:
            end = visit - timedelta(days=rng.randrange(1, 30))  # lapsed before the visit
            start = end - timedelta(days=364)
    elif kind == "medical_question":
        if variant < 3:
            days = [3, 14, 9][variant]  # 14 days still counts as a repeat
            earlier_tests.append({"name": tests[0], "on": (visit - timedelta(days=days)).isoformat()})
        else:
            # A test that does not usually go with the diagnosis.
            code, diagnosis_en, diagnosis_id, usual, medicines = DIAGNOSES[3 if variant == 3 else 2]
            odd = "USG abdomen" if variant == 3 else "Rontgen dada"
            items = [items[0], item("Darah lengkap"), item(odd), items[-1]]
            tests = ["Darah lengkap", odd]

    billed = sum(i["amount"] for i in items)
    receipt_total = billed
    if kind == "totals_mismatch":
        receipt_total = billed + [100_000, -50_000, 90_000][variant]

    invoice = unique(lambda: f"INV-{rng.randrange(10000, 99999)}")
    earlier_invoices = [unique(lambda: f"INV-{rng.randrange(10000, 99999)}") for _ in range(rng.randrange(0, 3))]
    if kind == "invoice_used":
        earlier_invoices.append(invoice)

    # The expected amount, worked out here and not by the engine.
    copay_percent, visit_limit = PLANS[plan]
    stopped = kind in {"policy_inactive", "invoice_used"}
    not_covered = unclear = 0
    for i in items:
        if stopped:
            not_covered += i["amount"]
        elif i["category"] in EXCLUDED:
            not_covered += i["amount"]
            flagged[EXCLUDED[i["category"]]] = "fail"
        elif i["category"] == "other":
            unclear += i["amount"]
        elif i["category"] == "consultation" and i["amount"] > CONSULTATION_LIMIT:
            not_covered += i["amount"] - CONSULTATION_LIMIT
            flagged["4.1"] = "fail"
    covered = billed - not_covered - unclear
    copay = covered * copay_percent // 100
    over_limit = max(0, covered - copay - visit_limit)
    if over_limit:
        flagged["4.3"] = "fail"
    if kind == "policy_inactive":
        flagged["2.1"] = "fail"
    if kind == "invoice_used":
        flagged["8.1"] = "fail"
    if kind == "medical_question":
        flagged["9.1"] = "unclear"

    member = f"{rng.choice(FIRST)} {rng.choice(LAST)}"
    claim_id = f"SC-{number:03d}"
    policy_number = f"{PLAN_PREFIX[plan]}-{rng.randrange(1000, 9999)}-{rng.randrange(1000, 9999)}"
    receipt_number = unique(lambda: f"{''.join(w[0] for w in clinic.split()[1:])}-{rng.randrange(1, 999999):06d}")
    doctor = rng.choice(DOCTORS)
    labels = [i["label"] for i in items]

    return {
        "id": claim_id,
        "split": split,
        "kind": kind,
        "documents": {
            "layout": layout,
            "clinic": clinic,
            "city": city,
            "diagnosis_id": diagnosis_id,
            "medicines": medicines,
        },
        "facts": {
            "plan": plan,
            "policy_start": start.isoformat(),
            "policy_end": end.isoformat(),
            "visit_date": visit.isoformat(),
            "diagnosis_code": code,
            "invoice_number": invoice,
            "items": items,
            "receipt_total": receipt_total,
            "tests": tests,
            "unreadable": unreadable,
            "earlier_invoices": earlier_invoices,
            "earlier_tests": earlier_tests,
        },
        # The 14 fields the AI must read in week 3. None means the right answer is "unreadable".
        "fields": {
            "member_name": member,
            "visit_date": None if "visit_date" in unreadable else visit.isoformat(),
            "diagnosis": diagnosis_en,
            "total_billed": None if "total_billed" in unreadable else str(receipt_total),
            "policy_number": policy_number,
            "provider": clinic,
            "receipt_number": receipt_number,
            "invoice_number": invoice,
            "billed_items": ", ".join(labels),
            "diagnosis_code": code,
            "tests_and_treatment": ", ".join(tests),
            "medicines": ", ".join(medicines),
            "doctor": doctor,
            "doctor_signature": "Present",
        },
        "expected": {
            "amount": {
                "billed": billed,
                "not_covered": not_covered,
                "unclear": unclear,
                "copay_percent": copay_percent,
                "copay": copay,
                "over_limit": over_limit,
                "payable": covered - copay - over_limit,
            },
            "lane": lane,
            "flagged_clauses": dict(sorted(flagged.items())),
        },
    }


def main() -> None:
    plan = [(kind, split, lane) for kind, tune, held, lane in KINDS for split, n in (("tune", tune), ("held_back", held)) for _ in range(n)]
    rng.shuffle(plan)  # so the split and the kind do not line up with the numbers
    seen: dict[str, int] = {}
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.json"):
        old.unlink()
    for number, (kind, split, lane) in enumerate(plan, start=1):
        variant = seen[kind] = seen.get(kind, -1) + 1
        key = build(number, kind, variant, split, lane)
        (OUT / f"{key['id']}.json").write_text(json.dumps(key, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lanes = [lane for _, _, lane in plan]
    print(f"Wrote {len(plan)} answer keys: {lanes.count('Ready')} Ready, {lanes.count('Check')} Check, {lanes.count('Refer')} Refer.")


if __name__ == "__main__":
    main()
