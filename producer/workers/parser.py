"""
Worker 2 — Invoice Parser
Consumes invoices.raw.
- Readable invoices  → invoices.parsed
- Unreadable ones   → invoices.ai_enriched  (flagged for AI)
"""
import asyncio
import json
import re
from datetime import datetime, timezone
from typing import Optional

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer

from shared.models import InvoiceEnvelope, InvoicePayload, LineItem, Stage


# ── Regex extractors ──────────────────────────────────────────────────────────

_FIELD = {
    "invoice_number": re.compile(r"(?:Invoice#|Invoice No\.?|N°|Fattura N\.?|Rechnung\s*#)\s*[:\-]?\s*([\w\-]+)", re.I),
    "supplier_name":  re.compile(r"(?:Supplier|Fornitore|Lieferant)\s*[:\-]?\s*(.+)", re.I),
    "supplier_vat":   re.compile(r"(?:VAT\s*(?:No\.?)?|P\.?\s*IVA|TVA|MwSt\.?)\s*[:\-]?\s*([A-Z]{2}[\w\s]+)", re.I),
    "invoice_date":   re.compile(r"(?:Date|Data|Datum)\s*[:\-]?\s*(\d{4}-\d{2}-\d{2})", re.I),
    "due_date":       re.compile(r"(?:Due|Scadenza|Fälligkeit)\s*[:\-]?\s*(\d{4}-\d{2}-\d{2})", re.I),
    "amount":         re.compile(r"(?:Total|Totale|Gesamtbetrag|Montant)\s*[:\-]?\s*(?:[A-Z]{3}\s*)?([\d,]+\.?\d{0,2})", re.I),
    "currency":       re.compile(r"\b(EUR|USD|GBP|CHF)\b"),
    "bank_account":   re.compile(r"(?:IBAN)\s*[:\-]?\s*([A-Z]{2}\d{2}[\w\s]+)", re.I),
    "payment_terms":  re.compile(r"(Net\s*\d+|30\s*days|Immediate)", re.I),
}

_LINE_ITEM = re.compile(
    r"[-•]\s*(.+?)\s*[:\-]\s*(?:[A-Z]{3}\s*)?([\d,]+\.?\d{0,2})\s*$",
    re.MULTILINE,
)


def _extract(text: str) -> tuple[InvoicePayload, float]:
    found: dict = {}
    for field, pattern in _FIELD.items():
        m = pattern.search(text)
        if m:
            found[field] = m.group(1).strip().replace(",", "")

    # Parse amount as float
    if "amount" in found:
        try:
            found["amount"] = float(found["amount"])
        except ValueError:
            del found["amount"]

    # Line items
    line_items = []
    for m in _LINE_ITEM.finditer(text):
        try:
            line_items.append(LineItem(
                description=m.group(1).strip(),
                quantity=1,
                unit_price=float(m.group(2).replace(",", "")),
                total=float(m.group(2).replace(",", "")),
            ))
        except ValueError:
            pass

    payload = InvoicePayload(**found, line_items=line_items)

    # Confidence: fraction of critical fields found
    critical = ["invoice_number", "supplier_name", "supplier_vat",
                "invoice_date", "amount", "currency"]
    confidence = sum(1 for f in critical if getattr(payload, f) is not None) / len(critical)
    return payload, confidence


async def run(bootstrap_servers: str) -> None:
    consumer = AIOKafkaConsumer(
        "invoices.raw",
        bootstrap_servers=bootstrap_servers,
        group_id="parser-group",
        value_deserializer=lambda v: json.loads(v),
        auto_offset_reset="earliest",
    )
    producer = AIOKafkaProducer(
        bootstrap_servers=bootstrap_servers,
        value_serializer=lambda v: json.dumps(v).encode(),
    )
    await consumer.start()
    await producer.start()
    print("[parser] started")

    try:
        async for msg in consumer:
            env = InvoiceEnvelope(**msg.value)
            payload, confidence = _extract(env.raw_text)
            is_readable = confidence >= 0.6

            env.stage            = Stage.PARSED if is_readable else Stage.AI_ENRICHED
            env.processed_at     = datetime.now(timezone.utc).isoformat()
            env.is_readable      = is_readable
            env.confidence_score = confidence
            env.payload          = payload if is_readable else None

            topic = "invoices.parsed" if is_readable else "invoices.ai_enriched"
            await producer.send(topic, value=env.model_dump())
            print(f"[parser] {env.invoice_id}  readable={is_readable}  conf={confidence:.0%} → {topic}")
    finally:
        await consumer.stop()
        await producer.stop()
