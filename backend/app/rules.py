"""The rules engine: the amount to pay and the lane, worked out from the policy.

Like guards.py, this file has no database and no web code. It takes the facts of
one claim and returns the same answer every time, so a test can check it against
an answer key. No AI runs here: in week 3 the AI reads the documents into
ClaimFacts, and this engine does the sums.

The policy itself is data, in data/policy.json, so a clause can change without
a code change.
"""

import json
from datetime import date
from functools import cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

DATA = Path(__file__).resolve().parent.parent / "data"

Category = Literal["consultation", "laboratory", "imaging", "medicine", "vitamin", "cosmetic", "admin", "other"]
Result = Literal["pass", "fail", "unclear"]
Lane = Literal["Ready", "Check", "Refer"]

# The words the lane reason uses for a field that cannot be read.
FIELD_WORDS = {"visit_date": "visit date", "total_billed": "receipt total", "member_name": "member name", "diagnosis": "diagnosis"}


# ---------- The policy ----------


class Plan(BaseModel):
    copay_percent: int
    visit_limit: int


class Clause(BaseModel):
    id: str
    title: str
    text: str
    covers: list[Category] = []
    excludes: list[Category] = []
    unless_diagnosis: list[str] = []  # an excluded item is covered when it is prescribed for one of these


class Policy(BaseModel):
    name: str
    plans: dict[str, Plan]
    consultation_limit: int
    repeat_test_days: int
    clauses: list[Clause]

    def clause(self, clause_id: str) -> Clause:
        return next(clause for clause in self.clauses if clause.id == clause_id)

    def clause_for(self, category: Category) -> Clause | None:
        """The clause that covers or excludes this kind of item, if there is one."""
        return next((c for c in self.clauses if category in c.covers or category in c.excludes), None)


class ExpectedTests(BaseModel):
    note: str
    by_diagnosis_code: dict[str, list[str]]


@cache
def load_policy() -> Policy:
    return Policy.model_validate_json((DATA / "policy.json").read_text(encoding="utf-8"))


@cache
def load_expected_tests() -> ExpectedTests:
    return ExpectedTests.model_validate_json((DATA / "expected_tests.json").read_text(encoding="utf-8"))


# ---------- The claim ----------


class Item(BaseModel):
    """One line of the bill. The label is the words on the invoice."""

    label: str
    category: Category
    amount: int


class EarlierTest(BaseModel):
    name: str
    on: date


class ClaimFacts(BaseModel):
    """What the engine needs to know. In week 3 the AI fills this in."""

    plan: str
    policy_start: date
    policy_end: date
    visit_date: date | None  # None until a person confirms a date nobody could read
    diagnosis_code: str
    invoice_number: str | None
    items: list[Item]
    receipt_total: int | None
    tests: list[str] = []  # from the medical summary; a bill often lumps them into one line
    vitamin_prescribed: bool = False  # the medical summary lists a vitamin or supplement under treatment
    unreadable: list[str] = []  # fields that cannot be read, until a person confirms them
    to_check: list[str] = []  # fields that were read, but have another open doubt
    earlier_invoices: list[str] = []  # invoices this member already claimed
    earlier_tests: list[EarlierTest] = []  # tests this member already claimed
    watched_clinic: str | None = None  # the team lead asked for a check on every claim from here


# ---------- The answer ----------


class Line(BaseModel):
    label: str
    amount: int
    covered: int
    clause: str | None  # None when no clause fits the item
    result: Result


class Check(BaseModel):
    clause: str
    result: Result
    summary: str
    clause_text: str


class Amount(BaseModel):
    billed: int
    not_covered: int
    unclear: int  # items no clause fits; a person decides
    copay_percent: int
    copay: int
    over_limit: int
    payable: int


class Assessment(BaseModel):
    amount: Amount
    lines: list[Line]
    checks: list[Check]
    lane: Lane
    lane_reasons: list[str]

    @property
    def lane_reason(self) -> str:
        return self.lane_reasons[0] if self.lane_reasons else "everything matches the policy"


def rupiah(amount: int) -> str:
    return f"Rp {amount:,}"


def total_problem(total: int, items: int) -> str:
    """What to tell the assessor about a printed total. It changes when an item is corrected."""
    if total == items:
        return "The total now matches the invoice items. Confirm it."
    return f"The total is {rupiah(total)}, but the invoice items add up to {rupiah(items)}."


def has_exception(clause: Clause, claim: ClaimFacts) -> bool:
    return any(claim.diagnosis_code.startswith(code) for code in clause.unless_diagnosis)


def exception_holds(clause: Clause, claim: ClaimFacts) -> bool:
    """Both halves of clause 7.2: a diagnosed deficiency, and a prescription in the medical summary."""
    return has_exception(clause, claim) and claim.vitamin_prescribed


def field_words(name: str) -> str:
    return FIELD_WORDS.get(name, name.replace("_", " "))


