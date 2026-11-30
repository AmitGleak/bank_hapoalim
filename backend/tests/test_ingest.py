"""Unit tests for xlsx parsing and row validation (no DB, no Kafka)."""

from datetime import date, datetime
from decimal import Decimal
from io import BytesIO

import openpyxl
import pytest

from app.imports.parser import InvalidRow, ValidRow, WorkbookError, parse_workbook, validate_row
from tests.conftest import SAMPLE_XLSX

HEADER = ["deposit_id", "customer_id", "branch_id", "amount", "currency", "received_date"]
GOOD = {
    "deposit_id": "D1",
    "customer_id": "C1",
    "branch_id": "NORTH",
    "amount": 100,
    "currency": "ILS",
    "received_date": datetime(2026, 11, 23),
}


def make_xlsx(rows: list[list], header: list[str] = HEADER, sheet: str = "Deposits") -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = sheet
    ws.append(header)
    for row in rows:
        ws.append(row)
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_sample_file_rows():
    result = parse_workbook(SAMPLE_XLSX.read_bytes())
    assert result.total_rows == 13
    assert [r.row_number for r in result.valid] == [2, 3, 4, 5, 8, 9, 10, 11, 12]
    invalid = {r.row_number: r.reason for r in result.invalid}
    assert invalid == {
        6: "amount must be positive, got -10",
        7: "currency must be one of ['ILS', 'USD'], got 'EUR'",
        13: "deposit_id is required",
        14: "received_date is required",
    }


def test_float_amount_is_converted_exactly():
    row = validate_row(2, {**GOOD, "amount": 49999.99})
    assert isinstance(row, ValidRow)
    assert row.amount == Decimal("49999.99")


@pytest.mark.parametrize(
    ("field", "value", "reason"),
    [
        ("amount", 10.005, "at most 2 decimal places"),
        ("amount", 0, "must be positive"),
        ("amount", True, "must be a number"),
        ("amount", "abc", "must be a number"),
        ("amount", None, "amount is required"),
        ("branch_id", "EAST", "branch_id must be one of"),
        ("branch_id", "north", "branch_id must be one of"),
        ("currency", "EUR", "currency must be one of"),
        ("deposit_id", "   ", "deposit_id is required"),
        ("deposit_id", 1001, "deposit_id must be text"),
        ("customer_id", None, "customer_id is required"),
        ("received_date", "2026-11-23", "valid Excel date"),
        ("received_date", -5, "valid Excel date"),
    ],
)
def test_invalid_values(field, value, reason):
    row = validate_row(7, {**GOOD, field: value})
    assert isinstance(row, InvalidRow)
    assert row.row_number == 7
    assert reason in row.reason


def test_all_errors_reported_together():
    row = validate_row(3, {**GOOD, "amount": -1, "currency": "EUR"})
    assert isinstance(row, InvalidRow)
    assert "amount must be positive" in row.reason and "currency must be one of" in row.reason


def test_excel_serial_date_accepted():
    row = validate_row(2, {**GOOD, "received_date": 46349})  # Excel serial for 2026-11-23
    assert isinstance(row, ValidRow)
    assert row.received_date == date(2026, 11, 23)


def test_values_are_trimmed():
    row = validate_row(2, {**GOOD, "deposit_id": " D9 ", "branch_id": "SOUTH "})
    assert isinstance(row, ValidRow)
    assert (row.deposit_id, row.branch_id) == ("D9", "SOUTH")


def test_blank_rows_skipped_and_columns_by_name():
    reordered = ["currency", "deposit_id", "customer_id", "branch_id", "amount", "received_date", "extra"]
    content = make_xlsx(
        [["USD", "D1", "C1", "SOUTH", 5, datetime(2026, 1, 1), "x"], [None] * 7, ["ILS", "D2", "C2", "NORTH", 7, datetime(2026, 1, 2), None]],
        header=reordered,
    )
    result = parse_workbook(content)
    assert result.total_rows == 2
    assert [(r.row_number, r.deposit_id, r.currency) for r in result.valid] == [(2, "D1", "USD"), (4, "D2", "ILS")]


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (b"not an xlsx", "Not a readable .xlsx"),
        (make_xlsx([], sheet="Other"), "Sheet 'Deposits' not found"),
        (make_xlsx([], header=["deposit_id", "amount"]), "Missing columns"),
    ],
)
def test_unusable_workbooks(content, message):
    with pytest.raises(WorkbookError, match=message):
        parse_workbook(content)
