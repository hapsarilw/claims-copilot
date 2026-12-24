"""The printed guide must cover the policy the app uses."""

from datetime import date

from app.rules import load_expected_tests, load_policy, rupiah
from tools.make_policy_reference import EXPLAIN, page


def test_every_clause_is_explained():
    assert list(EXPLAIN) == [clause.id for clause in load_policy().clauses]


def test_the_guide_shows_the_limits_tests_and_examples_the_app_uses():
    guide, policy = page(date(2026, 12, 24)), load_policy()
    for plan in policy.plans.values():
        assert rupiah(plan.visit_limit) in guide
    for code in load_expected_tests().by_diagnosis_code:
        assert code in guide
    assert "Pay member</td><td class=n>Rp 1,068,750" in guide  # CLM-24817
    assert "Pay member</td><td class=n>Rp 1,000,000" in guide  # SC-001, cut at the visit limit
