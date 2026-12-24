"""The life insurance rules, against 20 sample claims whose answers were worked out by hand."""

from datetime import date

import pytest

from app.life import Beneficiary, LifeFacts, add_months, assess_life, load_life_policy, load_life_samples, split

SAMPLES = load_life_samples()
BY_ID = {sample["id"]: sample["facts"] for sample in SAMPLES}


def run(claim_id: str, **changes):
    return assess_life(LifeFacts.model_validate(BY_ID[claim_id] | changes))


@pytest.mark.parametrize("sample", SAMPLES, ids=[sample["id"] for sample in SAMPLES])
def test_the_engine_matches_the_answer(sample):
    result, expected = assess_life(LifeFacts.model_validate(sample["facts"])), sample["expected"]
    assert result.payable == expected["payable"]
    assert result.parts == expected["parts"]
    assert result.lane == expected["lane"], result.lane_reasons
    assert sorted(result.escalate) == sorted(expected["escalate"])
    assert {check.clause: check.result for check in result.checks if check.result != "pass"} == expected["flagged"]
    assert {payee.name: payee.amount for payee in result.payees} == expected["payees"]
    assert (result.reinsurer_share, result.approvals) == (expected["reinsurer_share"], expected["approvals"])
    assert result.pay_within_days == 14


def test_the_samples_fit_the_policy():
    policy = load_life_policy()
    assert len({clause["id"] for clause in policy["clauses"]}) == len(policy["clauses"]) == 25
    assert all(clause["text"] and clause["text_id"] for clause in policy["clauses"])
    for sample in SAMPLES:
        assert sum(part for part in sample["expected"]["parts"].values()) == sample["expected"]["payable"]
        assert sum(sample["expected"]["payees"].values()) == sample["expected"]["payable"]


@pytest.mark.parametrize(("died", "payable"), [("2026-10-30", 298_800_000), ("2026-10-31", 0)])
def test_the_grace_period_ends_after_day_45(died, payable):
    assert run("LJ-02", event_on=died, reported_on=died).payable == payable


@pytest.mark.parametrize(("died", "clause"), [("2027-07-31", "12.2"), ("2027-08-01", "11.1")])
def test_reinstatement_starts_the_suicide_period_again(died, clause):
    result = run("LJ-05", event_on=died, reported_on=died, paid_to="2027-09-01")
    assert clause in {check.clause for check in result.checks}


@pytest.mark.parametrize(("died", "lane"), [("2027-09-30", "Refer"), ("2027-10-01", "Ready")])
def test_an_undisclosed_fact_matters_for_24_months_only(died, lane):
    assert run("LJ-08", event_on=died, reported_on=died, paid_to="2027-11-01").lane == lane


def test_the_engine_never_refuses_for_an_undisclosed_fact():
    result = run("LJ-08")
    assert result.payable == 800_000_000
    assert all(check.result != "fail" for check in result.checks)


def test_a_premium_that_was_too_high_does_not_raise_the_benefit():
    assert run("LJ-10", born="1983-02-10").payable == 420_000_000


def test_the_accident_rider_needs_death_within_90_days():
    result = run("LJ-06", accident_on="2026-05-21")  # 91 days before
    assert "accident_benefit" not in result.parts
    assert result.payable == 750_000_000


def test_a_loan_can_use_up_the_automatic_premium_loan():
    assert run("LJ-04", loan=45_000_000).payable == 0  # what is left pays one premium, and two are due


def test_nobody_left_to_pay_goes_to_legal():
    result = run("LJ-14", beneficiaries=[BY_ID["LJ-14"]["beneficiaries"][0] | {"share": 100}])
    assert (result.payees, result.escalate, result.lane) == ([], ["legal"], "Check")


def test_an_early_stage_pays_a_quarter():
    assert run("LJ-12", diagnosis_code="D05.1", critical_paid=0).payable == 125_000_000


def test_an_unknown_illness_is_left_for_a_person():
    result = run("LJ-12", diagnosis_code="M54.5")
    assert (result.payable, result.lane) == (0, "Check")


def test_dates_and_rounding():
    assert add_months(date(2026, 8, 31), 6) == date(2027, 2, 28)
    assert add_months(date(2026, 1, 15), -1) == date(2025, 12, 15)
    people = [Beneficiary(name=str(i), relation="", share=share, born=date(2000, 1, 1)) for i, share in enumerate((33, 33, 34))]
    assert all(sum(split(amount, people)) == amount for amount in range(1, 500))
