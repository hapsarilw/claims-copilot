"""A rules engine for life insurance claims, from data/life/policy.json. No screen uses it yet.

It works like rules.py: facts in, the same answer every time, and no AI. The
answer has the amount in parts, one check for each clause that mattered, the
lane, who is paid what, and which specialist must look.

Two things differ from health claims. Refer still means a medical question.
Legal, fraud and reinsurance questions go to the Check lane, with the name of
the specialist in `escalate`. And the engine never cancels a policy: a fact that
was not disclosed is a question for people.
"""

import calendar
import json
from datetime import date, timedelta
from functools import cache
from typing import Literal

from pydantic import BaseModel

from .rules import DATA, Check, Lane, Result, rupiah

Specialist = Literal["underwriting", "legal", "fraud", "reinsurance"]


class Beneficiary(BaseModel):
    name: str
    relation: str
    share: int  # percent
    born: date
    alive: bool = True
    caused_death: bool = False  # suspected; a person decides


class LifeFacts(BaseModel):
    plan: str
    sum_assured: int
    start: date
    born: date  # the true date of birth
    stated_born: date | None = None  # the date on the policy, when it is different
    smoker: bool = False
    stated_smoker: bool | None = None
    premium: int  # one instalment
    premium_every_months: int
    paid_to: date  # premiums are paid up to this date
    reinstated_on: date | None = None
    premiums_paid: int = 0  # since the start or the last reinstatement
    cash_value: int = 0
    loan: int = 0
    loan_since: date | None = None

    event: Literal["death", "critical_illness", "maturity"]
    event_on: date  # date of death, diagnosis or maturity
    reported_on: date
    documents: list[str]
    abroad: bool = False
    cause: Literal["illness", "accident", "suicide", "homicide", "crime", "war"] | None = None
    accident_on: date | None = None
    accident_rider: int = 0
    accident_exclusions: list[str] = []
    public_transport: bool = False
    other_accident_cover: int = 0  # paid or payable from other policies on the same life
    critical_rider: int = 0
    critical_paid: int = 0  # early or major benefit paid before
    diagnosis_code: str = ""
    died_on: date | None = None  # when the insured died after a diagnosis
    matures_on: date | None = None
    undisclosed: list[str] = []
    yearly_income: int | None = None
    policies_in_180_days: int = 0
    policyholder: str = ""
    beneficiaries: list[Beneficiary] = []


class Payee(BaseModel):
    name: str
    amount: int
    guardian: bool = False


class LifeAssessment(BaseModel):
    payable: int
    parts: dict[str, int]  # deductions are negative; only parts that are not zero
    checks: list[Check]
    lane: Lane
    lane_reasons: list[str]
    escalate: list[Specialist]
    payees: list[Payee]
    reinsurer_share: int
    approvals: int  # how many people must approve
    pay_within_days: int


@cache
def load_life_policy() -> dict:
    return json.loads((DATA / "life" / "policy.json").read_text(encoding="utf-8"))


def load_life_samples() -> list[dict]:
    return json.loads((DATA / "life" / "sample_claims.json").read_text(encoding="utf-8"))


def add_months(day: date, months: int) -> date:
    """The same day of a later month, or its last day when the month is shorter."""
    year, month = divmod(day.year * 12 + day.month - 1 + months, 12)
    return date(year, month + 1, min(day.day, calendar.monthrange(year, month + 1)[1]))


def age_on(born: date, day: date) -> int:
    return day.year - born.year - ((day.month, day.day) < (born.month, born.day))


