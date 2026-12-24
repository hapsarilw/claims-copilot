"""Database tables. Each class is one SQLite table."""

from datetime import datetime, timezone

from sqlalchemy import DDL, event
from sqlmodel import Field, SQLModel


def now_utc() -> str:
    # Stored as text, because SQLite has no real date-time type.
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Claim(SQLModel, table=True):
    id: str = Field(primary_key=True)
    status: str = "open"
    lane: str
    lane_reason: str
    plan: str
    city: str
    read_by: str  # where the 14 fields came from, in words for the screen
    record: str  # JSON: what the insurer already knows, such as the policy dates
    lines: str  # JSON: the billed items, and what the policy covers of each
    received_at: str = Field(default_factory=now_utc)
    sent_by: str = ""  # the member who can follow this claim on the member pages
    questioned: bool = False  # the member asked us to look at the decision again
    # Money is whole rupiah. Never use float for money.
    billed: int
    not_covered: int
    unclear: int = 0  # items no clause fits; a person decides
    copay_percent: int
    copay: int
    over_limit: int = 0  # above the visit limit
    payable: int
    # Filled in once, when a person decides.
    decided_by: str | None = None
    decided_at: str | None = None
    decision_clause: str | None = None
    decision_reason: str | None = None


class ClaimField(SQLModel, table=True):
    """One of the 14 facts read from the documents."""

    claim_id: str = Field(foreign_key="claim.id", primary_key=True)
    name: str = Field(primary_key=True)
    position: int
    label: str
    kind: str  # text, date or money
    critical: bool = False
    value: str | None
    read_value: str | None = None  # what was read at first, kept when a person corrects the value
    quote: str
    page: str
    readable: bool = True
    doubt: str | None = None  # why a person must look at it
    confirmed_by: str | None = None
    confirmed_at: str | None = None


class PolicyCheck(SQLModel, table=True):
    claim_id: str = Field(foreign_key="claim.id", primary_key=True)
    clause: str = Field(primary_key=True)
    result: str  # pass, fail or unclear
    summary: str
    clause_text: str


class Message(SQLModel, table=True):
    """What people wrote to each other about a claim."""

    id: int | None = Field(default=None, primary_key=True)
    claim_id: str = Field(foreign_key="claim.id", index=True)
    at: str = Field(default_factory=now_utc)
    author: str
    kind: str  # asked, replied, referred, advised or questioned
    text: str


class WatchedClinic(SQLModel, table=True):
    """Claims from this clinic always go to the Check lane."""

    name: str = Field(primary_key=True)
    since: str = Field(default_factory=now_utc)
    by: str


class AuditEvent(SQLModel, table=True):
    """What happened, who did it and when. Rows are only ever added."""

    id: int | None = Field(default=None, primary_key=True)
    claim_id: str = Field(foreign_key="claim.id", index=True)
    at: str = Field(default_factory=now_utc)
    actor: str
    action: str
    detail: str


# The database itself refuses to change or delete an audit row, so a bug in our
# own code cannot rewrite history.
for operation in ("UPDATE", "DELETE"):
    event.listen(
        AuditEvent.__table__,
        "after_create",
        DDL(
            f"CREATE TRIGGER audit_no_{operation.lower()} BEFORE {operation} ON auditevent "
            "BEGIN SELECT RAISE(ABORT, 'audit rows cannot be changed'); END"
        ),
    )
