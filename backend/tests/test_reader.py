"""The AI reader, tested with the real Claude SDK and a pretend server. No key, no cost."""

import base64
import json

import anthropic
import httpx2
import pytest

from app import reader, scoring
from app.rules import load_answer_keys
from tools import read as command
from tools import score

KEYS = load_answer_keys()
TUNE = [key for key in KEYS if key["split"] == "tune"]
CLEAN = next(key for key in TUNE if key["kind"] == "clean")
PAGES = list(reader.PAGE_NAMES)


def answer(key: dict, **changes) -> dict:
    """What a model that reads this claim perfectly would send, with some fields replaced."""
    result = {
        name: {"value": key["fields"][name] or "", "quote": "words", "page": page, "readable": key["fields"][name] is not None}
        for name, (page, _) in reader.FIELDS.items()
    }
    for name, change in changes.items():
        result[name] = result[name] | change
    return result | {"lines": [{"label": item["label"], "amount": item["amount"]} for item in key["facts"]["items"]]}


def message(content, stop_reason="end_turn", status=200) -> httpx2.Response:
    text = content if isinstance(content, str) else json.dumps(content)
    return httpx2.Response(
        status,
        json={
            "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-haiku-5-5", "stop_reason": stop_reason,
            "stop_sequence": None, "usage": {"input_tokens": 8_000, "output_tokens": 2_000},
            "content": [{"type": "thinking", "thinking": "", "signature": "s"}, {"type": "text", "text": text}],
        },
    )  # fmt: skip


def pretend(respond) -> anthropic.Anthropic:
    """A real SDK client whose requests go to `respond` and never leave this computer."""
    transport = httpx2.MockTransport(lambda request: respond(json.loads(request.content)))
    return anthropic.Anthropic(api_key="test", max_retries=0, http_client=anthropic.DefaultHttpxClient(transport=transport))


def pictures(body: dict) -> list[bytes]:
    blocks = body["messages"][0]["content"]
    return [base64.b64decode(block["source"]["data"]) for block in blocks if block["type"] == "image"]


@pytest.fixture
def documents(tmp_path, monkeypatch):
    """Stand-in pictures that only say which claim and page they are."""
    for key in KEYS:
        (tmp_path / "documents" / key["id"]).mkdir(parents=True)
        for page in PAGES:
            (tmp_path / "documents" / key["id"] / f"{page}.png").write_text(f"{key['id']} {page}")
    monkeypatch.setattr(command, "DOCUMENTS", tmp_path / "documents")
    monkeypatch.setattr(command, "BACKEND", tmp_path)  # so a real .env is never opened
    return tmp_path / "documents"


def by_claim(body: dict) -> dict:
    claim = pictures(body)[0].decode().split()[0]
    return next(key for key in KEYS if key["id"] == claim)


def compare(key: dict, first: dict | None = None, second: dict | None = None):
    parsed = [reader.Answer.model_validate(answer(key, **(changes or {}))) for changes in (first, second)]
    return reader.compare(*parsed)


# ---------- What is sent ----------


def test_the_reader_and_the_scorer_know_the_same_fields():
    assert list(reader.FIELDS) == list(scoring.FIELDS)


def test_the_answer_format_stays_inside_the_api_limits():
    schema = json.dumps(reader.SCHEMA)
    assert schema.count("anyOf") == 0  # at most 16 are allowed, and each one slows the first request
    assert reader.SCHEMA["required"] == [*reader.FIELDS, "lines"]


def test_the_claim_is_read_twice_with_the_pages_in_a_different_order(documents):
    bodies = []

    def respond(body):
        bodies.append(body)
        return message(answer(CLEAN))

    reader.read_claim(pretend(respond), documents / CLEAN["id"], reader.Spent())
    orders = sorted([picture.decode().split()[1] for picture in pictures(body)] for body in bodies)
    assert orders == [["receipt", "invoice", "summary"], ["summary", "invoice", "receipt"]]
    for body in bodies:  # the words sent with the pictures give nothing away
        words = json.dumps([block for block in body["messages"][0]["content"] if block["type"] == "text"])
        assert CLEAN["id"] not in words
        assert CLEAN["fields"]["member_name"] not in words + body["system"]
        assert not {"temperature", "top_p", "top_k"} & set(body)


# ---------- Doubts ----------


def test_two_equal_readings_raise_no_doubt():
    fields, doubts = compare(CLEAN)
    assert doubts == {}
    assert {name: field.value for name, field in fields.items()} == CLEAN["fields"]


def test_two_different_readings_raise_a_doubt():
    fields, doubts = compare(CLEAN, second={"member_name": {"value": "Someone Else"}})
    assert list(doubts) == ["member_name"]
    assert fields["member_name"].value == CLEAN["fields"]["member_name"]


def test_one_reading_that_cannot_read_is_enough_for_a_doubt():
    fields, doubts = compare(CLEAN, first={"visit_date": {"value": "", "readable": False}})
    assert list(doubts) == ["visit_date"]
    assert not fields["visit_date"].readable
    assert fields["visit_date"].value == CLEAN["fields"]["visit_date"]  # kept as a best guess


