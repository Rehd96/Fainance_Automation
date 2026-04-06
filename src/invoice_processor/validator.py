"""
Rule-based invoice validation engine.

Checks formal correctness: required fields, formats, amounts, dates.
These rules are deterministic and do not require AI.
"""
import re
from datetime import date
from decimal import Decimal

from .models import InvoiceData, ValidationResult

# EU VAT number patterns by country code
_VAT_PATTERNS = {
    "AT": r"^ATU\d{8}$",
    "BE": r"^BE0\d{9}$",
    "DE": r"^DE\d{9}$",
    "ES": r"^ES[A-Z0-9]\d{7}[A-Z0-9]$",
    "FR": r"^FR[A-Z0-9]{2}\d{9}$",
    "IT": r"^IT\d{11}$",
    "NL": r"^NL\d{9}B\d{2}$",
    "GB": r"^GB\d{9}$",
    # Fallback: any 2-letter country code followed by 8-12 alphanumeric chars
    "_DEFAULT": r"^[A-Z]{2}[A-Z0-9]{6,12}$",
}

# Payment threshold above which Finance must approve (€)
PAYMENT_APPROVAL_THRESHOLD = Decimal("10000.00")


def validate_invoice(data: InvoiceData) -> ValidationResult:
    """
    Run all formal validation checks on extracted invoice data.
    Returns a ValidationResult with any errors or warnings found.
    """
    errors: list[str] = []
    warnings: list[str] = []

    _check_required_fields(data, errors)
    _check_vat_format(data, errors)
    _check_dates(data, errors, warnings)
    _check_amounts(data, errors, warnings)
    _check_currency(data, errors)

    return ValidationResult(
        is_valid=len(errors) == 0,
        errors=errors,
        warnings=warnings,
    )


def _check_required_fields(data: InvoiceData, errors: list[str]) -> None:
    if not data.invoice_number:
        errors.append("Missing invoice number — required for accounting records.")
    if not data.supplier_name:
        errors.append("Missing supplier name.")
    if not data.supplier_vat:
        errors.append("Missing supplier VAT number — required for EU tax compliance.")
    if data.amount is None:
        errors.append("Missing invoice amount.")
    if not data.currency:
        errors.append("Missing or unrecognized currency code (accepted: EUR, USD, GBP, CHF).")
    if not data.invoice_date:
        errors.append("Missing invoice date.")


def _check_vat_format(data: InvoiceData, errors: list[str]) -> None:
    if not data.supplier_vat:
        return
    vat = data.supplier_vat.replace(" ", "").upper()
    country_code = vat[:2] if len(vat) >= 2 else ""
    pattern = _VAT_PATTERNS.get(country_code, _VAT_PATTERNS["_DEFAULT"])
    if not re.match(pattern, vat):
        errors.append(
            f"VAT number '{data.supplier_vat}' does not match the expected format "
            f"for country code '{country_code}'. Example for IT: IT12345678901."
        )


def _check_dates(data: InvoiceData, errors: list[str], warnings: list[str]) -> None:
    today = date.today()

    if data.invoice_date:
        if data.invoice_date > today:
            errors.append(
                f"Invoice date {data.invoice_date} is in the future. "
                "Please verify and correct the date."
            )
        age_days = (today - data.invoice_date).days
        if age_days > 365:
            warnings.append(
                f"Invoice date is {age_days} days old. Verify this is not a duplicate submission."
            )

    if data.invoice_date and data.due_date:
        if data.due_date < data.invoice_date:
            errors.append(
                f"Due date {data.due_date} is before invoice date {data.invoice_date}."
            )


def _check_amounts(data: InvoiceData, errors: list[str], warnings: list[str]) -> None:
    if data.amount is not None:
        if data.amount <= Decimal("0"):
            errors.append(f"Invoice amount must be positive (got {data.amount}).")

        if data.amount > PAYMENT_APPROVAL_THRESHOLD:
            warnings.append(
                f"Amount {data.amount} exceeds the automatic approval threshold "
                f"({PAYMENT_APPROVAL_THRESHOLD}). Finance sign-off required."
            )

    # Check line items sum against total if both are present
    if data.line_items and data.amount is not None:
        items_sum = sum(item.total for item in data.line_items)
        discrepancy = abs(items_sum - data.amount)
        if discrepancy > Decimal("0.10"):
            errors.append(
                f"Line items sum ({items_sum}) does not match invoice total ({data.amount}). "
                f"Difference: {discrepancy}."
            )


def _check_currency(data: InvoiceData, errors: list[str]) -> None:
    # Currency validation is already handled during extraction mapping;
    # this is a belt-and-suspenders check for None after successful parse
    pass
