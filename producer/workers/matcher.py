"""
Worker 5 — Transaction Matcher
Consumes invoices.validated → produces invoices.matched.
Reads the transaction ledger from Redis so it reflects live edits.
"""
import asyncio
import json
import os
from datetime import date, datetime, timedelta, timezone

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer
from redis.asyncio import Redis

from shared.models import InvoiceEnvelope, MatchResult, Stage

DATE_WINDOW  = 14    # days
AMOUNT_TOL   = 0.05  # 5 %
REDIS_URL    = os.getenv("REDIS_URL", "redis://redis:6379")


# ── Fuzzy helpers ──────────────────────────────────────────────────────────────

def _jaccard(a: str, b: str) -> float:
    wa, wb = set(a.lower().split()), set(b.lower().split())
    if not wa or not wb:
        return 0.0
    return len(wa & wb) / len(wa | wb)


def _amount_score(inv_amount: float, txn_amount: float) -> float:
    if txn_amount == 0:
        return 0.0
    diff = abs(inv_amount - txn_amount) / txn_amount
    if diff == 0:
        return 1.0
    if diff <= AMOUNT_TOL:
        return 0.2 + 0.8 * (1 - diff / AMOUNT_TOL)
    if diff <= 0.20:
        return 0.2 * (1 - (diff - AMOUNT_TOL) / 0.15)
    return 0.0


# ── Redis fetch ────────────────────────────────────────────────────────────────

async def _fetch_transactions(redis: Redis) -> list[dict]:
    ids = await redis.smembers("transactions:ids")
    if not ids:
        return []
    pipe = redis.pipeline()
    for tid in ids:
        pipe.get(f"transaction:{tid.decode() if isinstance(tid, bytes) else tid}")
    results = await pipe.execute()
    return [json.loads(r) for r in results if r]


# ── Matching logic ─────────────────────────────────────────────────────────────

def match(inv_amount: float, inv_currency: str,
          inv_date_str: str, supplier: str,
          transactions: list[dict]) -> MatchResult:
    try:
        inv_date = date.fromisoformat(inv_date_str)
    except (ValueError, TypeError):
        return MatchResult(matched=False)

    window_start = inv_date - timedelta(days=DATE_WINDOW)
    window_end   = inv_date + timedelta(days=DATE_WINDOW)

    candidates = [
        t for t in transactions
        if t.get("currency") == inv_currency
        and window_start <= date.fromisoformat(t["date"]) <= window_end
    ]
    if not candidates:
        return MatchResult(matched=False)

    scored = sorted(
        candidates,
        key=lambda t: 0.65 * _amount_score(inv_amount, t["amount"])
                    + 0.35 * _jaccard(supplier or "", t.get("supplier", "")),
        reverse=True,
    )
    best  = scored[0]
    score = (0.65 * _amount_score(inv_amount, best["amount"])
           + 0.35 * _jaccard(supplier or "", best.get("supplier", "")))

    if score < 0.50:
        return MatchResult(matched=False, confidence=score)

    return MatchResult(
        matched            = True,
        transaction_id     = best["id"],
        transaction_amount = best["amount"],
        discrepancy        = round(abs(best["amount"] - inv_amount), 2),
        confidence         = round(score, 3),
    )


# ── Worker entry point ─────────────────────────────────────────────────────────

async def run(bootstrap_servers: str) -> None:
    redis = Redis.from_url(REDIS_URL, decode_responses=False)

    consumer = AIOKafkaConsumer(
        "invoices.validated",
        bootstrap_servers  = bootstrap_servers,
        group_id           = "matcher-group",
        value_deserializer = lambda v: json.loads(v),
        auto_offset_reset  = "earliest",
    )
    producer = AIOKafkaProducer(
        bootstrap_servers = bootstrap_servers,
        value_serializer  = lambda v: json.dumps(v).encode(),
    )
    await consumer.start()
    await producer.start()
    print("[matcher] started — reading transactions from Redis")

    try:
        async for msg in consumer:
            env = InvoiceEnvelope(**msg.value)

            if env.validation and env.validation.is_valid and env.payload:
                p = env.payload
                transactions = await _fetch_transactions(redis)
                env.match = match(
                    inv_amount   = p.amount or 0,
                    inv_currency = p.currency or "",
                    inv_date_str = p.invoice_date or "",
                    supplier     = p.supplier_name or "",
                    transactions = transactions,
                )
            else:
                env.match = MatchResult(matched=False)

            env.stage        = Stage.MATCHED
            env.processed_at = datetime.now(timezone.utc).isoformat()

            await producer.send("invoices.matched", value=env.model_dump())
            m = env.match
            print(f"[matcher] {env.invoice_id}  matched={m.matched}  txn={m.transaction_id}  conf={m.confidence:.0%}")
    finally:
        await consumer.stop()
        await producer.stop()
        await redis.aclose()
