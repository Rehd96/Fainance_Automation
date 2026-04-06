"""
Worker 1 — Invoice Generator
Emits fake invoices to invoices.raw at a configurable rate.
"""
import asyncio
import json
import os
from datetime import datetime, timezone

from aiokafka import AIOKafkaProducer

from shared.mock_data import generate_fake_invoice
from shared.models import InvoiceEnvelope, Stage


RATE = float(os.getenv("INVOICE_RATE_SECONDS", "3"))


async def run(bootstrap_servers: str) -> None:
    producer = AIOKafkaProducer(
        bootstrap_servers=bootstrap_servers,
        value_serializer=lambda v: json.dumps(v).encode(),
    )
    await producer.start()
    print("[generator] started — emitting 1 invoice every", RATE, "seconds")
    count = 0
    try:
        while True:
            fake = generate_fake_invoice()
            envelope = InvoiceEnvelope(
                invoice_id  = fake["invoice_id"],
                stage       = Stage.RAW,
                created_at  = datetime.now(timezone.utc).isoformat(),
                actor_type  = fake["actor_type"],
                raw_text    = fake["raw_text"],
            )
            await producer.send("invoices.raw", value=envelope.model_dump())
            count += 1
            print(f"[generator] → invoices.raw  {envelope.invoice_id}  (#{count})")
            await asyncio.sleep(RATE)
    finally:
        await producer.stop()
