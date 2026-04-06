"""
Worker 6 — Router / Decision Engine
Consumes invoices.matched → produces invoices.decisions.
"""
import asyncio
import json
from datetime import datetime, timezone

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer

from shared.models import Decision, DecisionStatus, InvoiceEnvelope, Stage

PAYMENT_THRESHOLD       = 10_000.0
DISCREPANCY_THRESHOLD   = 50.0
LOW_CONFIDENCE          = 0.75


def _decide(env: InvoiceEnvelope) -> Decision:
    v = env.validation
    m = env.match
    p = env.payload

    # 1. Formal errors → REJECTED
    if not v or not v.is_valid:
        errors = v.errors if v else ["Validation data missing."]
        feedback = (
            "Invoice returned for correction. Please fix the following issues:\n"
            + "\n".join(f"  • {e}" for e in errors)
            + "\n\nRe-upload via the supplier portal once corrected."
        )
        return Decision(status=DecisionStatus.REJECTED, feedback=feedback)

    amount = p.amount if p else 0

    # 2. Above payment threshold → ESCALATED
    if amount and amount > PAYMENT_THRESHOLD:
        return Decision(
            status            = DecisionStatus.ESCALATED,
            escalation_reason = "above_payment_threshold",
            feedback          = f"Amount {amount} exceeds auto-approval threshold ({PAYMENT_THRESHOLD}). Finance sign-off required.",
        )

    # 3. No matching transaction → ESCALATED
    if not m or not m.matched:
        return Decision(
            status            = DecisionStatus.ESCALATED,
            escalation_reason = "no_matching_transaction",
            feedback          = "No payment transaction found for this invoice. Finance to verify or authorise.",
        )

    # 4. Large discrepancy → ESCALATED
    if m.discrepancy and m.discrepancy > DISCREPANCY_THRESHOLD:
        return Decision(
            status            = DecisionStatus.ESCALATED,
            escalation_reason = "amount_discrepancy",
            feedback          = f"Invoice amount differs from transaction by {m.discrepancy:.2f}. Finance to investigate.",
        )

    # 5. Low match confidence → ESCALATED
    if m.confidence < LOW_CONFIDENCE:
        return Decision(
            status            = DecisionStatus.ESCALATED,
            escalation_reason = "low_match_confidence",
            feedback          = f"Transaction match confidence is low ({m.confidence:.0%}). Finance to confirm.",
        )

    # 6. All clear → APPROVED
    return Decision(status=DecisionStatus.APPROVED)


async def run(bootstrap_servers: str) -> None:
    consumer = AIOKafkaConsumer(
        "invoices.matched",
        bootstrap_servers  = bootstrap_servers,
        group_id           = "router-group",
        value_deserializer = lambda v: json.loads(v),
        auto_offset_reset  = "earliest",
    )
    producer = AIOKafkaProducer(
        bootstrap_servers = bootstrap_servers,
        value_serializer  = lambda v: json.dumps(v).encode(),
    )
    await consumer.start()
    await producer.start()
    print("[router] started")

    try:
        async for msg in consumer:
            env              = InvoiceEnvelope(**msg.value)
            created          = datetime.fromisoformat(env.created_at)
            now              = datetime.now(timezone.utc)
            env.decision     = _decide(env)
            env.stage        = Stage.DECIDED
            env.processed_at = now.isoformat()
            env.processing_time_ms = (now - created).total_seconds() * 1000

            await producer.send("invoices.decisions", value=env.model_dump())
            d = env.decision
            print(f"[router]  {env.invoice_id}  → {d.status.value.upper()}  {d.escalation_reason or ''}")
    finally:
        await consumer.stop()
        await producer.stop()
