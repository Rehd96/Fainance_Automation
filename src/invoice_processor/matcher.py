"""
Transaction matching engine.

Attempts to find a recorded credit-card or bank-transfer transaction
that corresponds to a given invoice. Uses fuzzy name matching and
amount/date tolerance windows.
"""
from datetime import date, timedelta
from decimal import Decimal

from .models import InvoiceData, MatchResult, Transaction

# How many days before/after the invoice date to search for a transaction
DATE_WINDOW_DAYS = 14

# Maximum relative amount difference allowed for a confident match (5%)
AMOUNT_TOLERANCE_PERCENT = Decimal("0.05")

# Minimum character overlap ratio for a name match (simple Jaccard on words)
NAME_SIMILARITY_THRESHOLD = 0.4


def find_matching_transaction(
    invoice: InvoiceData,
    transactions: list[Transaction],
) -> MatchResult:
    """
    Search the transaction list for a match to this invoice.
    Returns the best match found, or a no-match result.
    """
    if invoice.amount is None or invoice.currency is None or not invoice.invoice_date:
        return MatchResult(matched=False, confidence=0.0)

    candidates = _filter_by_date_and_currency(invoice, transactions)
    if not candidates:
        return MatchResult(matched=False, confidence=0.0)

    scored = [
        (txn, _score_match(invoice, txn))
        for txn in candidates
    ]
    scored.sort(key=lambda x: x[1], reverse=True)
    best_txn, best_score = scored[0]

    if best_score < 0.5:
        return MatchResult(matched=False, confidence=best_score)

    discrepancy = abs(best_txn.amount - invoice.amount)
    return MatchResult(
        matched=True,
        transaction_id=best_txn.transaction_id,
        transaction_amount=best_txn.amount,
        discrepancy=discrepancy,
        confidence=best_score,
    )


def _filter_by_date_and_currency(
    invoice: InvoiceData,
    transactions: list[Transaction],
) -> list[Transaction]:
    window_start = invoice.invoice_date - timedelta(days=DATE_WINDOW_DAYS)
    window_end = invoice.invoice_date + timedelta(days=DATE_WINDOW_DAYS)
    return [
        t for t in transactions
        if t.currency == invoice.currency
        and window_start <= t.date <= window_end
    ]


def _score_match(invoice: InvoiceData, txn: Transaction) -> float:
    """
    Compute a composite match score (0–1) combining amount and name similarity.
    """
    amount_score = _amount_score(invoice.amount, txn.amount)
    name_score = _name_similarity(invoice.supplier_name or "", txn.supplier_name)
    # Weight: amount matters more than name (suppliers have varied trading names)
    return 0.65 * amount_score + 0.35 * name_score


def _amount_score(invoice_amount: Decimal, txn_amount: Decimal) -> float:
    if txn_amount == 0:
        return 0.0
    relative_diff = abs(invoice_amount - txn_amount) / txn_amount
    if relative_diff == 0:
        return 1.0
    if relative_diff <= AMOUNT_TOLERANCE_PERCENT:
        return float(1 - relative_diff / AMOUNT_TOLERANCE_PERCENT) * 0.8 + 0.2
    if relative_diff <= Decimal("0.20"):
        return 0.2 * float(1 - (relative_diff - AMOUNT_TOLERANCE_PERCENT) / Decimal("0.15"))
    return 0.0


def _name_similarity(name_a: str, name_b: str) -> float:
    """Simple word-set Jaccard similarity (case-insensitive)."""
    words_a = set(name_a.lower().split())
    words_b = set(name_b.lower().split())
    if not words_a or not words_b:
        return 0.0
    intersection = words_a & words_b
    union = words_a | words_b
    return len(intersection) / len(union)
