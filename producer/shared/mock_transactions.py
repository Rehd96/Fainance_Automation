"""
Static mock transaction database.
The matcher searches these records when validating invoices.
"""
from datetime import date, timedelta
from decimal import Decimal

TODAY = date.today()

# Pre-seeded transactions that will match most "clean_match" invoices.
# The matcher uses fuzzy name matching, so partial supplier names work.
TRANSACTIONS = [
    {"id": "TXN-001", "amount": 1250.00, "currency": "EUR", "date": (TODAY - timedelta(days=3)).isoformat(),  "supplier": "Hotel Adriatic"},
    {"id": "TXN-002", "amount": 4800.00, "currency": "EUR", "date": (TODAY - timedelta(days=8)).isoformat(),  "supplier": "Alpine Transport"},
    {"id": "TXN-003", "amount":  320.00, "currency": "EUR", "date": (TODAY - timedelta(days=2)).isoformat(),  "supplier": "Roma Cucina"},
    {"id": "TXN-004", "amount": 3200.00, "currency": "EUR", "date": (TODAY - timedelta(days=5)).isoformat(),  "supplier": "Alpen Lodge"},
    {"id": "TXN-005", "amount":  890.00, "currency": "USD", "date": (TODAY - timedelta(days=4)).isoformat(),  "supplier": "NYC Transfers"},
    {"id": "TXN-006", "amount": 1540.00, "currency": "EUR", "date": (TODAY - timedelta(days=6)).isoformat(),  "supplier": "Hotel Riviera"},
    {"id": "TXN-007", "amount": 2100.00, "currency": "EUR", "date": (TODAY - timedelta(days=1)).isoformat(),  "supplier": "FlixBus Italia"},
    {"id": "TXN-008", "amount":  760.00, "currency": "GBP", "date": (TODAY - timedelta(days=7)).isoformat(),  "supplier": "Eurostar"},
    {"id": "TXN-009", "amount": 4200.00, "currency": "EUR", "date": (TODAY - timedelta(days=9)).isoformat(),  "supplier": "Paris Boutique"},
    {"id": "TXN-010", "amount": 1880.00, "currency": "EUR", "date": (TODAY - timedelta(days=3)).isoformat(),  "supplier": "Dolomiti Adventures"},
    {"id": "TXN-011", "amount":  430.00, "currency": "EUR", "date": (TODAY - timedelta(days=2)).isoformat(),  "supplier": "Lisbon Experience"},
    {"id": "TXN-012", "amount": 3600.00, "currency": "EUR", "date": (TODAY - timedelta(days=5)).isoformat(),  "supplier": "Ski Chalet"},
]
