"""
Claude-powered invoice data extractor.

Converts unstructured invoice text (or OCR output) into a validated
InvoiceData struct using structured outputs.
"""
import json
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Optional

import anthropic
from pydantic import BaseModel, ConfigDict, Field

from .models import Currency, InvoiceData, LineItem


class LineItemSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    description: str
    quantity: float
    unit_price: float
    total: float


class InvoiceSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    invoice_number: Optional[str] = Field(None, description="Unique invoice identifier")
    supplier_name: Optional[str] = Field(None, description="Name of the supplier/vendor")
    supplier_vat: Optional[str] = Field(None, description="Supplier VAT number (e.g. IT12345678901)")
    invoice_date: Optional[str] = Field(None, description="Invoice date in YYYY-MM-DD format")
    due_date: Optional[str] = Field(None, description="Payment due date in YYYY-MM-DD format")
    amount: Optional[float] = Field(None, description="Total invoice amount (numeric only)")
    currency: Optional[str] = Field(None, description="Currency code: EUR, USD, GBP, CHF")
    line_items: list[LineItemSchema] = Field(default_factory=list)
    bank_account: Optional[str] = Field(None, description="IBAN or bank account number")
    payment_terms: Optional[str] = Field(None, description="Payment terms, e.g. 'Net 30'")


EXTRACTION_SYSTEM_PROMPT = """You are a precise invoice data extraction assistant.
Extract structured data from invoice text. Be exact — do not infer or hallucinate values
that are not present in the document. If a field is missing, return null for that field.
Return only the JSON object matching the requested schema."""


def extract_invoice_data(raw_text: str, client: anthropic.Anthropic) -> InvoiceData:
    """
    Extract structured invoice data from raw text using Claude.
    Returns an InvoiceData dataclass populated with whatever was found.
    """
    response = client.messages.create(
        model="claude-opus-4-6",
        max_tokens=1024,
        thinking={"type": "adaptive"},
        system=EXTRACTION_SYSTEM_PROMPT,
        messages=[
            {
                "role": "user",
                "content": f"""Extract all invoice fields from this document text.
Return a JSON object with exactly these fields:
invoice_number, supplier_name, supplier_vat, invoice_date (YYYY-MM-DD),
due_date (YYYY-MM-DD), amount (number), currency (EUR/USD/GBP/CHF),
line_items (array of {{description, quantity, unit_price, total}}),
bank_account, payment_terms.

Document:
{raw_text}""",
            }
        ],
        output_config={
            "format": {
                "type": "json_schema",
                "schema": InvoiceSchema.model_json_schema(),
            }
        },
    )

    text_block = next((b for b in response.content if b.type == "text"), None)
    if not text_block:
        return InvoiceData()

    try:
        data = json.loads(text_block.text)
    except json.JSONDecodeError:
        return InvoiceData()

    return _map_to_invoice_data(data)


def _parse_date(value: Optional[str]) -> Optional[date]:
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except (ValueError, TypeError):
        return None


def _parse_decimal(value) -> Optional[Decimal]:
    if value is None:
        return None
    try:
        return Decimal(str(value)).quantize(Decimal("0.01"))
    except InvalidOperation:
        return None


def _map_to_invoice_data(data: dict) -> InvoiceData:
    currency_raw = (data.get("currency") or "").upper().strip()
    try:
        currency = Currency(currency_raw) if currency_raw else None
    except ValueError:
        currency = None

    line_items = []
    for item in data.get("line_items") or []:
        if isinstance(item, dict):
            line_items.append(
                LineItem(
                    description=item.get("description", ""),
                    quantity=float(item.get("quantity", 1)),
                    unit_price=_parse_decimal(item.get("unit_price")) or Decimal("0"),
                    total=_parse_decimal(item.get("total")) or Decimal("0"),
                )
            )

    return InvoiceData(
        invoice_number=data.get("invoice_number"),
        supplier_name=data.get("supplier_name"),
        supplier_vat=data.get("supplier_vat"),
        invoice_date=_parse_date(data.get("invoice_date")),
        due_date=_parse_date(data.get("due_date")),
        amount=_parse_decimal(data.get("amount")),
        currency=currency,
        line_items=line_items,
        bank_account=data.get("bank_account"),
        payment_terms=data.get("payment_terms"),
    )
