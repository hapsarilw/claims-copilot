"""From a reading to a claim on the screen, and what happens when a person corrects it."""

import pytest
from sqlalchemy import text
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, create_engine

from app import prepare, seed
from app.models import Claim
from app.reader import FIELDS, ClaimReading
from app.rules import load_answer_keys
from app.schemas import ReadField
from tools import make_practice_readings as practice
from tools.read import reader

KEYS = load_answer_keys()
BY_ID = {key["id"]: key for key in KEYS}


def save(engine, key: dict, claim_id: str, **changes) -> None:
    """Save a claim as a perfect reader would have read it, with some values replaced."""
    first = practice.answer(key, second=False)
    fields, doubts = reader.compare(first, first)
    fields |= {name: field.model_copy(update=change) for name, change in changes.items() for field in [fields[name]]}
    record = prepare.ClaimRecord(**key["facts"], city="Bandung")
    with Session(engine) as session:
        bill = [(line.label, line.amount) for line in first.lines]
        prepare.save_reading(session, prepare.new_claim(claim_id, record), bill, fields, doubts, "test model")
        session.commit()


def confirm(client, claim_id, name, value):
    return client.patch(f"/claims/{claim_id}/fields/{name}", json={"value": value})


def actions(client, claim_id):
    return [event["action"] for event in client.get(f"/claims/{claim_id}/audit").json()]


@pytest.mark.parametrize("key", KEYS, ids=[key["id"] for key in KEYS])
def test_a_perfect_reading_gives_the_right_amount_and_lane(client, engine, key):
    save(engine, key, "TEST")
    claim = client.get("/claims/TEST").json()
    amount = key["expected"]["amount"]
    if key["fields"]["visit_date"] is not None:  # without a date, the engine waits for a person
        assert claim["amount"] == amount
    assert claim["lane"] == key["expected"]["lane"]


@pytest.mark.parametrize("item", [i for key in KEYS for i in key["facts"]["items"]], ids=lambda i: i["label"])
def test_the_word_list_knows_every_sample_item(item):
    assert prepare.category(item["label"]) == item["category"]


def test_an_unknown_item_is_left_for_a_person():
    assert prepare.category("Terapi bekam") == "other"
    assert prepare.category("Obatan") == "other"  # part of a word is not a match


# ---------- Corrections ----------


def test_a_date_outside_the_policy_stops_the_payment(client):
    claim = confirm(client, "CLM-24817", "visit_date", "2027-01-05").json()
    assert (claim["amount"]["payable"], claim["lane"]) == (0, "Check")
    assert next(check for check in claim["checks"] if check["clause"] == "2.1")["result"] == "fail"
    assert actions(client, "CLM-24817") == ["prepared", "corrected", "recalculated"]
    event = client.get("/claims/CLM-24817/audit").json()[-1]
    assert (event["actor"], event["detail"]) == ("Rules engine", "Pay Rp 1,068,750 changed to Rp 0")


def test_confirming_the_last_doubt_makes_the_claim_ready(client):
    claim = confirm(client, "CLM-24817", "visit_date", "2026-12-14").json()
    assert (claim["lane"], claim["amount"]["payable"]) == ("Ready", 1_068_750)


def test_an_unreadable_date_waits_for_a_person(client):
    smudged = next(key for key in KEYS if key["split"] == "tune" and key["fields"]["visit_date"] is None)
    claim = client.get(f"/claims/{smudged['id']}").json()
    assert claim["open_doubts"] == ["visit_date"]
    assert next(check for check in claim["checks"] if check["clause"] == "2.1")["result"] == "unclear"
    assert client.post(f"/claims/{smudged['id']}/decision", json={"action": "approve"}).status_code == 409

    fixed = confirm(client, smudged["id"], "visit_date", smudged["facts"]["visit_date"]).json()
    assert fixed["amount"] == smudged["expected"]["amount"]
    assert fixed["lane"] == "Ready"


def test_an_invoice_number_filled_in_by_a_person_is_checked_for_earlier_use(client, engine):
    key = next(key for key in KEYS if key["kind"] == "invoice_used")
    number = key["fields"]["invoice_number"]
    save(engine, key, "TEST", invoice_number={"value": None, "readable": False})
    assert client.get("/claims/TEST").json()["amount"]["payable"] > 0
    assert confirm(client, "TEST", "invoice_number", number).json()["amount"]["payable"] == 0


def test_two_excluded_items_share_one_check(client, engine):
    first = practice.answer(KEYS[0], second=False)
    fields, doubts = reader.compare(first, first)
    record = prepare.ClaimRecord(**KEYS[0]["facts"], city="Bandung")
    with Session(engine) as session:
        bill = [("Vitamin C", 50_000), ("Multivitamin", 70_000)]
        prepare.save_reading(session, prepare.new_claim("TEST", record), bill, fields, doubts, "x")
        session.commit()
    summaries = [check["summary"] for check in client.get("/claims/TEST").json()["checks"] if check["clause"] == "7.2"]
    assert summaries == ["Vitamin C, Multivitamin, Rp 120,000, is not covered."]


# ---------- Honest labels ----------


def test_practice_answers_never_look_like_ai(client):
    claims = {row["id"]: client.get(f"/claims/{row['id']}").json()["read_by"] for row in client.get("/claims").json()}
    assert claims.pop("CLM-24817") == "Typed in by hand"
    assert set(claims) == {key["id"] for key in KEYS if key["split"] == "tune"}  # no held-back claims on the screen
    assert set(claims.values()) == {"Practice answers, not read by AI"}


def test_the_practice_files_are_up_to_date(tmp_path, monkeypatch):
    monkeypatch.setattr(practice, "OUT", tmp_path)
    practice.main()
    for path in tmp_path.glob("*.json"):
        assert path.read_text() == (seed.PRACTICE / path.name).read_text()


def test_a_real_run_names_its_model(tmp_path):
    reading = ClaimReading.model_validate_json((seed.PRACTICE / "SC-001.json").read_text())
    (tmp_path / "SC-001.json").write_text(reading.model_copy(update={"model": "claude-haiku-5-5"}).model_dump_json())
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    assert seed.reset(engine, tmp_path) == 1
    with Session(engine) as session:
        assert session.get(Claim, "SC-001").read_by == "Read by Claude Haiku 5.5"


def test_an_old_database_says_what_to_do(engine):
    with engine.begin() as connection:
        connection.execute(text("ALTER TABLE claim DROP COLUMN read_by"))
    with pytest.raises(SystemExit, match="Reset the demo"):
        seed.fill_if_empty(engine)


def test_every_field_can_be_saved():
    assert [name for name, *_ in prepare.LAYOUT] == list(FIELDS) == list(seed.FIELDS)
    assert ReadField.model_fields.keys() == {"value", "quote", "page", "readable"}
