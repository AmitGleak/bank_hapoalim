"""The simulated processing decision. Pure function, no I/O.

Rule source: DEP-POLICY v3, section 2 (active policy):
  an ILS deposit of 50,000 or more goes to manual review. The rule applies to ILS only;
  USD deposits are processed without conversion for the threshold.
The policy documents themselves are written in a later step (policies/); the constants
below must stay in sync with them.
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


def decide(currency: str, amount: Decimal) -> Decision:
    if currency == "ILS" and amount >= ILS_REVIEW_THRESHOLD:
        return Decision(
            "REVIEW_REQUIRED",
            f"ILS amount {amount} is at or above the {ILS_REVIEW_THRESHOLD} ILS review threshold; "
            "manual review is performed outside the system",
            ACTIVE_POLICY_REF,
        )
    if currency == "ILS":
        return Decision(
            "COMPLETED", f"ILS amount {amount} is below the {ILS_REVIEW_THRESHOLD} ILS review threshold", ACTIVE_POLICY_REF
        )
    return Decision(
        "COMPLETED",
        f"{currency} deposit: the review threshold applies to ILS only and {currency} is not converted",
        ACTIVE_POLICY_REF,
    )


def simulated_failure() -> Decision:
    return Decision(
        "FAILED",
        "Simulated recoverable failure from the downstream posting service; an explicit retry is allowed",
        RETRY_POLICY_REF,
    )