@pytest.mark.parametrize(("name", "value"), [("visit_date", "14 Des 2026"), ("visit_date", "2026-02-30"), ("total_billed", "1.250.000")])
def test_a_value_the_engine_cannot_use_raises_a_doubt(name, value):
    change = {name: {"value": value}}
    assert list(compare(CLEAN, change, change)[1]) == [name]


def test_a_value_from_the_wrong_page_raises_a_doubt():
    change = {"visit_date": {"page": "summary"}}
    assert list(compare(CLEAN, change, change)[1]) == ["visit_date"]


def test_a_total_that_does_not_match_the_items_raises_a_doubt():
    key = next(key for key in KEYS if key["kind"] == "totals_mismatch")
    fields, doubts = compare(key)
    assert list(doubts) == ["total_billed"]
    assert fields["total_billed"].value == key["fields"]["total_billed"]


# ---------- Broken answers ----------


def test_a_broken_answer_is_asked_for_once_more(documents):
    broken = {b"receipt": ["{"], b"summary": ["{}"]}  # the two readings run at once, so each has its own

    def respond(body):
        waiting = broken[pictures(body)[0].split()[1]]
        return message(waiting.pop() if waiting else answer(CLEAN))

    spent = reader.Spent()
    result = reader.read_claim(pretend(respond), documents / CLEAN["id"], spent)
    assert result.doubts == {}
    assert spent.input_tokens == 4 * 8_000  # the broken answers were billed too


@pytest.mark.parametrize("stop", ["max_tokens", "refusal", "schema_enforcement_failed"])
def test_an_unusable_answer_never_becomes_a_reading(documents, stop):
    spent = reader.Spent()
    with pytest.raises(reader.ReadError):
        reader.read_claim(pretend(lambda body: message(answer(CLEAN), stop)), documents / CLEAN["id"], spent)
    assert spent.input_tokens > 0


def test_the_cost_is_worked_out_from_the_tokens(documents):
    result = reader.read_claim(pretend(lambda body: message(answer(CLEAN))), documents / CLEAN["id"], reader.Spent())
    assert result.cost_usd == pytest.approx((16_000 * 0.10 + 4_000 * 0.50) / 1_000_000)


# ---------- The command ----------


def test_a_perfect_model_passes_the_whole_way_through(documents, tmp_path, capsys):
    run, client = str(tmp_path / "first"), pretend(lambda body: message(answer(by_claim(body))))
    command.main([run], client)
    assert len(list((tmp_path / "first").glob("SC-*.json"))) == 1  # one claim unless --all is given
    command.main([run, "--all"], client)
    score.main([run])
    printed = capsys.readouterr().out
    assert "20 of 20 claims read" in printed
    assert "80 of 80, needs 79" in printed
    with pytest.raises(SystemExit, match="already read"):  # nothing is paid for twice
        command.main([run, "--all"], client)


def test_the_run_stops_at_the_budget(documents, tmp_path, capsys):
    client = pretend(lambda body: message(answer(by_claim(body))))
    command.main([str(tmp_path / "first"), "--all", "--budget", "0.01"], client)  # each claim costs $0.0036
    assert len(list((tmp_path / "first").glob("SC-*.json"))) == 3
    assert "17 claims left" in capsys.readouterr().out


def test_one_run_holds_one_setup(documents, tmp_path):
    client = pretend(lambda body: message(answer(by_claim(body))))
    command.main([str(tmp_path / "first")], client)
    with pytest.raises(SystemExit, match="Use a new folder"):
        command.main([str(tmp_path / "first"), "--model", "claude-sonnet-5-6"], client)


def test_held_back_claims_need_the_flag(documents, tmp_path):
    held_back = next(key["id"] for key in KEYS if key["split"] == "held_back")
    with pytest.raises(SystemExit, match="Not tune claims"):
        command.main([str(tmp_path / "first"), "--claims", held_back], pretend(lambda body: pytest.fail("sent")))


def test_a_dry_run_sends_nothing(documents, tmp_path, capsys):
    command.main([str(tmp_path / "first"), "--all", "--dry-run"], pretend(lambda body: pytest.fail("sent")))
    assert "Nothing was sent" in capsys.readouterr().out
    assert not (tmp_path / "first").exists()


def test_a_missing_or_wrong_key_is_explained(documents, tmp_path, monkeypatch):
    error = {"type": "error", "error": {"type": "authentication_error", "message": "invalid x-api-key"}}
    with pytest.raises(SystemExit, match="did not accept"):
        command.main([str(tmp_path / "first")], pretend(lambda body: httpx2.Response(401, json=error)))
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))  # so a sign-in on this computer is not used
    with pytest.raises(SystemExit, match="No Claude API key"):
        command.main([str(tmp_path / "first")])


def test_the_key_is_read_from_the_env_file(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")  # so pytest puts the old value back afterwards
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    (tmp_path / ".env").write_text('# my key\nOTHER=1\nANTHROPIC_API_KEY="abc"\n')
    command.load_env(tmp_path / ".env")
    assert command.os.environ["ANTHROPIC_API_KEY"] == "abc"
