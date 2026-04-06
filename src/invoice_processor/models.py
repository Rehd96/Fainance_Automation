"""
Data models for the invoice processing pipeline.
"""
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Optional


class Currency(str, Enum):
    EUR = "EUR"
    USD = "USD"
    GBP = "GBP"
    CHF = "CHF"


class InvoiceStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    ESCALATED = "escalated"


class ActorType(str, Enum):
    TO_TEAM = "TO_TEAM"
    PARTNER = "PARTNER"
    COORDINATOR = "COORDINATOR"
    FINANCE = "FINANCE"


class EscalationReason(str, Enum):
    NO_MATCHING_TRANSACTION = "no_matching_transaction"
    AMOUNT_DISCREPANCY = "amount_discrepancy"
    ABOVE_PAYMENT_THRESHOLD = "above_payment_threshold"
    DUPLICATE_SUSPECTED = "duplicate_suspected"
    CONTRACT_AMBIGUITY = "contract_ambiguity"


@dataclass
class LineItem:
    description: str
    quantity: float
    unit_price: Decimal
    total: Decimal


@dataclass
class InvoiceData:
    """Structured invoice data extracted from a raw document."""
    invoice_number: Optional[str] = None
    supplier_name: Optional[str] = None
    supplier_vat: Optional[str] = None
    invoice_date: Optional[date] = None
    due_date: Optional[date] = None
    amount: Optional[Decimal] = None
    currency: Optional[Currency] = None
    line_items: list[LineItem] = field(default_factory=list)
    bank_account: Optional[str] = None
    payment_terms: Optional[str] = None


@dataclass
class Transaction:
    """A recorded payment — credit card or bank transfer."""
    transaction_id: str
    amount: Decimal
    currency: Currency
    date: date
    supplier_name: str
    reference: Optional[str] = None
    payment_method: str = "card"  # "card" | "bank_transfer"


@dataclass
class ValidationResult:
    is_valid: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


@dataclass
class MatchResult:
    matched: bool
    transaction_id: Optional[str] = None
    transaction_amount: Optional[Decimal] = None
    discrepancy: Optional[Decimal] = None
    confidence: float = 0.0


@dataclass
class ProcessingResult:
    invoice_id: str
    actor_type: ActorType
    raw_text: str
    status: InvoiceStatus
    invoice_data: Optional[InvoiceData]
    validation: Optional[ValidationResult]
    match: Optional[MatchResult]
    feedback: Optional[str]
    processing_time_ms: float
    escalation_reason: Optional[EscalationReason] = None
