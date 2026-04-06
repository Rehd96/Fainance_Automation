"""
Main invoice processing pipeline.

Orchestrates: extract → validate → match → route → feedback.
"""
import time
import uuid

import anthropic

from .extractor import extract_invoice_data
from .kpi import KPIReport, build_kpi_report
from .matcher import find_matching_transaction
from .models import ActorType, InvoiceStatus, ProcessingResult, Transaction
from .router import route
from .validator import validate_invoice


class InvoiceProcessor:
    """
    End-to-end invoice processor.

    Usage:
        processor = InvoiceProcessor(transactions=my_transaction_list)
        result = processor.process(raw_text, actor_type=ActorType.PARTNER)
    """

    def __init__(self, transactions: list[Transaction], api_key: str | None = None):
        self.transactions = transactions
        self.client = anthropic.Anthropic(api_key=api_key)
        self._results: list[ProcessingResult] = []

    def process(
        self,
        raw_text: str,
        actor_type: ActorType = ActorType.PARTNER,
        invoice_id: str | None = None,
    ) -> ProcessingResult:
        """
        Process a single invoice from raw text to a routing decision.
        """
        invoice_id = invoice_id or f"INV-{uuid.uuid4().hex[:8].upper()}"
        start_ms = time.perf_counter() * 1000

        # 1. Extract structured data using Claude
        invoice_data = extract_invoice_data(raw_text, self.client)

        # 2. Validate formal correctness
        validation = validate_invoice(invoice_data)

        # 3. Match against transactions (skip if validation already failed on critical fields)
        if validation.is_valid:
            match = find_matching_transaction(invoice_data, self.transactions)
        else:
            match = None

        # 4. Route to a decision
        status, feedback, escalation_reason = route(
            validation=validation,
            match=match or _empty_match(),
            invoice=invoice_data,
        )

        elapsed_ms = time.perf_counter() * 1000 - start_ms

        result = ProcessingResult(
            invoice_id=invoice_id,
            actor_type=actor_type,
            raw_text=raw_text,
            status=status,
            invoice_data=invoice_data,
            validation=validation,
            match=match,
            feedback=feedback,
            processing_time_ms=elapsed_ms,
            escalation_reason=escalation_reason,
        )
        self._results.append(result)
        return result

    def process_batch(
        self,
        invoices: list[tuple[str, ActorType]],
    ) -> list[ProcessingResult]:
        """Process a list of (raw_text, actor_type) tuples."""
        return [self.process(text, actor) for text, actor in invoices]

    def kpi_report(self) -> KPIReport:
        """Return KPI report over all processed invoices."""
        return build_kpi_report(self._results)


def _empty_match():
    from .models import MatchResult
    return MatchResult(matched=False, confidence=0.0)
