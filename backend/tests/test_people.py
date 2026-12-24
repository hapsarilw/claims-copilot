"""The member, the medical adviser and the team lead, tested through the API."""

import json

import pytest
from sqlmodel import Session, select

from app import claims, main, quality, reader
from app.models import Claim
from app.rules import load_answer_keys
from tests.test_reader import answer, message, pretend

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 50
JPG = b"\xff\xd8\xff" + b"0" * 50
OWN = "/member/claims/CLM-24817"
KEYS = {key["id"]: key for key in load_answer_keys()}


@pytest.fixture(autouse=True)
def uploads(tmp_path, monkeypatch):
    monkeypatch.setattr(claims, "UPLOADS", tmp_path / "uploads")
    return tmp_path / "uploads"


def send(client, **changes):
    pages = {"receipt": JPG, "invoice": PNG, "summary": JPG} | changes
    return client.post("/member/claims", files={page: ("photo.exe", data, "text/html") for page, data in pages.items() if data is not None})


def decide(client, claim_id="CLM-24817", **body):
    if claim_id == "CLM-24817":
        client.patch(f"/claims/{claim_id}/fields/visit_date", json={"value": "2026-12-14"})
    return client.post(f"/claims/{claim_id}/decision", json=body)


def actions(client, claim_id="CLM-24817"):
    return [event["action"] for event in client.get(f"/claims/{claim_id}/audit").json()]


def use_model(monkeypatch, respond):
    main.app.dependency_overrides[main.get_reader] = lambda: pretend(respond)


# ---------- 1. Member sends a claim ----------


def test_three_photos_become_a_claim_that_waits_to_be_read(client, uploads):
    sent = send(client)
    assert sent.status_code == 201
    assert (sent.json()["id"], sent.json()["status"]) == ("CLM-24818", "received")
    assert sorted(path.name for path in (uploads / "CLM-24818").iterdir()) == ["invoice.png", "receipt.jpg", "summary.jpg"]
    assert client.get("/claims/CLM-24818/documents/receipt").content == JPG
    assert decide(client, "CLM-24818", action="approve").json()["code"] == "not_read"
    assert send(client).json()["id"] == "CLM-24819"


@pytest.mark.parametrize("bad", [b"<script>", b"%PDF-1.7", b"", JPG + b"0" * 5_000_000])
def test_only_small_pictures_are_accepted(client, uploads, bad):
    before = len(client.get("/claims").json())
    assert send(client, receipt=bad).status_code == 422
    assert len(client.get("/claims").json()) == before
    assert not uploads.exists()


def test_all_three_photos_are_needed(client):
    assert send(client, summary=None).json()["fields"] == ["summary"]


def test_a_sent_claim_is_read_once_and_opened(client, monkeypatch):
    send(client)
    calls = []

    def respond(body):
        calls.append(body)
        return message(answer(KEYS["SC-001"]))

    use_model(monkeypatch, respond)
    claim = client.post("/claims/CLM-24818/prepare").json()
    assert (claim["status"], claim["read_by"], len(claim["fields"])) == ("open", "Read by Claude Haiku 5.5", 14)
    assert calls[0]["messages"][0]["content"][1]["source"]["media_type"] in ("image/jpeg", "image/png")
    client.post("/claims/CLM-24818/prepare")  # running it twice never pays twice
    assert len(calls) == 2  # the two readings of the first time
    assert actions(client, "CLM-24818") == ["received", "prepared"]


def test_the_same_invoice_is_not_paid_twice(client, monkeypatch):
    send(client)
    reading = answer(KEYS["SC-001"], invoice_number={"value": "INV-20418"})  # already on CLM-24817
    use_model(monkeypatch, lambda body: message(reading))
    claim = client.post("/claims/CLM-24818/prepare").json()
    assert (claim["amount"]["payable"], claim["lane_reason"]) == (0, "invoice INV-20418 was claimed before")


def test_a_failed_reading_leaves_the_claim_waiting(client, monkeypatch):
    send(client)
    use_model(monkeypatch, lambda body: message("{}"))
    failed = client.post("/claims/CLM-24818/prepare")
    assert (failed.status_code, failed.json()["code"]) == (502, "not_read")
    error = {"type": "error", "error": {"type": "authentication_error", "message": "no"}}
    use_model(monkeypatch, lambda body: message(json.dumps(error)).__class__(401, json=error))
    assert "API key" in client.post("/claims/CLM-24818/prepare").json()["message"]
    assert client.get("/claims/CLM-24818").json()["status"] == "received"
    assert main.reading == set()


# ---------- 5. Member follows a claim ----------


def test_the_member_sees_their_own_claims_only(client):
    assert [claim["id"] for claim in client.get("/member/claims").json()] == ["CLM-24817"]
    assert client.get("/member/claims/SC-001").status_code == 404
    assert client.post("/member/claims/SC-001/messages", json={"text": "hello"}).status_code == 404


def test_the_member_never_sees_how_the_claim_is_checked(client):
    shown = client.get(OWN)
    assert shown.json()["status"] == "checking"
    assert shown.json()["payable"] == 0  # no amount is promised before a person decides
    assert not {"lane", "lane_reason", "fields", "checks", "messages", "open_doubts"} & set(shown.json())
    decide(client, action="refer", reason="Is this secret?")
    assert "secret" not in client.get(OWN).text


def test_an_approved_claim_shows_the_sum(client):
    decide(client, action="approve")
    claim = client.get(OWN).json()
    parts = [(part["label"], part["amount"]) for part in claim["deductions"]]
    assert parts == [("Vitamin, not covered", 125_000), ("Your 5% share", 56_250)]
    assert claim["billed"] - sum(amount for _, amount in parts) == claim["payable"] == 1_068_750
    assert "clause 7.2" in claim["notes"][0]


