"""The four people of the demo. There is no login yet, so the server names them. It never trusts a name sent by the browser."""

from pydantic import BaseModel

ASSESSOR = "Bima Prakoso"
ADVISER = "Dr. Lina Hartono"
LEAD = "Maria Tanod"


class Member(BaseModel):
    """What the insurer already knows about the member who uses the member pages."""

    name: str
    plan: str
    policy_start: str
    policy_end: str
    account_ending: str


MEMBER = Member(name="Ratna Wibowo", plan="Care Silver", policy_start="2026-01-01", policy_end="2026-12-31", account_ending="4417")
