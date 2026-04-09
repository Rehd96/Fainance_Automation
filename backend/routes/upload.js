"use strict";
const express    = require("express");
const multer     = require("multer");
const path       = require("path");
const fs         = require("fs");
const { v4: uuidv4 } = require("uuid");
const Anthropic  = require("@anthropic-ai/sdk");
const { getProducer } = require("../kafka-producer");

const router      = express.Router();
const UPLOADS_DIR = process.env.UPLOADS_DIR || "/uploads";

fs.mkdirSync(UPLOADS_DIR, { recursive: true });

// ── Multer storage ─────────────────────────────────────────────────────────────
const storage = multer.diskStorage({
  destination: UPLOADS_DIR,
  filename: (_req, file, cb) => {
    const ext = path.extname(file.originalname) || ".jpg";
    cb(null, `${uuidv4()}${ext}`);
  },
});

const upload = multer({
  storage,
  limits: { fileSize: 10 * 1024 * 1024 },
  fileFilter: (_req, file, cb) => {
    if (file.mimetype.startsWith("image/")) cb(null, true);
    else cb(new Error("Only image files are accepted"));
  },
});

const anthropic = new Anthropic({ apiKey: process.env.ANTHROPIC_API_KEY });

// ── POST /api/upload ── Step 1: OCR + field extraction, no Kafka yet ──────────
router.post("/", upload.single("image"), async (req, res) => {
  if (!req.file) return res.status(400).json({ error: "No image provided" });

  const filePath = path.join(UPLOADS_DIR, req.file.filename);

  try {
    const base64 = fs.readFileSync(filePath).toString("base64");

    // Single Claude call: OCR + structured extraction in one shot
    const response = await anthropic.messages.create({
      model:      "claude-haiku-4-5-20251001",
      max_tokens: 1536,
      messages: [{
        role: "user",
        content: [
          {
            type:   "image",
            source: { type: "base64", media_type: req.file.mimetype, data: base64 },
          },
          {
            type: "text",
            text: `This is an invoice image. Do two things:
1. Extract all visible text exactly as it appears.
2. Parse the following fields from that text.

Reply with ONLY a JSON object in this exact shape (no markdown, no explanation):
{
  "raw_text": "<full extracted text>",
  "invoice_number": "<string or null>",
  "supplier_name": "<string or null>",
  "supplier_vat": "<string or null>",
  "invoice_date": "<YYYY-MM-DD or null>",
  "due_date": "<YYYY-MM-DD or null>",
  "amount": <number or null>,
  "currency": "<EUR|USD|GBP|CHF or null>",
  "bank_account": "<string or null>",
  "payment_terms": "<string or null>"
}`,
          },
        ],
      }],
    });

    let parsed;
    try {
      const text = response.content[0].text.trim();
      // Strip markdown code fences if present
      const json = text.replace(/^```[a-z]*\n?/i, "").replace(/```$/m, "").trim();
      parsed = JSON.parse(json);
    } catch {
      parsed = { raw_text: response.content[0].text };
    }

    const invoiceId = `INV-${uuidv4().slice(0, 8).toUpperCase()}`;

    console.log(`[upload] extracted  id=${invoiceId}  file=${req.file.filename}`);

    res.json({
      invoice_id:     invoiceId,
      image_url:      `/api/upload/image/${req.file.filename}`,
      raw_text:       parsed.raw_text  || "",
      fields: {
        invoice_number: parsed.invoice_number || "",
        supplier_name:  parsed.supplier_name  || "",
        supplier_vat:   parsed.supplier_vat   || "",
        invoice_date:   parsed.invoice_date   || "",
        due_date:       parsed.due_date       || "",
        amount:         parsed.amount         ?? "",
        currency:       parsed.currency       || "EUR",
        bank_account:   parsed.bank_account   || "",
        payment_terms:  parsed.payment_terms  || "",
      },
    });

  } catch (err) {
    console.error("[upload] error:", err.message);
    fs.unlink(filePath, () => {});
    res.status(500).json({ error: err.message });
  }
});

// ── POST /api/upload/confirm ── Step 2: publish reviewed fields to Kafka ──────
router.post("/confirm", express.json(), async (req, res) => {
  const { invoice_id, raw_text, image_filename, fields } = req.body;
  if (!invoice_id || !fields) return res.status(400).json({ error: "Missing invoice_id or fields" });

  try {
    const producer = await getProducer();

    // Publish directly to invoices.validated so the matcher picks it up
    await producer.send({
      topic:    "invoices.validated",
      messages: [{
        key:   invoice_id,
        value: JSON.stringify({
          invoice_id,
          schema_version:  "1.0",
          stage:           "validated",
          created_at:      new Date().toISOString(),
          actor_type:      "PARTNER",
          raw_text:        raw_text || "",
          is_readable:     true,
          ai_processed:    true,
          confidence_score: 1.0,
          source:          "ocr_upload",
          image_filename:  image_filename || null,
          payload: {
            invoice_number: fields.invoice_number || null,
            supplier_name:  fields.supplier_name  || null,
            supplier_vat:   fields.supplier_vat   || null,
            invoice_date:   fields.invoice_date   || null,
            due_date:       fields.due_date       || null,
            amount:         fields.amount ? Number(fields.amount) : null,
            currency:       fields.currency       || null,
            line_items:     [],
            bank_account:   fields.bank_account   || null,
            payment_terms:  fields.payment_terms  || null,
          },
          validation: {
            is_valid: true,
            errors:   [],
            warnings: ["Manually reviewed via upload portal"],
          },
        }),
      }],
    });

    console.log(`[upload] confirmed  id=${invoice_id}`);
    res.json({ ok: true, invoice_id });

  } catch (err) {
    console.error("[upload/confirm] error:", err.message);
    res.status(500).json({ error: err.message });
  }
});

// ── GET /api/upload/image/:filename ───────────────────────────────────────────
router.get("/image/:filename", (req, res) => {
  const filename = path.basename(req.params.filename);
  const filePath = path.join(UPLOADS_DIR, filename);
  if (!fs.existsSync(filePath)) return res.status(404).json({ error: "Not found" });
  res.sendFile(filePath);
});

module.exports = router;
