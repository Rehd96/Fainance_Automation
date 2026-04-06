"""
Worker 4 — Validator
Consumes invoices.parsed → produces invoices.validated.
(AI-enriched invoices are validated inline by the enricher worker.)
"""
import asyncio
import json
import re
from datetime import date, datetime, timezone
from typing import Optional

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer

from shared.models import (
    InvoiceEnvelope, InvoicePayload, Stage, ValidationResult,
)

_PAYMENT_THRESHOLD = 10_000.0

_VAT_PATTERNS = {
    "AT": r"^ATU\d{8}$",
    "BE": r"^BE0\d{9}$",
    "DE": r"^DE\d{9}$",
    "ES": r"^ES[A-Z0-9]\d{7}[A-Z0-9]$",
    "FR": r"^FR[A-Z0-9]{2}\d{9}$",
    "IT": r"^IT\d{11}$",
    "NL": r"^NL\d{9}B\d{2}$",
    "HR": r"^HR\d{11}$",
    "CH": r"^CHE[\d\.]{9,12}$",
    "PT": r"^PT\d{9}$",
    "_":  r"^[A-Z]{2}[A-Z0-9]{6,14}$",
}


def validate_payload(payload: Optional[InvoicePayload]) -> ValidationResult:
    errors:   list[str] = []
    warnings: list[str] = []

    if payload is None:
        return ValidationResult(is_valid=False, errors=["Invoice data could not be extracted."])

    if not payload.invoice_number:
        errors.append("Missing invoice number.")
    if not payload.supplier_name:
        errors.append("Missing supplier name.")
    if not payload.supplier_vat:
        errors.append("Missing VAT number — required for EU tax compliance.")
    else:
        vat     = payload.supplier_vat.replace(" ", "").upper()
        cc      = vat[:2]
        pattern = _VAT_PATTERNS.get(cc, _VAT_PATTERNS["_"])
        if not re.match(pattern, vat):
            errors.append(f"VAT '{payload.supplier_vat}' does not match the expected format for {cc}.")

    if payload.amount is None:
        errors.append("Missing invoice amount.")
    elif payload.amount <= 0:
        errors.append(f"Invoice amount must be positive (got {payload.amount}).")
    elif payload.amount > _PAYMENT_THRESHOLD:
        warnings.append(f"Amount {payload.amount} exceeds auto-approval threshold ({_PAYMENT_THRESHOLD}).")

    if not payload.currency:
        errors.append("Missing or unrecognised currency (accepted: EUR, USD, GBP, CHF).")

    if not payload.invoice_date:
        errors.append("Missing invoice date.")
    else:
        try:
            inv_dt = date.fromisoformat(payload.invoice_date)
            if inv_dt > date.today():
                errors.append(f"Invoice date {payload.invoice_date} is in the future.")
            if payload.due_date:
                due_dt = date.fromisoformat(payload.due_date)
                if due_dt < inv_dt:
                    errors.append(f"Due date {payload.due_date} is before invoice date.")
        except ValueError:
            errors.append(f"Invoice date '{payload.invoice_date}' is not a valid date.")

    if payload.line_items and payload.amount is not None:
        items_sum   = sum(li.total for li in payload.line_items)
        discrepancy = abs(items_sum - payload.amount)
        if discrepancy > 0.10:
            errors.append(
                f"Line items sum ({items_sum:.2f}) ≠ invoice total ({payload.amount:.2f}). "
                f"Difference: {discrepancy:.2f}."
            )

    return ValidationResult(is_valid=len(errors) == 0, errors=errors, warnings=warnings)


async def run(bootstrap_servers: str) -> None:
    consumer = AIOKafkaConsumer(
        "invoices.parsed",
        bootstrap_servers  = bootstrap_servers,
        group_id           = "validator-group",
        value_deserializer = lambda v: json.loads(v),
        auto_offset_reset  = "earliest",
    )
    producer = AIOKafkaProducer(
        bootstrap_servers = bootstrap_servers,
        value_serializer  = lambda v: json.dumps(v).encode(),
    )
    await consumer.start()
    await producer.start()
    print("[validator] started")

    try:
        async for msg in consumer:
            env            = InvoiceEnvelope(**msg.value)
            env.validation = validate_payload(env.payload)
            env.stage      = Stage.VALIDATED
            env.processed_at = datetime.now(timezone.utc).isoformat()

            await producer.send("invoices.validated", value=env.model_dump())
            valid_str = "✓" if env.validation.is_valid else "✗"
            print(f"[validator] {env.invoice_id}  {valid_str}  errors={env.validation.errors[:1]}")
    finally:
        await consumer.stop()
        await producer.stop()
