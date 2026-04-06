"""
Demo: CompanyABC Invoice Processing Prototype

Runs 8 sample invoices through the full pipeline and prints
individual decisions + KPI dashboard.

Each invoice represents a realistic scenario drawn from the
case study problem statement.
"""
import os
from datetime import date, timedelta
from decimal import Decimal

from src.invoice_processor import ActorType, InvoiceProcessor
from src.invoice_processor.models import Currency, Transaction

# ---------------------------------------------------------------------------
# Mock transaction database (credit card + bank transfer records)
# In production this would connect to the ERP / card management system.
# ---------------------------------------------------------------------------
TODAY = date.today()

TRANSACTIONS: list[Transaction] = [
    Transaction(
        transaction_id="TXN-001",
        amount=Decimal("1250.00"),
        currency=Currency.EUR,
        date=TODAY - timedelta(days=3),
        supplier_name="Hotel Adriatic Split",
        payment_method="card",
    ),
    Transaction(
        transaction_id="TXN-002",
        amount=Decimal("4800.00"),
        currency=Currency.EUR,
        date=TODAY - timedelta(days=10),
        supplier_name="Alpine Transport GmbH",
        payment_method="bank_transfer",
        reference="REF-2024-0892",
    ),
    Transaction(
        transaction_id="TXN-003",
        amount=Decimal("320.00"),
        currency=Currency.EUR,
        date=TODAY - timedelta(days=2),
        supplier_name="Roma Cucina SRL",
        payment_method="card",
    ),
    Transaction(
        transaction_id="TXN-004",
        amount=Decimal("15600.00"),
        currency=Currency.EUR,
        date=TODAY - timedelta(days=7),
        supplier_name="Zurich Insurance AG",
        payment_method="bank_transfer",
    ),
    Transaction(
        transaction_id="TXN-005",
        amount=Decimal("890.00"),
        currency=Currency.USD,
        date=TODAY - timedelta(days=5),
        supplier_name="NYC Transfers LLC",
        payment_method="card",
    ),
]

# ---------------------------------------------------------------------------
# Sample invoices — each covers a distinct processing scenario
# ---------------------------------------------------------------------------
SAMPLE_INVOICES: list[tuple[str, ActorType, str]] = [
    # --- SCENARIO 1: Clean invoice, perfect match → APPROVED ---
    (
        f"""INVOICE
Supplier: Hotel Adriatic Split
VAT: HR12345678901
Invoice No: 2024-ADR-0421
Invoice Date: {TODAY - timedelta(days=3)}
Due Date: {TODAY + timedelta(days=27)}
Amount: EUR 1,250.00

Services:
- Accommodation 3 nights x EUR 350.00 = EUR 1,050.00
- Breakfast supplement 3 x EUR 66.67 = EUR 200.01

Total: EUR 1,250.00
IBAN: HR1210010051863000160""",
        ActorType.PARTNER,
        "Clean invoice, amount matches transaction exactly",
    ),

    # --- SCENARIO 2: Missing VAT number → REJECTED ---
    (
        f"""Invoice from Alpine Transport GmbH
Invoice number: AT-2024-0089
Date: {TODAY - timedelta(days=10)}
Due: {TODAY + timedelta(days=20)}

Coach transfer Milan–Zurich: EUR 4,800.00

Total due: EUR 4,800.00
Payment: Bank transfer
""",
        ActorType.PARTNER,
        "Missing VAT number — should be rejected with feedback",
    ),

    # --- SCENARIO 3: Valid, matched, small discrepancy (rounding) → APPROVED ---
    (
        f"""FATTURA / INVOICE
Fornitore: Roma Cucina SRL
P.IVA: IT03456789012
N. Fattura: RC-2024-00891
Data: {TODAY - timedelta(days=2)}
Scadenza: {TODAY + timedelta(days=28)}

Servizi di catering gruppo 8 persone: EUR 320.00

Totale: EUR 320.00
Coordinate bancarie: IT60X0542811101000000123456""",
        ActorType.COORDINATOR,
        "Italian invoice (catering), matches TXN-003",
    ),

    # --- SCENARIO 4: Amount above approval threshold → ESCALATED ---
    (
        f"""INVOICE
Zurich Insurance AG
VAT: CHE-123.456.789
Invoice: ZI-2024-4410
Date: {TODAY - timedelta(days=7)}
Due: {TODAY + timedelta(days=23)}

Annual group travel insurance policy — 6 markets
Premium: EUR 15,600.00

Total: EUR 15,600.00
IBAN: CH5604835012345678009""",
        ActorType.PARTNER,
        "Above €10k threshold — escalated to Finance for approval",
    ),

    # --- SCENARIO 5: No matching transaction found → ESCALATED ---
    (
        f"""INVOICE
Lisbon Experience Tours
VAT: PT501234567
Invoice: LET-2024-0078
Date: {TODAY - timedelta(days=1)}
Due: {TODAY + timedelta(days=29)}

Half-day Sintra tour (12 pax): EUR 960.00

Total: EUR 960.00
IBAN: PT50003503360000000006341""",
        ActorType.COORDINATOR,
        "No transaction found — payment may be pending or via unreported method",
    ),

    # --- SCENARIO 6: Multiple validation errors → REJECTED ---
    (
        """Invoice
Supplier: Some Hotel
Invoice amount: -200
Currency: DOLLARS
Date: 2030-01-01
""",
        ActorType.TO_TEAM,
        "Multiple errors: future date, negative amount, bad currency, missing fields",
    ),

    # --- SCENARIO 7: USD invoice, good match → APPROVED ---
    (
        f"""INVOICE
NYC Transfers LLC
Tax ID: US-EIN-12-3456789
Invoice #: NYC-2024-891
Date: {TODAY - timedelta(days=5)}
Due: {TODAY + timedelta(days=25)}

Airport transfer JFK x 2: USD 445.00
Airport transfer EWR x 1: USD 445.00

Total: USD 890.00
Routing: 021000021 | Account: 1234567890""",
        ActorType.PARTNER,
        "USD invoice — matches TXN-005",
    ),

    # --- SCENARIO 8: Line items don't sum to total → REJECTED ---
    (
        f"""INVOICE
Ski Chalet Verbier SA
TVA: CHE-987.654.321
Facture: SCV-2024-0055
Date: {TODAY - timedelta(days=4)}
Échéance: {TODAY + timedelta(days=26)}

Hébergement 5 nuits: CHF 2,500.00
Ski pass 5 jours x5 pax: CHF 3,750.00
Equipment rental: CHF 800.00

Total: CHF 8,500.00
IBAN: CH56 0483 5012 3456 7800 9""",
        ActorType.PARTNER,
        "Line items sum to CHF 7,050 but total claims CHF 8,500 — error",
    ),
]


