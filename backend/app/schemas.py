"""The shape of every request and response.

FastAPI turns these classes into an OpenAPI schema, and the front end generates
its TypeScript types from that schema.
"""

from typing import Literal

from pydantic import BaseModel

Page = Literal["receipt", "invoice", "summary"]
Action = Literal["approve", "ask", "refer", "reject"]
Status = Literal["open", "approved", "waiting_for_member", "referred", "rejected"]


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
    decision: DecisionOut | None


class ClaimRow(BaseModel):
    """One claim in the list."""

    id: str
    member: str
    lane: Literal["Ready", "Check", "Refer"]
    status: Status


class FieldUpdate(BaseModel):
    value: str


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
