"""
Mock invoice templates covering all routing scenarios.
80% readable (Python parser), 20% unreadable (Claude API).
"""
import random
import uuid
from datetime import date, timedelta
from shared.models import ActorType

TODAY = date.today

# ── Supplier catalogue ────────────────────────────────────────────────────────

SUPPLIERS = [
    # Hotels
    {"name": "Hotel Adriatic Split",      "vat": "HR12345678901", "country": "HR", "actor": ActorType.PARTNER},
    {"name": "Roma Cucina SRL",            "vat": "IT03456789012", "country": "IT", "actor": ActorType.COORDINATOR},
    {"name": "Alpen Lodge Innsbruck GmbH", "vat": "AT U12345678",  "country": "AT", "actor": ActorType.PARTNER},
    {"name": "Hotel Riviera Barcelona",   "vat": "ESB12345678",   "country": "ES", "actor": ActorType.PARTNER},
    {"name": "Paris Boutique Hotel SARL", "vat": "FR12345678901", "country": "FR", "actor": ActorType.PARTNER},
    # Transport
    {"name": "Alpine Transport GmbH",     "vat": "DE123456789",  "country": "DE", "actor": ActorType.PARTNER},
    {"name": "NYC Transfers LLC",          "vat": "US-EIN-12-3456789", "country": "US", "actor": ActorType.PARTNER},
    {"name": "FlixBus Italia SRL",        "vat": "IT09876543210", "country": "IT", "actor": ActorType.TO_TEAM},
    {"name": "Eurostar Voyages SA",       "vat": "BE0123456789",  "country": "BE", "actor": ActorType.TO_TEAM},
    # Insurance
    {"name": "Zurich Insurance AG",       "vat": "CHE123456789",  "country": "CH", "actor": ActorType.FINANCE},
    {"name": "Allianz Travel SE",         "vat": "DE987654321",   "country": "DE", "actor": ActorType.FINANCE},
    # Experiences
    {"name": "Lisbon Experience Tours",   "vat": "PT501234567",   "country": "PT", "actor": ActorType.COORDINATOR},
    {"name": "Ski Chalet Verbier SA",     "vat": "CHE987654321",  "country": "CH", "actor": ActorType.PARTNER},
    {"name": "Dolomiti Adventures SRL",   "vat": "IT12345098765", "country": "IT", "actor": ActorType.COORDINATOR},
]

# ── Invoice text templates ────────────────────────────────────────────────────

def _readable_invoice(supplier: dict, amount: float, currency: str,
                       inv_num: str, inv_date: date, due_date: date,
                       line_items: list[dict]) -> str:
    lines_text = "\n".join(
        f"- {li['desc']}: {currency} {li['amount']:.2f}"
        for li in line_items
    )
    return f"""INVOICE / FATTURA / RECHNUNG
Supplier : {supplier['name']}
VAT No.  : {supplier['vat']}
Invoice# : {inv_num}
Date     : {inv_date.isoformat()}
Due      : {due_date.isoformat()}

{lines_text}

Total    : {currency} {amount:.2f}
IBAN     : {_fake_iban(supplier['country'])}
Terms    : Net 30
"""


def _unreadable_invoice(supplier: dict, amount: float, currency: str) -> str:
    """Deliberately garbled / incomplete invoice text to trigger the AI path."""
    variants = [
        f"INV {supplier['name'][:6]}... amt {amount} {currency}\n"
        f"vat# missing\ndt {date.today().strftime('%d/%m/%y')}\n"
        f"..scan error.. total={amount}",

        f"Supplier: {supplier['name']}\n"
        f"[OCR FAIL] ████ █████ ██████\n"
        f"Amount: {amount}\nCurrency missing\n"
        f"Date: ???",

        f"FACTURE\n{supplier['name']}\n"
        f"N°: [illegible]\nMontant: {currency}{amount}\n"
        f"TVA: {supplier['vat'][:4]}XXXX\nDate: {date.today().day}/??/????",
    ]
    return random.choice(variants)


def _fake_iban(country: str) -> str:
    num = random.randint(10000000000, 99999999999)
    codes = {"IT": f"IT60X054281110100{num}", "DE": f"DE89370400440532013{num % 1000:03d}",
             "HR": f"HR12100100518630{num}", "FR": f"FR7630006000011234567890189",
             "CH": f"CH560048350123456780{num % 10}"}
    return codes.get(country, f"{country}00{num}")


