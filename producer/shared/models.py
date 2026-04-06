"""
Pydantic models for the Kafka message envelope.
Each stage adds its own fields — earlier fields are always preserved.
"""
from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


class ActorType(str, Enum):
    TO_TEAM     = "TO_TEAM"
    PARTNER     = "PARTNER"
    COORDINATOR = "COORDINATOR"
    FINANCE     = "FINANCE"


class Stage(str, Enum):
    RAW         = "raw"
    PARSED      = "parsed"
    AI_ENRICHED = "ai_enriched"
    VALIDATED   = "validated"
    MATCHED     = "matched"
    DECIDED     = "decided"


class DecisionStatus(str, Enum):
    APPROVED  = "approved"
    REJECTED  = "rejected"
    ESCALATED = "escalated"


class LineItem(BaseModel):
    description: str
    quantity:    float
    unit_price:  float
    total:       float


class InvoicePayload(BaseModel):
    invoice_number: Optional[str]  = None
    supplier_name:  Optional[str]  = None
    supplier_vat:   Optional[str]  = None
    invoice_date:   Optional[str]  = None   # ISO date string
    due_date:       Optional[str]  = None
    amount:         Optional[float]= None
    currency:       Optional[str]  = None
    line_items:     list[LineItem] = Field(default_factory=list)
    bank_account:   Optional[str]  = None
    payment_terms:  Optional[str]  = None


class ValidationResult(BaseModel):
    is_valid:  bool
    errors:    list[str] = Field(default_factory=list)
    warnings:  list[str] = Field(default_factory=list)


class MatchResult(BaseModel):
    matched:            bool
    transaction_id:     Optional[str]   = None
    transaction_amount: Optional[float] = None
    discrepancy:        Optional[float] = None
    confidence:         float           = 0.0


class Decision(BaseModel):
    status:            DecisionStatus
    escalation_reason: Optional[str] = None
    feedback:          Optional[str] = None


class InvoiceEnvelope(BaseModel):
    """Single message schema used across all Kafka topics."""
    invoice_id:       str
    schema_version:   str            = "1.0"
    stage:            Stage
    created_at:       str            # ISO datetime
    processed_at:     Optional[str]  = None
    actor_type:       ActorType
    raw_text:         str

    # Set after parsing
    is_readable:      Optional[bool]  = None
    ai_processed:     bool            = False
    confidence_score: float           = 0.0
    payload:          Optional[InvoicePayload] = None

    # Set after validation
    validation:       Optional[ValidationResult] = None

    # Set after matching
    match:            Optional[MatchResult] = None

    # Set after routing
    decision:         Optional[Decision] = None
    processing_time_ms: Optional[float]  = None