def assess(claim: ClaimFacts, policy: Policy | None = None, expected: ExpectedTests | None = None) -> Assessment:
    policy = policy or load_policy()
    expected = expected or load_expected_tests()
    plan = policy.plans[claim.plan]
    checks: list[Check] = []

    def check(clause_id: str, result: Result, summary: str) -> None:
        checks.append(Check(clause=clause_id, result=result, summary=summary, clause_text=policy.clause(clause_id).text))

    # 1. Two rules stop the whole claim: an inactive policy, or an invoice paid before.
    # A missing date or number is not a failure: the claim is worked out again once a person fills it in.
    active = claim.visit_date is None or claim.policy_start <= claim.visit_date <= claim.policy_end
    used_before = claim.invoice_number in claim.earlier_invoices
    if claim.visit_date is None:
        check("2.1", "unclear", "This needs the visit date.")
    elif active:
        check("2.1", "pass", "Policy was active on the visit date.")
    else:
        check("2.1", "fail", f"Policy was not active on {claim.visit_date:%d %b %Y}.")
    if claim.invoice_number is None:
        check("8.1", "unclear", "This needs the invoice number.")
    elif used_before:
        check("8.1", "fail", f"Invoice {claim.invoice_number} was claimed before.")
    else:
        check("8.1", "pass", f"Invoice {claim.invoice_number} has not been claimed before.")

    # 2. Match each item to the clause that covers or excludes it.
    lines: list[Line] = []
    consultation_left = policy.consultation_limit
    for item in claim.items:
        clause = policy.clause_for(item.category)
        if not active or used_before:
            stop = "2.1" if not active else "8.1"
            lines.append(Line(label=item.label, amount=item.amount, covered=0, clause=stop, result="fail"))
        elif clause is None:
            lines.append(Line(label=item.label, amount=item.amount, covered=0, clause=None, result="unclear"))
        elif item.category in clause.excludes and not exception_holds(clause, claim):
            lines.append(Line(label=item.label, amount=item.amount, covered=0, clause=clause.id, result="fail"))
        elif item.category == "consultation":
            covered = min(item.amount, consultation_left)
            consultation_left -= covered
            result: Result = "pass" if covered == item.amount else "fail"
            lines.append(Line(label=item.label, amount=item.amount, covered=covered, clause=clause.id, result=result))
        else:
            lines.append(Line(label=item.label, amount=item.amount, covered=item.amount, clause=clause.id, result="pass"))

    # 3. The sums. Money is whole rupiah, and the co-payment rounds down (clause 3.1).
    billed = sum(line.amount for line in lines)
    covered = sum(line.covered for line in lines)
    unclear = sum(line.amount for line in lines if line.result == "unclear")
    not_covered = billed - covered - unclear
    copay = covered * plan.copay_percent // 100
    over_limit = max(0, covered - copay - plan.visit_limit)
    amount = Amount(
        billed=billed,
        not_covered=not_covered,
        unclear=unclear,
        copay_percent=plan.copay_percent,
        copay=copay,
        over_limit=over_limit,
        payable=covered - copay - over_limit,
    )

    # 4. One check for each clause the items touched, in clause order.
    if active and not used_before:
        for clause in policy.clauses:
            touched = [line for line in lines if line.clause == clause.id]
            if not touched:
                continue
            labels = f"{', '.join(line.label for line in touched)}, {rupiah(sum(line.amount for line in touched))}"
            if clause.excludes and exception_holds(clause, claim):
                check(clause.id, "pass", f"{labels}, is covered: prescribed for a diagnosed deficiency ({claim.diagnosis_code}).")
            elif clause.excludes and has_exception(clause, claim):
                check(clause.id, "fail", f"{labels}, is not covered: the medical summary does not prescribe it.")
            elif clause.excludes:
                check(clause.id, "fail", f"{labels}, is not covered.")
            elif any(line.result == "fail" for line in touched):
                cut = sum(line.amount - line.covered for line in touched)
                check(clause.id, "fail", f"{rupiah(cut)} is above the {rupiah(policy.consultation_limit)} consultation limit.")
            else:
                check(clause.id, "pass", f"{labels}, is covered.")
        if over_limit:
            check("4.3", "fail", f"{rupiah(over_limit)} is above the {rupiah(plan.visit_limit)} limit per visit.")
        else:
            check("4.3", "pass", f"Benefit is within the {rupiah(plan.visit_limit)} limit per visit.")

    # 5. The lane. The first rule that is true wins: Refer, then Check, then Ready.
    refer = medical_questions(claim, policy, expected)
    if refer:
        check("9.1", "unclear", refer[0][0].upper() + refer[0][1:] + ".")
    elif claim.tests:
        check("9.1", "pass", "Every test usually goes with the diagnosis.")

    doubts = [f"the {field_words(name)} is hard to read" for name in claim.unreadable]
    if claim.receipt_total not in (None, billed):
        doubts.append(f"the receipt total of {rupiah(claim.receipt_total)} does not match the items, {rupiah(billed)}")
    if used_before:
        doubts.append(f"invoice {claim.invoice_number} was claimed before")
    if not active:
        doubts.append("the policy was not active on the visit date")
    doubts += [f"no clause fits {line.label}" for line in lines if line.result == "unclear"]
    doubts += [f"the {field_words(name)} needs a check" for name in claim.to_check]
    if claim.watched_clinic:
        doubts.append(f"every claim from {claim.watched_clinic} gets a check")

    lane: Lane = "Refer" if refer else "Check" if doubts else "Ready"
    checks.sort(key=lambda c: tuple(int(part) for part in c.clause.split(".")))
    return Assessment(amount=amount, lines=lines, checks=checks, lane=lane, lane_reasons=refer + doubts)


def medical_questions(claim: ClaimFacts, policy: Policy, expected: ExpectedTests) -> list[str]:
    """Reasons to send the claim to a medical adviser (clause 9.1)."""
    usual = expected.by_diagnosis_code.get(claim.diagnosis_code, [])
    questions = []
    for test in claim.tests:
        for earlier in claim.earlier_tests if claim.visit_date else []:
            days = (claim.visit_date - earlier.on).days
            if earlier.name == test and 0 < days <= policy.repeat_test_days:
                questions.append(f"{test} was also done {days} days earlier")
        if test not in usual:
            questions.append(f"{test} does not usually go with diagnosis {claim.diagnosis_code}")
    return questions


def load_answer_keys() -> list[dict]:
    """The 50 sample claims, with the answer the engine must give."""
    return [json.loads(path.read_text(encoding="utf-8")) for path in sorted((DATA / "answer_keys").glob("*.json"))]