# ── Scenario factory ──────────────────────────────────────────────────────────

SCENARIOS = [
    "clean_match",          # 45%
    "clean_match",
    "clean_match",
    "clean_match",
    "clean_match",
    "no_transaction",       # 12%
    "no_transaction",
    "above_threshold",      # 8%
    "missing_vat",          # 8%
    "missing_fields",       # 7%
    "line_items_mismatch",  # 10%
    "line_items_mismatch",
    "unreadable",           # 10%
    "unreadable",
]


def generate_fake_invoice() -> dict:
    """Returns a dict with invoice_id, actor_type, raw_text."""
    scenario = random.choice(SCENARIOS)
    supplier = random.choice(SUPPLIERS)
    inv_id   = f"INV-{uuid.uuid4().hex[:6].upper()}"
    currency = random.choice(["EUR", "EUR", "EUR", "USD", "GBP"])
    today    = date.today()
    inv_date = today - timedelta(days=random.randint(1, 10))
    due_date = inv_date + timedelta(days=30)
    inv_num  = f"{supplier['country']}-{today.year}-{random.randint(1000,9999)}"

    if scenario == "clean_match":
        amount     = round(random.uniform(200, 4500), 2)
        line_items = _split_amount(amount)
        raw_text   = _readable_invoice(supplier, amount, currency, inv_num, inv_date, due_date, line_items)

    elif scenario == "no_transaction":
        amount     = round(random.uniform(300, 3000), 2)
        line_items = _split_amount(amount)
        raw_text   = _readable_invoice(supplier, amount, currency, inv_num, inv_date, due_date, line_items)
        # Force a unique supplier that won't match any transaction
        supplier   = {**supplier, "name": f"Unknown Vendor {random.randint(100,999)}"}

    elif scenario == "above_threshold":
        amount     = round(random.uniform(10001, 25000), 2)
        line_items = _split_amount(amount)
        raw_text   = _readable_invoice(supplier, amount, currency, inv_num, inv_date, due_date, line_items)

    elif scenario == "missing_vat":
        amount     = round(random.uniform(200, 2000), 2)
        line_items = _split_amount(amount)
        # Build invoice without VAT line
        lines_text = "\n".join(f"- {li['desc']}: {currency} {li['amount']:.2f}" for li in line_items)
        raw_text   = (
            f"INVOICE\nSupplier: {supplier['name']}\nInvoice#: {inv_num}\n"
            f"Date: {inv_date.isoformat()}\nDue: {due_date.isoformat()}\n\n"
            f"{lines_text}\n\nTotal: {currency} {amount:.2f}\n"
        )

    elif scenario == "missing_fields":
        raw_text = (
            f"Invoice from {supplier['name']}\n"
            f"Amount: {currency} {round(random.uniform(100, 800), 2)}\n"
        )
        amount = None

    elif scenario == "line_items_mismatch":
        amount     = round(random.uniform(500, 5000), 2)
        # Line items sum to a different value
        wrong_total = amount + random.uniform(200, 1500)
        line_items = _split_amount(wrong_total)
        raw_text   = _readable_invoice(supplier, amount, currency, inv_num, inv_date, due_date, line_items)

    elif scenario == "unreadable":
        amount   = round(random.uniform(200, 3000), 2)
        raw_text = _unreadable_invoice(supplier, amount, currency)

    return {
        "invoice_id": inv_id,
        "actor_type": supplier["actor"],
        "raw_text":   raw_text,
        "scenario":   scenario,
    }


def _split_amount(total: float) -> list[dict]:
    """Split a total into 2–4 realistic line items."""
    descs = [
        "Accommodation", "Breakfast", "Dinner", "Transfer", "Guide fee",
        "Entry tickets", "Equipment rental", "Insurance premium", "Fuel surcharge",
        "Service fee", "Cleaning fee", "City tax",
    ]
    n     = random.randint(2, 4)
    parts = _random_split(total, n)
    return [{"desc": random.choice(descs), "amount": round(p, 2)} for p in parts]


def _random_split(total: float, n: int) -> list[float]:
    cuts = sorted(random.uniform(0.1, 0.9) * total for _ in range(n - 1))
    cuts = [0] + cuts + [total]
    return [cuts[i + 1] - cuts[i] for i in range(n)]
