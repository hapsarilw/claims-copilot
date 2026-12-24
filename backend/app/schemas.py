"""The shape of every request and response.

FastAPI turns these classes into an OpenAPI schema, and the front end generates
its TypeScript types from that schema.
"""

from typing import Literal

from pydantic import BaseModel, Field

Page = Literal["receipt", "invoice", "summary"]
Action = Literal["approve", "ask", "refer", "reject"]
Status = Literal["received", "open", "approved", "waiting_for_member", "referred", "rejected"]


class ReadField(BaseModel):
    """What the AI model will return for each field in week 3."""

    value: str | None  # None when the text cannot be read
    quote: str  # the exact words on the page
    page: Page
    readable: bool


class FieldOut(ReadField):
    name: str
    label: str
    kind: Literal["text", "date", "money"]
    critical: bool
    doubt: str | None
    confirmed_by: str | None
    is_open_doubt: bool


class CheckOut(BaseModel):
    clause: str
    result: Literal["pass", "fail", "unclear"]
    summary: str
    clause_text: str


class AmountOut(BaseModel):
    billed: int
    not_covered: int
    unclear: int
    copay_percent: int
    copay: int
    over_limit: int
    payable: int


class ItemOut(BaseModel):
    label: str
    amount: int
    covered: int
    result: Literal["pass", "fail", "unclear"]


class DocumentOut(BaseModel):
    page: Page
    title: str
    url: str


class DecisionOut(BaseModel):
    decided_by: str
    decided_at: str
    clause: str | None
    reason: str | None


class MessageOut(BaseModel):
    at: str
    author: str
    kind: Literal["asked", "replied", "referred", "advised", "questioned"]
    text: str


class MedicalOut(BaseModel):
    """What a medical adviser needs to know about one test on this claim."""

    test: str
    on: str | None
    earlier_on: str | None  # the same test, claimed before
    days: int | None
    usual: bool  # whether it usually goes with the diagnosis


class ClaimOut(BaseModel):
    """Everything the review screen needs, in one response."""

    id: str
    status: Status
    lane: Literal["Ready", "Check", "Refer"]
    lane_reason: str
    plan: str
    provider: str
    city: str
    read_by: str
    documents: list[DocumentOut]
    fields: list[FieldOut]
    open_doubts: list[str]
    checks: list[CheckOut]
    amount: AmountOut
    items: list[ItemOut]
    received_at: str
    questioned: bool
    messages: list[MessageOut]
    medical: list[MedicalOut]
    decision: DecisionOut | None


class ClaimRow(BaseModel):
    """One claim in the queue."""

    id: str
    member: str
    lane: Literal["Ready", "Check", "Refer"]
    lane_reason: str
    status: Status
    payable: int
    received_at: str
    questioned: bool


class ReferralRow(BaseModel):
    id: str
    question: str
    sent_by: str
    sent_at: str


class AdviceIn(BaseModel):
    answer: Literal["necessary", "not_necessary", "more_information"]
    reason: str = Field(max_length=2000)


class MessageIn(BaseModel):
    text: str = Field(max_length=2000)


class Deduction(BaseModel):
    label: str
    amount: int


class MemberClaim(BaseModel):
    """What the member sees. It leaves out the lane, the doubts and the names of the policy checks."""

    id: str
    status: Literal["received", "checking", "needs_reply", "approved", "rejected"]
    provider: str | None
    received_at: str
    decided_at: str | None
    decided_by: str | None
    billed: int
    deductions: list[Deduction]
    payable: int
    notes: list[str]  # why something is not paid, in the words of the policy
    question: str | None  # what the assessor needs from the member
    reason: str | None  # why the claim was rejected
    expected_on: str | None
    account_ending: str
    questioned: bool


class Measure(BaseModel):
    name: str
    value: float | None  # None when the app does not measure it
    goal: float
    unit: Literal["days", "minutes", "%", ""]
    met: bool | None


class WeekOut(BaseModel):
    label: str
    days: float


class ClinicOut(BaseModel):
    name: str
    claims: int
    critical_right: float
    lane_changed: float | None
    watched: bool


class QualityOut(BaseModel):
    source: Literal["sample", "demo"]
    claims: int
    measures: list[Measure]
    weeks: list[WeekOut]
    clinics: list[ClinicOut]
    attention: str | None  # the clinic that needs action first


class WatchIn(BaseModel):
    watched: bool


class WatchOut(BaseModel):
    name: str
    watched: bool
    claims_changed: int


class FieldUpdate(BaseModel):
    value: str


class ItemUpdate(BaseModel):
    amount: int = Field(gt=0, le=1_000_000_000, strict=True)  # whole rupiah


class DecisionIn(BaseModel):
    action: Action
    clause: str | None = None
    reason: str | None = None


class AuditOut(BaseModel):
    at: str
    actor: str
    action: str
    detail: str


class ErrorOut(BaseModel):
    """Every error has this shape, so the front end handles only one."""

    code: str
    message: str
    fields: list[str] = []
