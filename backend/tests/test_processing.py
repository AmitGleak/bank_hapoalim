"""Unit tests for the DEP-POLICY v3 §2 amount rule."""

from decimal import Decimal

import pytest

from app.processing.rules import ACTIVE_POLICY_REF, decide


@pytest.mark.parametrize(
    ("currency", "amount", "expected"),
    [
        ("ILS", "49999.99", "COMPLETED"),
        ("ILS", "50000.00", "REVIEW_REQUIRED"),  # threshold is inclusive
        ("ILS", "70000.00", "REVIEW_REQUIRED"),  # below the archived v2 threshold (75,000) but above v3
        ("USD", "50000.00", "COMPLETED"),  # USD is not converted for the threshold
        ("USD", "1000000.00", "COMPLETED"),
    ],
)
def test_decide(currency, amount, expected):
    decision = decide(currency, Decimal(amount))
    assert decision.status == expected
    assert decision.policy_ref == ACTIVE_POLICY_REF
    assert decision.reason
