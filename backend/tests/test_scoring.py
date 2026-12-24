"""The scorer itself, tested before it judges any AI."""

import pytest

from app import prepare
from app.rules import load_answer_keys
from app.schemas import ReadField
from app.scoring import CRITICAL, FIELDS, Reading, matches, score_claim, score_run
from tools import score as command

KEYS = load_answer_keys()
TUNE = [key for key in KEYS if key["split"] == "tune"]
CLEAN = next(key for key in KEYS if key["kind"] == "clean")
SMUDGED = next(key for key in KEYS if key["fields"]["visit_date"] is None)


def field(value, readable=True) -> ReadField:
    return ReadField(value=value, quote="", page="receipt", readable=readable)


def perfect(key: dict, doubts=None, **changes) -> Reading:
    """A reader that gets this claim right, with some fields replaced."""
    fields = {name: field(value, readable=value is not None) for name, value in key["fields"].items()}
    return Reading(fields=fields | changes, doubts=doubts or {})


def one(key: dict, name: str, reading: Reading):
    return next(score for score in score_claim(key, reading) if score.field == name)


def test_the_scorer_knows_the_same_fields_as_the_keys_and_the_app():
    assert all(set(key["fields"]) == set(FIELDS) for key in KEYS)
    assert list(FIELDS) == [name for name, *_ in prepare.LAYOUT]
    assert list(CRITICAL) == [name for name, _, _, critical in prepare.LAYOUT if critical]


def test_a_perfect_reader_passes():
    report = score_run(TUNE, {key["id"]: perfect(key) for key in TUNE})
    assert (report.critical.right, report.critical.total) == (80, 80)
    assert report.passed
    assert report.mistakes == []
    assert all(t.extra_doubts == 0 for t in report.by_field.values())


def test_the_pass_mark_matches_the_plan():
    held_back = [key for key in KEYS if key["split"] == "held_back"]
    report = score_run(held_back, {})
    assert (report.needed, report.critical.total) == (118, 120)


def test_a_wrong_value_is_silent_unless_a_doubt_was_raised():
    wrong = field("2026-01-01")
    assert one(CLEAN, "visit_date", perfect(CLEAN, visit_date=wrong)).outcome == "silent"
    flagged = perfect(CLEAN, visit_date=wrong, doubts={"visit_date": "The two readings differ."})
    assert one(CLEAN, "visit_date", flagged).outcome == "flagged"


def test_one_silent_critical_mistake_fails_the_run():
    readings = {key["id"]: perfect(key) for key in TUNE}
    first = TUNE[0]
    readings[first["id"]] = perfect(first, member_name=field("Someone Else"))
    report = score_run(TUNE, readings)
    assert report.critical.right == 79 >= report.needed
    assert not report.passed
    assert report.mistakes[0].claim == first["id"]


def test_a_smudged_date_must_be_reported_not_guessed():
    truth = SMUDGED["facts"]["visit_date"]
    assert one(SMUDGED, "visit_date", perfect(SMUDGED, visit_date=field(truth))).outcome == "silent"
    # A best guess is fine when the reader also says it cannot read the field.
    assert one(SMUDGED, "visit_date", perfect(SMUDGED, visit_date=field(truth, readable=False))).outcome == "right"


def test_giving_up_on_a_readable_field_is_wrong_but_flagged():
    score = one(CLEAN, "total_billed", perfect(CLEAN, total_billed=field(None, readable=False)))
    assert (score.outcome, score.extra_doubt) == ("flagged", False)


def test_a_needless_doubt_is_counted():
    score = one(CLEAN, "doctor", perfect(CLEAN, doubts={"doctor": "Check it."}))
    assert (score.outcome, score.extra_doubt) == ("right", True)


def test_a_doubt_about_totals_that_do_not_add_up_is_not_extra():
    key = next(key for key in KEYS if key["kind"] == "totals_mismatch")
    score = one(key, "total_billed", perfect(key, doubts={"total_billed": "The items add up to less."}))
    assert (score.outcome, score.extra_doubt) == ("right", False)


def test_missing_readings_cannot_pass():
    readings = {key["id"]: perfect(key) for key in TUNE[1:]}
    report = score_run(TUNE, readings)
    assert report.critical.missing == 4
    assert not report.passed


@pytest.mark.parametrize(
    ("name", "expected", "got", "same"),
    [
        ("member_name", "Ratna Wibowo", "RATNA  wibowo", True),
        ("member_name", "Ratna Wibowo", "Ratna Wibawa", False),
        ("doctor", "dr. Intan Permata", "Dr Intan Permata", True),
        ("diagnosis_code", "A01.0", "A010", False),
        ("visit_date", "2026-12-14", "14 Des 2026", False),
        ("total_billed", "1250000", "1.250.000", False),
        ("medicines", "Parasetamol, Oralit", "oralit, parasetamol", True),
        ("medicines", "Parasetamol, Oralit", "Parasetamol", False),
        ("medicines", "Parasetamol", "Parasetamol, Parasetamol", False),
    ],
)
def test_what_counts_as_the_same_value(name, expected, got, same):
    assert matches(name, expected, got) is same


def test_the_diagnosis_may_be_in_either_language():
    key = next(key for key in KEYS if key["fields"]["diagnosis"] == "Dengue fever")
    assert one(key, "diagnosis", perfect(key, diagnosis=field("Demam dengue"))).outcome == "right"
    assert one(key, "diagnosis", perfect(key, diagnosis=field("Demam tifoid"))).outcome == "silent"


def test_an_unknown_field_name_is_refused():
    with pytest.raises(ValueError, match="shoe_size"):
        score_claim(CLEAN, perfect(CLEAN, shoe_size=field("42")))


def write_run(folder, split):
    folder.mkdir()
    for key in KEYS:
        if key["split"] == split:
            (folder / f"{key['id']}.json").write_text(perfect(key).model_dump_json())
    return str(folder)


def test_the_command_scores_and_saves_a_run(tmp_path, capsys):
    command.main([write_run(tmp_path / "first", "tune")])
    assert "80 of 80, needs 79" in capsys.readouterr().out
    assert (tmp_path / "first" / "score-tune.json").exists()


def test_the_held_back_claims_are_scored_once(tmp_path):
    first, second = write_run(tmp_path / "first", "held_back"), write_run(tmp_path / "second", "held_back")
    with pytest.raises(SystemExit, match="no readings for the tune"):
        command.main([first])  # held-back claims never slip into a normal run
    command.main([first, "--held-back"])
    with pytest.raises(SystemExit, match="already scored in first"):
        command.main([second, "--held-back"])
    command.main([second, "--held-back", "--again"])
