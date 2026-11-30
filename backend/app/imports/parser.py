"""Parse the `Deposits` sheet and validate each row.

Pure functions (no DB, no Kafka) so they are easy to unit-test. Row numbers are the
1-based Excel row numbers the user sees, header = row 1.
"""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from io import BytesIO

import openpyxl
from openpyxl.utils.datetime import from_excel

SHEET_NAME = "Deposits"
REQUIRED_COLUMNS = ("deposit_id", "customer_id", "branch_id", "amount", "currency", "received_date")
BRANCHES = {"NORTH", "SOUTH"}
CURRENCIES = {"ILS", "USD"}
CENT = Decimal("0.01")


class WorkbookError(ValueError):
    """The file as a whole is unusable (not xlsx, missing sheet or columns)."""


@dataclass(frozen=True)
class ValidRow:
    row_number: int
    deposit_id: str
    customer_id: str
    branch_id: str
    currency: str
    amount: Decimal
    received_date: date


@dataclass(frozen=True)
class InvalidRow:
    row_number: int
    deposit_id: str | None
    reason: str


@dataclass(frozen=True)
class ParseResult:
    total_rows: int
    valid: list[ValidRow]
    invalid: list[InvalidRow]


def _text(value: object, field: str, errors: list[str]) -> str | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        errors.append(f"השדה {field} חסר")
        return None
    if not isinstance(value, str):
        errors.append(f"השדה {field} חייב להכיל טקסט")
        return None
    return value.strip()


def _enum(value: object, field: str, allowed: set[str], errors: list[str]) -> str | None:
    text = _text(value, field, errors)
    if text is not None and text not in allowed:
        errors.append(f"ערך לא חוקי בשדה {field}: {text} (מותר: {', '.join(sorted(allowed))})")
        return None
    return text


def _amount(value: object, errors: list[str]) -> Decimal | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        errors.append("השדה amount חסר")
        return None
    if isinstance(value, bool):
        errors.append("הסכום חייב להיות מספר")
        return None
    try:
        # str() first: Excel stores 49999.99 as a binary float; repr gives the intended digits
        amount = Decimal(str(value).strip())
    except InvalidOperation:
        errors.append(f"הסכום חייב להיות מספר (התקבל: {value})")
        return None
    if not amount.is_finite():
        errors.append("הסכום חייב להיות מספר סופי")
        return None
    if amount <= 0:
        errors.append(f"הסכום חייב להיות חיובי (התקבל {amount})")
        return None
    if amount != amount.quantize(CENT):
        errors.append(f"לסכום יכולות להיות לכל היותר 2 ספרות אחרי הנקודה (התקבל {amount})")
        return None
    return amount.quantize(CENT)


def _received_date(value: object, errors: list[str]) -> date | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        errors.append("השדה received_date חסר")
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0:
        try:
            converted = from_excel(value)
        except (ValueError, OverflowError):
            converted = None
        if isinstance(converted, datetime):
            return converted.date()
    errors.append(f"תאריך הקבלה אינו תאריך Excel תקין (התקבל: {value})")
    return None


def validate_row(row_number: int, values: dict[str, object]) -> ValidRow | InvalidRow:
    errors: list[str] = []
    deposit_id = _text(values.get("deposit_id"), "deposit_id", errors)
    customer_id = _text(values.get("customer_id"), "customer_id", errors)
    branch_id = _enum(values.get("branch_id"), "branch_id", BRANCHES, errors)
    currency = _enum(values.get("currency"), "currency", CURRENCIES, errors)
    amount = _amount(values.get("amount"), errors)
    received = _received_date(values.get("received_date"), errors)
    if errors:
        return InvalidRow(row_number, deposit_id, "; ".join(errors))
    return ValidRow(row_number, deposit_id, customer_id, branch_id, currency, amount, received)  # type: ignore[arg-type]


def parse_workbook(content: bytes) -> ParseResult:
    try:
        wb = openpyxl.load_workbook(BytesIO(content), read_only=True, data_only=True)
    except Exception as exc:  # openpyxl raises several unrelated types for bad files
        raise WorkbookError(f"הקובץ אינו קובץ Excel תקין (.xlsx): {exc}") from exc
    try:
        if SHEET_NAME not in wb.sheetnames:
            raise WorkbookError(f"הגיליון '{SHEET_NAME}' לא נמצא בקובץ (נמצאו: {', '.join(wb.sheetnames)})")
        rows = wb[SHEET_NAME].iter_rows(values_only=True)
        header = next(rows, None)
        if header is None:
            raise WorkbookError("הגיליון ריק")
        columns = [str(h).strip() if h is not None else "" for h in header]
        missing = [c for c in REQUIRED_COLUMNS if c not in columns]
        if missing:
            raise WorkbookError(f"עמודות חסרות: {', '.join(missing)}")
        index = {name: columns.index(name) for name in REQUIRED_COLUMNS}

        valid: list[ValidRow] = []
        invalid: list[InvalidRow] = []
        total = 0
        for row_number, raw in enumerate(rows, start=2):
            if raw is None or all(v is None or (isinstance(v, str) and not v.strip()) for v in raw):
                continue  # skip fully blank rows
            total += 1
            values = {name: (raw[i] if i < len(raw) else None) for name, i in index.items()}
            result = validate_row(row_number, values)
            (valid if isinstance(result, ValidRow) else invalid).append(result)
        return ParseResult(total, valid, invalid)
    finally:
        wb.close()
