"""The safety rules. Plain functions with no database and no web code, so they
are easy to read and easy to test.

Each function returns nothing when the rule holds and raises RuleError when it
does not.
"""

from datetime import date

from .errors import RuleError
from .models import Claim, ClaimField, PolicyCheck
from .schemas import DecisionIn


def is_open_doubt(field: ClaimField) -> bool:
    return field.doubt is not None and field.confirmed_at is None


def check_claim_is_open(claim: Claim) -> None:
    if claim.status == "received":
        raise RuleError(409, "not_read", "The documents of this claim have not been read yet.")
    if claim.status != "open":
        raise RuleError(409, "already_decided", f"This claim was already decided by {claim.decided_by}.")


def clean_text(text: str, message: str = "Write something first.") -> str:
    if not text.strip():
        raise RuleError(422, "text_needed", message, ["text"])
    return text.strip()


def check_picture(name: str, picture: bytes, most: int) -> str:
    """Return the file type, from the file itself. The name and type sent by the browser are not trusted."""
    if len(picture) > most:
        raise RuleError(422, "too_large", f"The {name} is larger than {most // 1_000_000} MB.", [name])
    if picture.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if picture.startswith(b"\xff\xd8\xff"):
        return "jpg"
    raise RuleError(422, "not_a_picture", f"The {name} must be a JPEG or PNG picture.", [name])


def clean_value(field: ClaimField, value: str) -> str:
    """Return the value without extra spaces, or refuse it."""
    value = value.strip()
    if not value:
        raise RuleError(422, "empty_value", f"{field.label} cannot be empty.", [field.name])
    if field.kind == "date":
        try:
            value = date.fromisoformat(value).isoformat()
        except ValueError:
            raise RuleError(422, "bad_date", f"{field.label} must be a real date.", [field.name]) from None
    if field.kind == "money" and not (value.isascii() and value.isdigit()):
        raise RuleError(422, "bad_amount", f"{field.label} must be whole rupiah.", [field.name])
    return value


def check_decision(decision: DecisionIn, fields: list[ClaimField], checks: list[PolicyCheck], payable: int) -> None:
    doubts = [field for field in fields if is_open_doubt(field)]
    if decision.action == "approve" and doubts:
        labels = ", ".join(field.label.lower() for field in doubts)
        raise RuleError(409, "open_doubts", f"Confirm the {labels} before you approve.", [f.name for f in doubts])
    if decision.action == "approve" and payable <= 0:
        raise RuleError(409, "nothing_to_pay", "This claim pays Rp 0, so there is nothing to approve. Reject it, or ask the member.")

    if decision.action != "approve" and not (decision.reason or "").strip():
        raise RuleError(422, "reason_needed", "Write a reason first.", ["reason"])

    if decision.action == "reject":
        if not decision.clause:
            raise RuleError(422, "clause_needed", "Choose the policy clause for this rejection.", ["clause"])
        if decision.clause not in {check.clause for check in checks}:
            raise RuleError(422, "unknown_clause", f"Clause {decision.clause} was not checked on this claim.", ["clause"])
