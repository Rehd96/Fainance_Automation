"""
Worker 3 — AI Enricher
Consumes unreadable invoices from invoices.ai_enriched,
calls Claude to extract structured data, re-produces enriched envelope.
"""
import asyncio
import json
import os
from datetime import datetime, timezone

import anthropic
from aiokafka import AIOKafkaConsumer, AIOKafkaProducer
from pydantic import BaseModel, ConfigDict, Field
from typing import Optional

from shared.models import InvoiceEnvelope, InvoicePayload, LineItem, Stage


# ── Claude structured output schema ──────────────────────────────────────────

class _LineItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    description: str
    quantity:    float
    unit_price:  float
    total:       float

class _Schema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    invoice_number: Optional[str]  = Field(None)
    supplier_name:  Optional[str]  = Field(None)
    supplier_vat:   Optional[str]  = Field(None)
    invoice_date:   Optional[str]  = Field(None, description="YYYY-MM-DD")
    due_date:       Optional[str]  = Field(None, description="YYYY-MM-DD")
    amount:         Optional[float]= Field(None)
    currency:       Optional[str]  = Field(None, description="EUR|USD|GBP|CHF")
    line_items:     list[_LineItem]= Field(default_factory=list)
    bank_account:   Optional[str]  = Field(None)
    payment_terms:  Optional[str]  = Field(None)


_SYSTEM = (
    "You are a precise invoice data extractor. "
    "Extract every field you can find from the text. "
    "Return null for any field not present. "
    "Do not invent or guess values."
)


async def _call_claude(raw_text: str, client: anthropic.AsyncAnthropic) -> tuple[InvoicePayload, float]:
    response = await client.messages.create(
        model       = "claude-opus-4-6",
        max_tokens  = 1024,
        thinking    = {"type": "adaptive"},
        system      = _SYSTEM,
        messages    = [{"role": "user", "content": f"Extract invoice fields:\n\n{raw_text}"}],
        output_config = {
            "format": {
                "type":   "json_schema",
                "schema": _Schema.model_json_schema(),
            }
        },
    )
    text_block = next((b for b in response.content if b.type == "text"), None)
    if not text_block:
        return InvoicePayload(), 0.0

    data = json.loads(text_block.text)

    line_items = [
        LineItem(**item) for item in (data.get("line_items") or [])
        if isinstance(item, dict)
    ]
    payload = InvoicePayload(
        invoice_number = data.get("invoice_number"),
        supplier_name  = data.get("supplier_name"),
        supplier_vat   = data.get("supplier_vat"),
        invoice_date   = data.get("invoice_date"),
        due_date       = data.get("due_date"),
        amount         = data.get("amount"),
        currency       = data.get("currency"),
        line_items     = line_items,
        bank_account   = data.get("bank_account"),
        payment_terms  = data.get("payment_terms"),
    )
    critical   = ["supplier_name", "supplier_vat", "invoice_date", "amount", "currency"]
    confidence = sum(1 for f in critical if getattr(payload, f) is not None) / len(critical)
    return payload, confidence


async def run(bootstrap_servers: str) -> None:
    api_key = os.getenv("ANTHROPIC_API_KEY")
    client  = anthropic.AsyncAnthropic(api_key=api_key)

    consumer = AIOKafkaConsumer(
        "invoices.ai_enriched",
        bootstrap_servers   = bootstrap_servers,
        group_id            = "enricher-group",
        value_deserializer  = lambda v: json.loads(v),
        auto_offset_reset   = "earliest",
    )
    producer = AIOKafkaProducer(
        bootstrap_servers  = bootstrap_servers,
        value_serializer   = lambda v: json.dumps(v).encode(),
    )
    await consumer.start()
    await producer.start()
    print("[enricher] started — waiting for unreadable invoices")

    try:
        async for msg in consumer:
            env = InvoiceEnvelope(**msg.value)
            print(f"[enricher] processing {env.invoice_id} via Claude API...")
            try:
                payload, confidence = await _call_claude(env.raw_text, client)
                env.payload          = payload
                env.confidence_score = confidence
                env.ai_processed     = True
            except Exception as e:
                print(f"[enricher] Claude error for {env.invoice_id}: {e}")
                env.payload          = InvoicePayload()
                env.confidence_score = 0.0
                env.ai_processed     = True

            env.stage        = Stage.AI_ENRICHED
            env.processed_at = datetime.now(timezone.utc).isoformat()

            # Forward to validator (same topic consumed by validator)
            await producer.send("invoices.validated", value=_apply_validation(env).model_dump())
            print(f"[enricher] {env.invoice_id}  conf={env.confidence_score:.0%} → invoices.validated")
    finally:
        await consumer.stop()
        await producer.stop()


def _apply_validation(env: InvoiceEnvelope) -> InvoiceEnvelope:
    """Inline mini-validator for AI-enriched invoices (avoids double-consume complexity)."""
    from workers.validator import validate_payload
    result    = validate_payload(env.payload)
    env.stage = Stage.VALIDATED
    env.validation = result
    return env
