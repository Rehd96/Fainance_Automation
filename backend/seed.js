"use strict";
const { client, saveInvoice, incrementStats } = require("./redis");

// ── Helpers ───────────────────────────────────────────────────────────────────

function minsAgo(n) {
  return new Date(Date.now() - n * 60 * 1000).toISOString();
}

function daysAgo(n) {
  const d = new Date();
  d.setDate(d.getDate() - n);
  return d.toISOString().slice(0, 10);
}

function inv(id, minutesAgo, actorType, aiProcessed, payload, validation, match, decision, processingMs) {
  const createdAt = minsAgo(minutesAgo);
  return {
    invoice_id:        id,
    actor_type:        actorType,
    raw_text:          "",
    stage:             "decision",
    created_at:        createdAt,
    processed_at:      new Date(new Date(createdAt).getTime() + processingMs).toISOString(),
    processing_time_ms: processingMs,
    ai_processed:      aiProcessed,
    confidence_score:  aiProcessed ? 0.45 : 0.82,
    payload,
    validation,
    match,
    decision,
  };
}

function approvedMatch(txnId, txnAmount, discrepancy, confidence) {
  return {
    matched:            true,
    transaction_id:     txnId,
    transaction_amount: txnAmount,
    discrepancy:        discrepancy,
    confidence:         confidence,
  };
}

function noMatch() {
  return { matched: false, transaction_id: null, transaction_amount: null, discrepancy: null, confidence: 0 };
}

function okValidation()            { return { is_valid: true,  errors: [],       warnings: [] }; }
function errValidation(errors)     { return { is_valid: false, errors,           warnings: [] }; }
function warnValidation(warnings)  { return { is_valid: true,  errors: [],       warnings }; }

function payload(supplier, vat, invNum, invDate, dueDate, amount, currency, iban, terms, lineItems) {
  return { supplier_name: supplier, supplier_vat: vat, invoice_number: invNum,
           invoice_date: invDate, due_date: dueDate, amount, currency,
           bank_account: iban, payment_terms: terms, line_items: lineItems || [] };
}

// ── Seed data — 24 invoices spanning the last 60 minutes ─────────────────────