def test_asking_the_member_and_the_answer_reopens_the_claim(client):
    decide(client, action="ask", reason="Please send a clearer receipt")
    assert client.get(OWN).json()["question"] == "Please send a clearer receipt"
    assert client.post(f"{OWN}/messages", json={"text": "  "}).status_code == 422
    assert client.post(f"{OWN}/messages", json={"text": "It was 14 December"}).json()["status"] == "checking"
    claim = client.get("/claims/CLM-24817").json()
    assert (claim["status"], claim["decision"]) == ("open", None)
    assert [m["kind"] for m in claim["messages"]] == ["asked", "replied"]
    assert client.post(f"{OWN}/messages", json={"text": "again"}).status_code == 409


def test_a_questioned_decision_can_be_opened_again(client):
    decide(client, action="approve")
    assert client.post("/claims/CLM-24817/reopen").status_code == 409  # not without a question from the member
    assert client.post(f"{OWN}/messages", json={"text": "Why no vitamins?"}).json()["questioned"]
    assert next(row for row in client.get("/claims").json() if row["id"] == "CLM-24817")["questioned"]
    assert client.post("/claims/CLM-24817/reopen").json()["status"] == "open"
    assert decide(client, action="approve").json()["status"] == "approved"
    assert actions(client).count("approved") == 2  # the first decision stays in the record


@pytest.mark.parametrize(("moment", "day"), [("2026-12-16T09:00:00+00:00", "2026-12-17"), ("2026-12-18T09:00:00+00:00", "2026-12-21")])
def test_payment_is_expected_on_the_next_working_day(moment, day):
    from app.member import next_working_day

    assert next_working_day(moment) == day


# ---------- 4. Medical adviser ----------


def test_the_adviser_answers_and_the_assessor_still_decides(client):
    row = client.get("/referrals").json()[0]
    claim = client.get(f"/claims/{row['id']}").json()
    assert claim["status"] == "referred"
    assert any(test["earlier_on"] or not test["usual"] for test in claim["medical"])
    path = f"/claims/{row['id']}/advice"
    assert client.post(path, json={"answer": "necessary", "reason": " "}).status_code == 422
    assert client.post(path, json={"answer": "maybe", "reason": "x"}).status_code == 422
    advised = client.post(path, json={"answer": "necessary", "reason": "New fever."}).json()
    assert (advised["status"], advised["decision"]) == ("open", None)
    assert advised["messages"][-1]["author"] == "Dr. Lina Hartono"
    assert advised["messages"][-1]["text"] == "Yes, it was necessary. New fever."
    assert client.post(path, json={"answer": "necessary", "reason": "x"}).status_code == 409
    assert client.get("/referrals").json() == []


# ---------- 2 and 6. Queue and quality ----------


def test_the_queue_has_the_longest_wait_first(client):
    rows = client.get("/claims").json()
    assert rows[0]["id"] == "CLM-24817"
    assert [row["received_at"] for row in rows] == sorted(row["received_at"] for row in rows)


def test_the_sample_pilot_matches_the_wireframe(client):
    page = client.get("/quality").json()
    values = {m["name"]: (m["value"], m["met"]) for m in page["measures"]}
    assert page["claims"] == 625
    assert values["Median days to settle"] == (3.1, False)
    assert values["Hands-on minutes per claim"] == (11.8, True)
    assert values["Critical fields correct"] == (98.2, True)
    assert values["Lane matches the assessor"] == (94.9, False)
    assert sum(met for _, met in values.values()) == 5
    assert [week["days"] for week in page["weeks"]] == [9.0, 4.6, 3.6, 3.1]
    assert page["attention"] == "Klinik Teratai"


def test_the_demo_numbers_come_from_real_decisions(client):
    assert client.get("/quality?source=demo").json()["measures"] == []
    client.patch("/claims/SC-009/fields/member_name", json={"value": "Someone Else"})  # the reading was wrong
    client.post("/claims/SC-009/decision", json={"action": "approve"})
    decide(client, action="approve")
    page = client.get("/quality?source=demo").json()
    values = {m["name"]: m["value"] for m in page["measures"]}
    assert page["claims"] == 2
    assert values["Critical fields correct"] == 87.5  # 7 of 8
    assert values["Hands-on minutes per claim"] is None  # not measured, so not invented
    assert values["Rejected without a person"] == 0


def test_watching_a_clinic_sends_its_open_claims_to_check(client, engine):
    def lanes():
        return {
            row["id"]: row["lane"]
            for row in client.get("/claims").json()
            if row["status"] == "open" and client.get(f"/claims/{row['id']}").json()["provider"] == "Klinik Teratai"
        }

    before = lanes()
    assert "Ready" in before.values()
    changed = client.put("/clinics/Klinik Teratai/watch", json={"watched": True}).json()["claims_changed"]
    assert changed == list(before.values()).count("Ready")
    assert "Ready" not in lanes().values()
    ready = next(claim for claim, lane in before.items() if lane == "Ready")
    assert actions(client, ready)[-1] == "lane_changed"
    client.put("/clinics/Klinik Teratai/watch", json={"watched": False})
    assert lanes() == before
    assert client.put("/clinics/Nowhere/watch", json={"watched": True}).status_code == 404
    with Session(engine) as session:
        assert all(claim.lane_reason for claim in session.exec(select(Claim)))


def test_the_sample_is_the_same_every_time():
    assert quality.sample_rows() == quality.sample_rows.__wrapped__()
    assert len(reader.FIELDS) == 14
