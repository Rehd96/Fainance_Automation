"""
Decision router.

Takes a validated invoice + match result and produces a final routing
decision: APPROVED, REJECTED (with structured feedback), or ESCALATED.
"""
from decimal import Decimal

from .models import (
    EscalationReason,
    InvoiceData,
    InvoiceStatus,
    MatchResult,
    ValidationResult,
)
from .validator import PAYMENT_APPROVAL_THRESHOLD

# Discrepancy above this amount triggers escalation instead of auto-approval
DISCREPANCY_ESCALATION_THRESHOLD = Decimal("50.00")

# If matched but confidence is below this, escalate for human review
LOW_CONFIDENCE_THRESHOLD = 0.75


def route(
    validation: ValidationResult,
    match: MatchResult,
    invoice: InvoiceData,
) -> tuple[InvoiceStatus, str | None, EscalationReason | None]:
    """
    Returns (status, feedback_message, escalation_reason).
    feedback_message is None for APPROVED.
    escalation_reason is None for non-escalated outcomes.
    """
    # --- Rejection path (formal errors take priority) ---
    if not validation.is_valid:
        feedback = _build_rejection_feedback(validation)
        return InvoiceStatus.REJECTED, feedback, None

    # --- Above-threshold escalation ---
    if invoice.amount and invoice.amount > PAYMENT_APPROVAL_THRESHOLD:
        msg = (
            f"Invoice amount ({invoice.amount} {invoice.currency}) exceeds the "
            f"automatic approval threshold ({PAYMENT_APPROVAL_THRESHOLD}). "
            "Forwarded to Finance for authorisation."
        )
        return InvoiceStatus.ESCALATED, msg, EscalationReason.ABOVE_PAYMENT_THRESHOLD

    # --- No transaction found ---
    if not match.matched:
        msg = (
            "No matching payment transaction was found for this invoice "
            f"(amount: {invoice.amount} {invoice.currency}, "
            f"date: {invoice.invoice_date}). "
            "Forwarded to Finance to verify payment method or authorise."
        )
        return InvoiceStatus.ESCALATED, msg, EscalationReason.NO_MATCHING_TRANSACTION

    # --- Transaction found but large discrepancy ---
    if match.discrepancy and match.discrepancy > DISCREPANCY_ESCALATION_THRESHOLD:
        msg = (
            f"Invoice amount ({invoice.amount}) differs from recorded transaction "
            f"({match.transaction_amount}) by {match.discrepancy}. "
            "Forwarded to Finance to investigate the discrepancy."
        )
        return InvoiceStatus.ESCALATED, msg, EscalationReason.AMOUNT_DISCREPANCY

    # --- Low-confidence match ---
    if match.confidence < LOW_CONFIDENCE_THRESHOLD:
        msg = (
            f"A potential matching transaction was found (ID: {match.transaction_id}) "
            f"but the match confidence is low ({match.confidence:.0%}). "
            "Forwarded to Finance to confirm."
        )
        return InvoiceStatus.ESCALATED, msg, EscalationReason.NO_MATCHING_TRANSACTION

    # --- Happy path: all checks pass ---
    return InvoiceStatus.APPROVED, None, None


def _build_rejection_feedback(validation: ValidationResult) -> str:
    lines = [
        "This invoice has been returned for correction. "
        "Please fix the following issues and re-upload:\n"
    ]
    for i, error in enumerate(validation.errors, 1):
        lines.append(f"  {i}. {error}")
    if validation.warnings:
        lines.append("\nAdditional notes:")
        for warning in validation.warnings:
            lines.append(f"  • {warning}")
    lines.append(
        "\nOnce corrected, re-upload via the supplier portal. "
        "Contact ssc@companyabc.com if you need assistance."
    )
    return "\n".join(lines)