const SEED_INVOICES = [

  // ── APPROVED (14) ───────────────────────────────────────────────────────────

  inv("INV-SEED001", 58, "supplier", false,
    payload("Hotel Adriatic", "IT04521830264", "HA-2026-0341", daysAgo(4), daysAgo(-26), 1250.00, "EUR", "IT60X0542811101000000123456", "Net 30",
      [{ description: "Room nights × 3", quantity: 3, unit_price: 416.67, total: 1250.00 }]),
    okValidation(),
    approvedMatch("TXN-001", 1250.00, 0.00, 0.97),
    { status: "approved", escalation_reason: null, feedback: null }, 1240),

  inv("INV-SEED002", 54, "supplier", false,
    payload("Alpine Transport SRL", "IT08834760017", "AT-0082-26", daysAgo(9), daysAgo(-21), 4800.00, "EUR", "IT60X0542811101000000654321", "Net 15",
      [{ description: "Charter transfer × 2", quantity: 2, unit_price: 2400.00, total: 4800.00 }]),
    okValidation(),
    approvedMatch("TXN-002", 4800.00, 0.00, 0.95),
    { status: "approved", escalation_reason: null, feedback: null }, 980),

  inv("INV-SEED003", 51, "supplier", false,
    payload("Roma Cucina di Bianchi", "IT12876540015", "RC-2026-119", daysAgo(3), daysAgo(-27), 320.00, "EUR", "IT60X0542811101000000789000", "Immediate",
      [{ description: "Catering service", quantity: 1, unit_price: 320.00, total: 320.00 }]),
    okValidation(),
    approvedMatch("TXN-003", 320.00, 0.00, 0.98),
    { status: "approved", escalation_reason: null, feedback: null }, 810),

  inv("INV-SEED004", 48, "supplier", false,
    payload("Alpen Lodge GmbH", "DE293847561", "ALG-2600183", daysAgo(6), daysAgo(-24), 3200.00, "EUR", "DE89370400440532013000", "Net 30",
      [{ description: "Accommodation package", quantity: 1, unit_price: 3200.00, total: 3200.00 }]),
    okValidation(),
    approvedMatch("TXN-004", 3200.00, 0.00, 0.93),
    { status: "approved", escalation_reason: null, feedback: null }, 1100),

  inv("INV-SEED005", 45, "supplier", false,
    payload("NYC Transfers Inc.", "US-94-3456789", "NYCT-4412", daysAgo(5), daysAgo(-25), 890.00, "USD", "US12345678901234567890", "Net 10",
      [{ description: "Airport transfer service", quantity: 2, unit_price: 445.00, total: 890.00 }]),
    okValidation(),
    approvedMatch("TXN-005", 890.00, 0.00, 0.91),
    { status: "approved", escalation_reason: null, feedback: null }, 760),

  inv("INV-SEED006", 42, "supplier", false,
    payload("Hotel Riviera S.p.A.", "IT07234510023", "RIV-2026-0224", daysAgo(7), daysAgo(-23), 1540.00, "EUR", "IT60X0542811101000000111222", "Net 30",
      [{ description: "Deluxe suite × 2 nights", quantity: 2, unit_price: 770.00, total: 1540.00 }]),
    warnValidation(["Invoice date is 7 days old — verify if this is a re-submission"]),
    approvedMatch("TXN-006", 1540.00, 0.00, 0.96),
    { status: "approved", escalation_reason: null, feedback: null }, 1030),

  inv("INV-SEED007", 39, "supplier", false,
    payload("FlixBus Italia S.r.l.", "IT09934560021", "FB-IT-20260187", daysAgo(2), daysAgo(-28), 2100.00, "EUR", "IT60X0542811101000000333444", "Net 30",
      [{ description: "Group transport booking", quantity: 1, unit_price: 2100.00, total: 2100.00 }]),
    okValidation(),
    approvedMatch("TXN-007", 2100.00, 0.00, 0.94),
    { status: "approved", escalation_reason: null, feedback: null }, 890),

  inv("INV-SEED008", 36, "supplier", false,
    payload("Eurostar International Ltd", "GB123456789", "ES-2026-3341", daysAgo(8), daysAgo(-22), 760.00, "GBP", "GB29NWBK60161331926819", "Net 15",
      [{ description: "Business class tickets × 2", quantity: 2, unit_price: 380.00, total: 760.00 }]),
    okValidation(),
    approvedMatch("TXN-008", 760.00, 0.00, 0.92),
    { status: "approved", escalation_reason: null, feedback: null }, 950),

  inv("INV-SEED009", 33, "ocr_upload", false,
    payload("Dolomiti Adventures SRL", "IT05678901234", "DA-2026-0055", daysAgo(4), daysAgo(-26), 1880.00, "EUR", "IT60X0542811101000000555666", "Net 30",
      [{ description: "Guided trek package", quantity: 4, unit_price: 470.00, total: 1880.00 }]),
    okValidation(),
    approvedMatch("TXN-010", 1880.00, 0.00, 0.89),
    { status: "approved", escalation_reason: null, feedback: null }, 2100),

  inv("INV-SEED010", 28, "supplier", false,
    payload("Lisbon Experience Lda", "PT501234567", "LE-2026-088", daysAgo(3), daysAgo(-27), 430.00, "EUR", "PT50002700000001234567833", "Immediate",
      [{ description: "City tour package", quantity: 2, unit_price: 215.00, total: 430.00 }]),
    okValidation(),
    approvedMatch("TXN-011", 430.00, 0.00, 0.96),
    { status: "approved", escalation_reason: null, feedback: null }, 720),

  inv("INV-SEED011", 24, "supplier", false,
    payload("Ski Chalet Verbier SA", "CH-020.3.039.338-1", "SCV-2026-0019", daysAgo(6), daysAgo(-24), 3600.00, "EUR", "CH5604835012345678009", "Net 30",
      [{ description: "Chalet rental 4 nights", quantity: 4, unit_price: 900.00, total: 3600.00 }]),
    okValidation(),
    approvedMatch("TXN-012", 3600.00, 0.00, 0.97),
    { status: "approved", escalation_reason: null, feedback: null }, 1050),

  inv("INV-SEED012", 20, "ocr_upload", false,
    payload("Hotel Adriatic", "IT04521830264", "HA-2026-0348", daysAgo(2), daysAgo(-28), 3200.00, "EUR", "IT60X0542811101000000123456", "Net 30",
      [{ description: "Conference package", quantity: 1, unit_price: 3200.00, total: 3200.00 }]),
    okValidation(),
    approvedMatch("TXN-001", 1250.00, 1950.00, 0.76),
    { status: "approved", escalation_reason: null, feedback: null }, 1780),

  inv("INV-SEED013", 14, "supplier", false,
    payload("Paris Boutique SARL", "FR12345678901", "PB-2026-0512", daysAgo(10), daysAgo(-20), 4200.00, "EUR", "FR7630006000011234567890189", "Net 30",
      [{ description: "Luxury goods procurement", quantity: 1, unit_price: 4200.00, total: 4200.00 }]),
    okValidation(),
    approvedMatch("TXN-009", 4200.00, 0.00, 0.90),
    { status: "approved", escalation_reason: null, feedback: null }, 880),

  inv("INV-SEED014", 8, "supplier", true,
    payload("Alpine Transport SRL", "IT08834760017", "AT-0091-26", daysAgo(5), daysAgo(-25), 1800.00, "EUR", "IT60X0542811101000000654321", "Net 15",
      [{ description: "Executive transfer", quantity: 3, unit_price: 600.00, total: 1800.00 }]),
    okValidation(),
    approvedMatch("TXN-002", 4800.00, 3000.00, 0.80),
    { status: "approved", escalation_reason: null, feedback: null }, 3200),

  // ── REJECTED (4) ────────────────────────────────────────────────────────────

  inv("INV-SEED015", 56, "supplier", false,
    payload("Forniture Generali SRL", "", "FG-0001", "", "", 640.00, "EUR", "", "Net 30", []),
    errValidation([
      "supplier_vat is required",
      "invoice_date is required",
      "due_date is required",
    ]),
    noMatch(),
    { status: "rejected", escalation_reason: null,
      feedback: "Invoice rejected: 3 required fields missing (supplier_vat, invoice_date, due_date). Please resubmit with complete data." }, 540),

  inv("INV-SEED016", 40, "supplier", false,
    payload("Omega Catering", "INVALID-VAT", "OC-2026-033", daysAgo(3), daysAgo(-27), -150.00, "EUR", "IT60X0542811101000000999888", "Net 30", []),
    errValidation([
      "supplier_vat format is invalid",
      "amount must be a positive number",
    ]),
    noMatch(),
    { status: "rejected", escalation_reason: null,
      feedback: "Invoice rejected: invalid VAT number format and negative amount. Please resubmit with corrected fields." }, 430),

  inv("INV-SEED017", 22, "ocr_upload", true,
    payload("", "", "", daysAgo(1), "", 950.00, "EUR", "", "", []),
    errValidation([
      "supplier_name is required",
      "supplier_vat is required",
      "invoice_number is required",
      "due_date is required",
    ]),
    noMatch(),
    { status: "rejected", escalation_reason: null,
      feedback: "Invoice rejected: 4 required fields could not be extracted from the document. Please verify image quality and resubmit." }, 4100),

  inv("INV-SEED018", 10, "supplier", false,
    payload("Delta Logistics", "IT11223344556", "DL-2026-0071", daysAgo(2), daysAgo(-28), 5200.00, "EUR", "IT60X0542811101000000112233", "Net 30",
      [{ description: "Freight service", quantity: 1, unit_price: 5200.00, total: 5200.00 },
       { description: "Surcharge", quantity: 1, unit_price: 0.00, total: 0.00 }]),
    errValidation(["line item totals do not sum to invoice amount"]),
    noMatch(),
    { status: "rejected", escalation_reason: null,
      feedback: "Invoice rejected: line item sum mismatch. Total of line items does not equal declared invoice amount." }, 670),

  // ── ESCALATED (6) ───────────────────────────────────────────────────────────

  inv("INV-SEED019", 52, "supplier", false,
    payload("Luxe Events SRL", "IT09988776655", "LE-0034-2026", daysAgo(5), daysAgo(-25), 18500.00, "EUR", "IT60X0542811101000000445566", "Net 60",
      [{ description: "Event management fee", quantity: 1, unit_price: 18500.00, total: 18500.00 }]),
    okValidation(),
    noMatch(),
    { status: "escalated", escalation_reason: "above_payment_threshold",
      feedback: "Invoice amount €18,500.00 exceeds the automatic approval threshold of €10,000. Forwarded to Finance for manual sign-off." }, 920),

  inv("INV-SEED020", 46, "supplier", false,
    payload("Global Print AG", "CH-020.1.234.567-4", "GP-2026-1102", daysAgo(4), daysAgo(-26), 7800.00, "CHF", "CH5604835012345678010", "Net 30",
      [{ description: "Print materials batch", quantity: 200, unit_price: 39.00, total: 7800.00 }]),
    okValidation(),
    noMatch(),
    { status: "escalated", escalation_reason: "no_matching_transaction",
      feedback: "No matching transaction found in the payment ledger for this supplier and amount. Forwarded to Finance for verification." }, 810),

  inv("INV-SEED021", 35, "supplier", false,
    payload("Paris Boutique SARL", "FR12345678901", "PB-2026-0531", daysAgo(9), daysAgo(-21), 4390.00, "EUR", "FR7630006000011234567890189", "Net 30",
      [{ description: "Luxury goods batch 2", quantity: 1, unit_price: 4390.00, total: 4390.00 }]),
    okValidation(),
    approvedMatch("TXN-009", 4200.00, 190.00, 0.82),
    { status: "escalated", escalation_reason: "amount_discrepancy",
      feedback: "Amount discrepancy of €190.00 between invoice (€4,390.00) and matched transaction (€4,200.00) exceeds the €50 threshold." }, 1150),

  inv("INV-SEED022", 26, "ocr_upload", true,
    payload("Vespa Rentals Italia", "IT07865432109", "VR-2026-0442", daysAgo(3), daysAgo(-27), 1100.00, "EUR", "IT60X0542811101000000667788", "Net 15",
      [{ description: "Scooter rental 5 days", quantity: 5, unit_price: 220.00, total: 1100.00 }]),
    okValidation(),
    { matched: true, transaction_id: "TXN-003", transaction_amount: 320.00, discrepancy: 780.00, confidence: 0.61 },
    { status: "escalated", escalation_reason: "low_match_confidence",
      feedback: "Match confidence 61% is below the 75% threshold. Closest transaction (TXN-003, €320.00) may not correspond to this invoice." }, 3800),

  inv("INV-SEED023", 16, "supplier", false,
    payload("Nordic Supplies AS", "NO987654321MVA", "NS-2026-0089", daysAgo(12), daysAgo(-18), 2950.00, "EUR", "NO9386011117947", "Net 30",
      [{ description: "Office supplies Q1", quantity: 1, unit_price: 2950.00, total: 2950.00 }]),
    okValidation(),
    noMatch(),
    { status: "escalated", escalation_reason: "no_matching_transaction",
      feedback: "No matching transaction found for Nordic Supplies AS within the ±14-day window around 2026-04-17." }, 760),

  inv("INV-SEED024", 5, "supplier", false,
    payload("Mega Conf Solutions", "IT02233445566", "MCS-2026-0311", daysAgo(2), daysAgo(-28), 11200.00, "EUR", "IT60X0542811101000000889900", "Net 45",
      [{ description: "Conference AV package", quantity: 1, unit_price: 8000.00, total: 8000.00 },
       { description: "Staffing (2 days)", quantity: 2, unit_price: 1600.00, total: 3200.00 }]),
    okValidation(),
    noMatch(),
    { status: "escalated", escalation_reason: "above_payment_threshold",
      feedback: "Invoice amount €11,200.00 exceeds the automatic approval threshold of €10,000. Forwarded to Finance for manual sign-off." }, 1040),
];

// ── Public function ───────────────────────────────────────────────────────────

async function seedInvoices() {
  const count = await client.zcard("invoices:recent");
  if (count > 0) return;   // already seeded — skip

  for (const envelope of SEED_INVOICES) {
    await saveInvoice(envelope);
    await incrementStats(envelope.decision);
  }

  console.log(`[seed] seeded ${SEED_INVOICES.length} mock invoices`);
}

module.exports = { seedInvoices };