def print_result(result, description: str, index: int) -> None:
    status_icons = {
        "approved": "✓ APPROVED",
        "rejected": "✗ REJECTED",
        "escalated": "↑ ESCALATED",
    }
    icon = status_icons.get(result.status.value, result.status.value.upper())

    print(f"\n{'─' * 60}")
    print(f"[{index}] {description}")
    print(f"    Actor: {result.actor_type.value}  |  ID: {result.invoice_id}")
    print(f"    Decision: {icon}  ({result.processing_time_ms:.0f}ms)")

    if result.invoice_data:
        d = result.invoice_data
        if d.supplier_name:
            print(f"    Supplier: {d.supplier_name}  |  Amount: {d.amount} {d.currency}")

    if result.status.value == "approved" and result.match:
        print(f"    Matched transaction: {result.match.transaction_id} "
              f"(confidence: {result.match.confidence:.0%})")

    if result.escalation_reason:
        print(f"    Escalation reason: {result.escalation_reason.value}")

    if result.feedback:
        # Print first 3 lines of feedback to keep output readable
        feedback_lines = result.feedback.strip().split("\n")[:4]
        print("    Feedback preview:")
        for line in feedback_lines:
            print(f"      {line}")
        if len(result.feedback.strip().split("\n")) > 4:
            print("      ...")


def main():
    print("CompanyABC — Invoice Processing Prototype")
    print("Initialising processor and loading transactions...")

    processor = InvoiceProcessor(
        transactions=TRANSACTIONS,
        api_key=os.environ.get("ANTHROPIC_API_KEY"),
    )

    print(f"Processing {len(SAMPLE_INVOICES)} sample invoices...\n")

    results = []
    for i, (raw_text, actor_type, description) in enumerate(SAMPLE_INVOICES, 1):
        print(f"  Processing [{i}/{len(SAMPLE_INVOICES)}] {description[:50]}...", end="", flush=True)
        result = processor.process(raw_text, actor_type)
        results.append(result)
        print(f" {result.status.value.upper()} ({result.processing_time_ms:.0f}ms)")

    print("\n--- Individual Results ---")
    for i, (result, (_, _, description)) in enumerate(zip(results, SAMPLE_INVOICES), 1):
        print_result(result, description, i)

    # Print KPI dashboard
    processor.kpi_report().print_report()


if __name__ == "__main__":
    main()
