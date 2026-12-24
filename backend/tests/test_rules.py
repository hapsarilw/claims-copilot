"""The rules engine, tested on hand-made cases and on the 50 answer keys."""

from datetime import date, timedelta

import pytest

from app.rules import ClaimFacts, Item, assess, load_answer_keys, load_policy
from tools import make_answer_keys

KEYS = load_answer_keys()


def facts(**changes) -> ClaimFacts:
    """CLM-24817, the sample claim on the review screen. Change any part for a test."""
    claim = {
        "plan": "Care Silver",
        "policy_start": date(2026, 1, 1),
        "policy_end": date(2026, 12, 31),
        "visit_date": date(2026, 12, 14),
        "diagnosis_code": "A90",
        "invoice_number": "INV-20418",
        "items": [
            Item(label="Konsultasi", category="consultation", amount=350_000),
            Item(label="Laboratorium", category="laboratory", amount=480_000),
            Item(label="Obat", category="medicine", amount=295_000),
            Item(label="Vitamin", category="vitamin", amount=125_000),
        ],
        "receipt_total": 1_250_000,
        "tests": ["NS1 dengue", "Darah lengkap"],
    }
    return ClaimFacts(**(claim | changes))


def flagged(result) -> dict[str, str]:
    return {check.clause: check.result for check in result.checks if check.result != "pass"}


# The first unit test in the build plan.
def test_clm_24817_pays_1_068_750():
    amount = assess(facts()).amount
    assert (amount.billed, amount.not_covered, amount.copay, amount.payable) == (1_250_000, 125_000, 56_250, 1_068_750)


def test_the_policy_has_12_clauses():
    assert len(load_policy().clauses) == 12


def test_the_answer_key_script_and_the_policy_agree():
    """The script writes the policy numbers again by hand, so check they still match."""
    policy = load_policy()
    assert {name: (plan.copay_percent, plan.visit_limit) for name, plan in policy.plans.items()} == make_answer_keys.PLANS
    assert policy.consultation_limit == make_answer_keys.CONSULTATION_LIMIT
    for category, clause in make_answer_keys.EXCLUDED.items():
        assert category in policy.clause(clause).excludes


def test_the_mix_follows_the_plan():
    lanes = [key["expected"]["lane"] for key in KEYS]
    assert (lanes.count("Ready"), lanes.count("Check"), lanes.count("Refer")) == (28, 17, 5)
    assert [key["split"] for key in KEYS].count("tune") == 20


def test_a_clean_claim_is_ready():
    result = assess(facts(items=facts().items[:3], receipt_total=1_125_000))
    assert result.lane == "Ready"
    assert flagged(result) == {}


def test_an_excluded_item_lowers_the_amount_but_not_the_lane():
    result = assess(facts())
    assert result.lane == "Ready"
    assert flagged(result) == {"7.2": "fail"}


def test_the_co_payment_rounds_down():
    # 5% of 333,335 is 16,666.75, and the member pays 16,666.
    result = assess(facts(items=[Item(label="Obat", category="medicine", amount=333_335)], receipt_total=333_335))
    assert result.amount.copay == 16_666


def test_consultation_above_the_limit_is_cut():
    items = [Item(label="Konsultasi spesialis", category="consultation", amount=550_000)]
    result = assess(facts(items=items, receipt_total=550_000))
    assert (result.amount.not_covered, result.amount.payable) == (150_000, 380_000)
    assert flagged(result) == {"4.1": "fail"}


def test_the_visit_limit_caps_the_payment():
    items = [Item(label="Obat", category="medicine", amount=2_000_000)]
    result = assess(facts(items=items, receipt_total=2_000_000))
    assert (result.amount.over_limit, result.amount.payable) == (400_000, 1_500_000)


@pytest.mark.parametrize("visit", [date(2025, 12, 31), date(2027, 1, 1)])
def test_nothing_is_paid_outside_the_policy_dates(visit):
    result = assess(facts(visit_date=visit))
    assert result.amount.payable == 0
    assert (result.lane, flagged(result)) == ("Check", {"2.1": "fail"})


def test_an_invoice_is_paid_once():
    result = assess(facts(earlier_invoices=["INV-20418"]))
    assert result.amount.payable == 0
    assert (result.lane, flagged(result)) == ("Check", {"8.1": "fail"})


def test_an_item_no_clause_fits_is_held_for_a_person():
    items = [*facts().items[:3], Item(label="Fisioterapi", category="other", amount=200_000)]
    result = assess(facts(items=items, receipt_total=1_325_000))
    assert result.amount.unclear == 200_000
    assert result.lane == "Check"
    assert "no clause fits Fisioterapi" in result.lane_reasons


def test_an_unreadable_date_needs_a_check():
    result = assess(facts(unreadable=["visit_date"]))
    assert (result.lane, result.lane_reason) == ("Check", "the visit date is hard to read")


def test_totals_that_do_not_add_up_need_a_check():
    result = assess(facts(receipt_total=1_350_000))
    assert result.lane == "Check"
    assert result.amount.billed == 1_250_000  # the items count, not the printed total


@pytest.mark.parametrize(("days", "lane"), [(14, "Refer"), (15, "Ready"), (0, "Ready")])
def test_a_test_repeated_within_14_days_goes_to_an_adviser(days, lane):
    earlier = [{"name": "NS1 dengue", "on": date(2026, 12, 14) - timedelta(days=days)}]
    assert assess(facts(earlier_tests=earlier)).lane == lane


def test_an_unusual_test_goes_to_an_adviser():
    items = [*facts().items[:3], Item(label="USG", category="imaging", amount=400_000)]
    result = assess(facts(items=items, receipt_total=1_525_000, tests=["NS1 dengue", "USG abdomen"]))
    assert result.lane == "Refer"
    assert flagged(result) == {"9.1": "unclear"}


def test_refer_comes_before_check():
    earlier = [{"name": "NS1 dengue", "on": date(2026, 12, 10)}]
    assert assess(facts(earlier_tests=earlier, unreadable=["visit_date"])).lane == "Refer"


# Week 2 finish line: the engine gets every answer key right.
@pytest.mark.parametrize("key", KEYS, ids=[key["id"] for key in KEYS])
def test_the_engine_matches_the_answer_key(key):
    result = assess(ClaimFacts.model_validate(key["facts"]))
    assert result.amount.model_dump() == key["expected"]["amount"]
    assert result.lane == key["expected"]["lane"]
    assert flagged(result) == key["expected"]["flagged_clauses"]
