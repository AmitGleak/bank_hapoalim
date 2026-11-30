"""The simulated processing decision. Pure function, no I/O.

Rule source: DEP-POLICY v3, section 2 (active policy):
  an ILS deposit of 50,000 or more goes to manual review. The rule applies to ILS only;
  USD deposits are processed without conversion for the threshold.
The constants below must stay in sync with policies/DEP-POLICY_v3.md (a test checks it).
Decision reasons are shown to bankers, so they are in Hebrew.
"""

from dataclasses import dataclass
from decimal import Decimal

ACTIVE_POLICY_REF = "DEP-POLICY v3 §2"
ILS_REVIEW_THRESHOLD = Decimal("50000.00")
RETRY_POLICY_REF = "DEP-OPS v1"


@dataclass(frozen=True)
class Decision:
    status: str  # COMPLETED | REVIEW_REQUIRED | FAILED
    reason: str
    policy_ref: str


def _ils(value: Decimal) -> str:
    return f"{value:,.2f} ש״ח"


def decide(currency: str, amount: Decimal) -> Decision:
    if currency == "ILS" and amount >= ILS_REVIEW_THRESHOLD:
        return Decision(
            "REVIEW_REQUIRED",
            f"סכום של {_ils(amount)}, בגובה סף הבדיקה של {_ils(ILS_REVIEW_THRESHOLD)} או מעליו: "
            "ההפקדה מועברת לבדיקה ידנית, המתבצעת מחוץ למערכת",
            ACTIVE_POLICY_REF,
        )
    if currency == "ILS":
        return Decision(
            "COMPLETED",
            f"סכום של {_ils(amount)}, מתחת לסף הבדיקה של {_ils(ILS_REVIEW_THRESHOLD)}",
            ACTIVE_POLICY_REF,
        )
    return Decision(
        "COMPLETED",
        f"הפקדה במטבע {currency}: סף הבדיקה חל על הפקדות בשקלים בלבד, והסכום אינו מומר לשקלים",
        ACTIVE_POLICY_REF,
    )


def simulated_failure() -> Decision:
    return Decision(
        "FAILED",
        "כשל זמני מדומה בשירות הרישום; מותר ניסיון חוזר מפורש",
        RETRY_POLICY_REF,
    )
