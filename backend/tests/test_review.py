"""The rules of the review screen, tested through the API."""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

CLAIM = "/claims/CLM-24817"


def confirm_date(client, value="2026-12-14"):
    return client.patch(f"{CLAIM}/fields/visit_date", json={"value": value})


def decide(client, **body):
    return client.post(f"{CLAIM}/decision", json=body)


def actions(client):
    return [event["action"] for event in client.get(f"{CLAIM}/audit").json()]


def test_claim_has_14_fields_and_one_open_doubt(client):
    claim = client.get(CLAIM).json()
    assert len(claim["fields"]) == 14
    assert [f["name"] for f in claim["fields"] if f["critical"]] == ["member_name", "visit_date", "diagnosis", "total_billed"]
    assert claim["open_doubts"] == ["visit_date"]


def test_amounts_add_up(client):
    amount = client.get(CLAIM).json()["amount"]
    covered = amount["billed"] - amount["not_covered"]
    assert amount["copay"] == covered * amount["copay_percent"] // 100
    assert amount["payable"] == covered - amount["copay"] == 1_068_750


# Week 1 finish line
def test_server_refuses_approval_while_the_date_is_in_doubt(client):
    response = decide(client, action="approve")
    assert response.status_code == 409
    assert response.json()["code"] == "open_doubts"
    assert response.json()["fields"] == ["visit_date"]
    assert client.get(CLAIM).json()["status"] == "open"
    assert actions(client) == ["prepared"]


def test_approval_works_after_the_date_is_confirmed(client):
    assert confirm_date(client).json()["open_doubts"] == []
    claim = decide(client, action="approve").json()
    assert claim["status"] == "approved"
    assert claim["decision"]["decided_by"] == "Bima Prakoso"
    assert actions(client) == ["prepared", "confirmed", "approved"]


def test_a_correction_keeps_the_old_and_new_value(client):
    confirm_date(client, "2026-12-19")
    event = client.get(f"{CLAIM}/audit").json()[-1]
    assert event["action"] == "corrected"
    assert event["detail"] == "Visit date: 2026-12-14 changed to 2026-12-19"


@pytest.mark.parametrize("value", ["", "   ", "2026-02-30", "14 December"])
def test_bad_dates_are_refused(client, value):
    assert confirm_date(client, value).status_code == 422
    assert client.get(CLAIM).json()["open_doubts"] == ["visit_date"]


@pytest.mark.parametrize("value", ["1.250.000", "-5", "12.5", "²"])
def test_money_must_be_whole_rupiah(client, value):
    assert client.patch(f"{CLAIM}/fields/total_billed", json={"value": value}).status_code == 422


@pytest.mark.parametrize(
    ("body", "code"),
    [
        ({"action": "reject"}, "reason_needed"),
        ({"action": "reject", "reason": "Not covered"}, "clause_needed"),
        ({"action": "reject", "clause": "7.2", "reason": "  "}, "reason_needed"),
        ({"action": "reject", "clause": "99", "reason": "Not covered"}, "unknown_clause"),
        ({"action": "ask"}, "reason_needed"),
        ({"action": "refer"}, "reason_needed"),
        ({"action": "pay_double"}, "invalid_request"),
    ],
)
def test_incomplete_decisions_are_refused(client, body, code):
    response = decide(client, **body)
    assert response.status_code == 422
    assert response.json()["code"] == code
    assert client.get(CLAIM).json()["status"] == "open"


def test_a_claim_that_pays_nothing_cannot_be_approved(client):
    confirm_date(client, "2027-01-05")  # after the policy ended
    response = decide(client, action="approve")
    assert (response.status_code, response.json()["code"]) == (409, "nothing_to_pay")
    assert client.get(CLAIM).json()["status"] == "open"
    assert decide(client, action="reject", clause="2.1", reason="The policy had ended").json()["status"] == "rejected"


def test_rejection_records_the_clause_and_reason(client):
    claim = decide(client, action="reject", clause="7.2", reason="Vitamins only").json()
    assert claim["status"] == "rejected"
    assert claim["decision"]["clause"] == "7.2"
    assert client.get(f"{CLAIM}/audit").json()[-1]["detail"] == "Clause 7.2: Vitamins only"


def test_a_claim_is_decided_only_once(client):
    decide(client, action="ask", reason="Please send a clearer receipt")
    assert decide(client, action="approve").status_code == 409
    assert confirm_date(client).status_code == 409


def test_unknown_claim_and_field(client):
    assert client.get("/claims/NOPE").status_code == 404
    assert client.patch(f"{CLAIM}/fields/shoe_size", json={"value": "42"}).status_code == 404


@pytest.mark.parametrize("sql", ["UPDATE auditevent SET actor = 'Someone else'", "DELETE FROM auditevent"])
def test_the_database_refuses_to_change_audit_rows(client, engine, sql):
    with engine.connect() as connection, pytest.raises(IntegrityError):
        connection.execute(text(sql))
    assert actions(client) == ["prepared"]


def test_documents_can_be_opened(client):
    for document in client.get(CLAIM).json()["documents"]:
        assert client.get(document["url"]).headers["content-type"] == "image/png"