def split(amount: int, people: list[Beneficiary]) -> list[int]:
    """Whole rupiah by share. What rounding leaves over goes to the largest share."""
    whole = sum(person.share for person in people)
    parts = [amount * person.share // whole for person in people]
    parts[max(range(len(people)), key=lambda i: people[i].share)] += amount - sum(parts)
    return parts


def assess_life(claim: LifeFacts, policy: dict | None = None) -> LifeAssessment:
    policy = policy or load_life_policy()
    plan, limits = policy["plans"][claim.plan], policy["limits"]
    texts = {clause["id"]: clause["text"] for clause in policy["clauses"]}
    on, since = claim.event_on, max(claim.start, claim.reinstated_on or claim.start)
    checks: list[Check] = []
    parts: dict[str, int] = {}
    reasons: list[str] = []
    medical: list[str] = []
    escalate: list[Specialist] = []

    def check(clause: str, result: Result, summary: str, reason: str | None = None, to: Specialist | None = None) -> None:
        checks.append(Check(clause=clause, result=result, summary=summary, clause_text=texts[clause]))
        if reason:
            reasons.append(reason)
        if to and to not in escalate:
            escalate.append(to)

    # 1. Is the policy in force, and which premiums are still owed?
    interest = 0
    if claim.loan and claim.loan_since:
        interest = claim.loan * limits["loan_interest_percent"] * (on - claim.loan_since).days // (100 * 365)
    debt = claim.loan + interest
    owed = 0  # instalments
    while add_months(claim.paid_to, owed * claim.premium_every_months) < on:
        owed += 1
    in_grace = on <= claim.paid_to + timedelta(days=limits["grace_days"])
    lent = max(0, claim.cash_value - debt) // claim.premium if plan["automatic_premium_loan"] else 0
    active = on >= claim.start and (in_grace or owed <= lent)
    if not active:
        check("10.1", "fail", f"The policy was not in force on {on:%d %b %Y}.", "the policy was not in force on the date of the event")
    else:
        check("10.1", "pass", "The policy was in force.")
        if not in_grace:
            check("10.2", "pass", f"The cash value paid {owed} premiums.")

    # 2. The benefit itself.
    if active and claim.event == "death":
        death_benefit(claim, policy, since, parts, check)
        if claim.undisclosed:
            if on < add_months(since, limits["contestable_months"]):
                check("13.1", "unclear", f"Not disclosed: {', '.join(claim.undisclosed)}.", to="underwriting")
                medical.append("a health fact was not disclosed, and the claim is in the first 24 months")
            else:
                check("13.1", "pass", "The contestable period is over, so an undisclosed fact changes nothing.")
    elif active and claim.event == "critical_illness":
        critical_benefit(claim, policy, since, parts, check)
    elif active:
        if not plan["maturity_benefit"] or claim.matures_on is None or on < claim.matures_on:
            check("11.3", "fail", "This policy has no maturity benefit on this date.", "no maturity benefit is due")
        else:
            parts["maturity_benefit"] = claim.sum_assured - claim.critical_paid
            check("11.3", "pass", "The policy reached the end of its term.")

    # 3. Debts and premiums in advance. A critical illness claim leaves the loan on the policy.
    at_risk = parts.get("death_benefit", 0) + parts.get("accident_benefit", 0) + parts.get("critical_benefit", 0)
    if sum(parts.values()) > 0:
        if owed:
            parts["premiums_due"] = -owed * claim.premium
        if claim.event != "critical_illness":
            parts["loan"], parts["loan_interest"] = -claim.loan, -interest
        ahead = 0
        while add_months(claim.paid_to, -(ahead + 1) * claim.premium_every_months) >= on:
            ahead += 1
        if claim.event == "death" and at_risk and ahead:
            parts["premiums_returned"] = ahead * claim.premium
    parts = {name: amount for name, amount in parts.items() if amount}
    payable = max(0, sum(parts.values()))

    # 4. Who is paid.
    payees = share_out(claim, payable, limits, check)

    # 5. Documents, deadline, reinsurance and signs of fraud.
    wanted = [*policy["documents"]["always"], *policy["documents"][claim.event]]
    if claim.event == "death" and claim.cause != "illness":
        wanted += policy["documents"]["unnatural_death"]
    if claim.event == "death" and claim.abroad:
        wanted += policy["documents"]["death_abroad"]
    missing = [name for name in wanted if name not in claim.documents]
    late = (claim.reported_on - on).days > limits["claim_within_days"] and claim.event != "maturity"
    if missing or late:
        told = [*([f"missing: {', '.join(missing)}"] if missing else []), *(["sent after the deadline"] if late else [])]
        check("18.1", "unclear", f"{'; '.join(told).capitalize()}.".replace("_", " "), "the documents or the deadline need a look")

    if claim.event != "maturity" and on < add_months(since, limits["contestable_months"]):
        large = claim.yearly_income is not None and claim.sum_assured > limits["income_multiple"] * claim.yearly_income
        many = claim.policies_in_180_days >= limits["many_policies"]
        if large or many:
            check("19.1", "unclear", "The cover is large for the income, or many policies were bought together.", "there are signs to review for fraud", "fraud")

    reinsured = max(0, at_risk - limits["retention_per_life"])
    if reinsured:
        check("18.2", "pass", f"The reinsurer pays {rupiah(reinsured)}.", "the reinsurer must be told before payment", "reinsurance")

    checks.sort(key=lambda c: tuple(int(part) for part in c.clause.split(".")))
    return LifeAssessment(
        payable=payable,
        parts=parts,
        checks=checks,
        lane="Refer" if medical else "Check" if reasons else "Ready",
        lane_reasons=medical + reasons,
        escalate=escalate,
        payees=payees,
        reinsurer_share=reinsured,
        approvals=next(step["people"] for step in policy["approvals"] if step["up_to"] is None or payable <= step["up_to"]),
        pay_within_days=min(limits["pay_within_days"], limits["regulation_pay_within_days"]),
    )


def death_benefit(claim: LifeFacts, policy: dict, since: date, parts: dict[str, int], check) -> None:
    limits, on = policy["limits"], claim.event_on
    if claim.cause in ("crime", "war"):
        check("12.3", "fail", "This cause of death is excluded.", "the cause of death is excluded")
        parts["cash_value"] = claim.cash_value
        return
    if claim.cause == "suicide" and on < add_months(since, limits["suicide_months"]):
        check("12.2", "fail", "Suicide in the first 24 months returns the premiums.", "suicide in the first 24 months")
        parts["premiums_returned"] = claim.premiums_paid
        return
    if claim.cause == "illness" and (on - since).days < limits["illness_waiting_days"]:
        check("12.1", "fail", "Death from illness in the waiting period returns the premiums.", "death in the waiting period")
        parts["premiums_returned"] = claim.premiums_paid
        return

    benefit = claim.sum_assured
    paid, right = rate(claim, policy, stated=True), rate(claim, policy, stated=False)
    if paid != right:
        benefit = min(benefit, benefit * paid // right)
        check("13.2", "fail", f"At the right rate, the premium buys {rupiah(benefit)}.", "the age or smoking status on the policy is wrong")
    percent = policy["child_benefit_percent"].get(str(age_on(claim.born, on)))
    if percent and claim.cause != "accident":
        benefit = benefit * percent // 100
        check("11.2", "fail", f"At this age, the benefit is {percent}%.")
    parts["death_benefit"] = max(0, benefit - claim.critical_paid)
    check("11.1", "pass", f"The death benefit is {rupiah(parts['death_benefit'])}.")

    if claim.cause == "accident" and claim.accident_rider and claim.accident_on:
        if claim.accident_exclusions:
            told = ", ".join(policy["accident_exclusions"][name] for name in claim.accident_exclusions)
            check("14.2", "fail", f"The accident rider pays nothing: {told}.", "an accident exclusion applies")
        elif (on - claim.accident_on).days > limits["accident_death_within_days"] or age_on(claim.born, claim.accident_on) > limits["accident_max_age"]:
            check("14.1", "fail", "The accident rider does not apply to this date or age.", "the accident rider does not apply")
        else:
            rider = claim.accident_rider * (limits["public_transport_multiplier"] if claim.public_transport else 1)
            room = max(0, limits["accident_cap_per_life"] - claim.other_accident_cover)
            parts["accident_benefit"] = min(rider, room)
            check("14.1", "pass", f"The accident rider is {rupiah(rider)}.")
            if rider > room:
                check("14.3", "fail", f"{rupiah(rider - room)} is above the accident limit for one life.")


def critical_benefit(claim: LifeFacts, policy: dict, since: date, parts: dict[str, int], check) -> None:
    limits, on = policy["limits"], claim.event_on
    found = next((item for code, item in policy["critical_illnesses"].items() if claim.diagnosis_code.startswith(code)), None)
    if (on - since).days < limits["critical_waiting_days"]:
        check("15.2", "fail", "The diagnosis is in the waiting period.", "the diagnosis is in the waiting period")
    elif claim.died_on and (claim.died_on - on).days < limits["critical_survival_days"]:
        check("15.2", "fail", "The insured died within 14 days, so this is a death claim.", "the survival period was not reached")
    elif found is None:
        check("15.1", "unclear", f"{claim.diagnosis_code} is not on the list of critical illnesses.", "the diagnosis is not on the list")
    else:
        benefit = claim.critical_rider
        if found["stage"] == "early":
            benefit = min(benefit * limits["critical_early_percent"] // 100, limits["critical_early_cap"])
        parts["critical_benefit"] = max(0, benefit - claim.critical_paid)
        check("15.1", "pass", f"{found['name']}, {found['stage']} stage.")


def rate(claim: LifeFacts, policy: dict, stated: bool) -> int:
    born = (claim.stated_born or claim.born) if stated else claim.born
    smoker = claim.stated_smoker if stated and claim.stated_smoker is not None else claim.smoker
    age = age_on(born, claim.start)
    band = next(band for band in policy["annual_rate_per_million"] if band["age"][0] <= age <= band["age"][1])
    return band["smoker" if smoker else "non_smoker"]


def share_out(claim: LifeFacts, payable: int, limits: dict, check) -> list[Payee]:
    if not payable:
        return []
    if claim.event != "death":
        return [Payee(name=claim.policyholder, amount=payable)]
    if any(person.caused_death for person in claim.beneficiaries):
        check("12.4", "fail", "A beneficiary may have caused the death, so their share goes to the others.", "a beneficiary may have caused the death", "legal")
    people = [person for person in claim.beneficiaries if person.alive and not person.caused_death]
    if not people or sum(person.share for person in claim.beneficiaries) != 100:
        check("17.1", "unclear", "The shares do not add up to 100%, or nobody is left to pay.", "the legal heirs or the shares must be settled", "legal")
        return []
    check("17.1", "pass", f"The benefit is split between {len(people)}.")
    payees = [
        Payee(name=person.name, amount=amount, guardian=age_on(person.born, claim.event_on) < limits["adult_age"])
        for person, amount in zip(people, split(payable, people), strict=True)
    ]
    if any(payee.guardian for payee in payees):
        check("17.2", "unclear", "A share goes to a guardian.", "a beneficiary is under 18")
    return payees
