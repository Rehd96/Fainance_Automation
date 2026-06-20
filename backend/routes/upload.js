"use strict";
const express    = require("express");
const multer     = require("multer");
const path       = require("path");
const fs         = require("fs");
const os         = require("os");
const { execFile } = require("child_process");
const { promisify } = require("util");
const { v4: uuidv4 } = require("uuid");
const { getProducer } = require("../kafka-producer");
const logger = require("../logger");

const execFileAsync = promisify(execFile);

const router      = express.Router();
const UPLOADS_DIR = process.env.UPLOADS_DIR || "/uploads";
const OLLAMA_URL  = process.env.OLLAMA_URL  || "http://localhost:11434";
const OLLAMA_MODEL = process.env.OLLAMA_MODEL || "qwen2.5vl:7b";

fs.mkdirSync(UPLOADS_DIR, { recursive: true });

// ── Multer storage ─────────────────────────────────────────────────────────────
const storage = multer.diskStorage({
  destination: UPLOADS_DIR,
  filename: (_req, file, cb) => {
    const ext = path.extname(file.originalname) || (file.mimetype === "application/pdf" ? ".pdf" : ".jpg");
    cb(null, `${uuidv4()}${ext}`);
  },
});

const ACCEPTED_MIMES = new Set([
  "image/jpeg", "image/png", "image/webp", "image/gif", "image/bmp", "image/tiff",
  "application/pdf",
]);
const MAX_BYTES = 10 * 1024 * 1024; // 10 MB

const upload = multer({
  storage,
  limits: { fileSize: MAX_BYTES },
  fileFilter: (_req, file, cb) => {
    if (ACCEPTED_MIMES.has(file.mimetype)) cb(null, true);
    else cb(new Error(`Unsupported file type: ${file.mimetype}. Accepted: PDF, JPEG, PNG, WEBP, GIF, BMP, TIFF.`));
  },
});

const fmtBytes = (n) => n < 1024 ? `${n}B` : n < 1048576 ? `${(n/1024).toFixed(1)}KB` : n < 1073741824 ? `${(n/1048576).toFixed(2)}MB` : `${(n/1073741824).toFixed(2)}GB`;

// ── PDF → base64 JPEG pages ───────────────────────────────────────────────────
async function pdfToBase64Pages(pdfPath) {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "inv-"));
  try {
    await execFileAsync("pdftoppm", ["-jpeg", "-r", "150", pdfPath, path.join(tmpDir, "p")]);
    return fs.readdirSync(tmpDir)
      .filter(f => f.endsWith(".jpg"))
      .sort()
      .map(f => fs.readFileSync(path.join(tmpDir, f)).toString("base64"));
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
}

// ── POST /api/upload ── Step 1: OCR + field extraction, no Kafka yet ──────────
router.post("/", upload.single("image"), async (req, res) => {
  if (!req.file) return res.status(400).json({ error: "No file provided" });

  const filePath = path.join(UPLOADS_DIR, req.file.filename);
  const isPdf    = req.file.mimetype === "application/pdf";
  const t0       = Date.now();

  logger.info("upload", "received",
    `${req.file.originalname} (${fmtBytes(req.file.size)}, ${req.file.mimetype})`,
    {
      filename:    req.file.filename,
      original:    req.file.originalname,
      mime_type:   req.file.mimetype,
      size_bytes:  req.file.size,
    });

  try {
    // Build image content blocks — one per page for PDFs, one for images
    let imageBlocks;
    if (isPdf) {
      const tConv = Date.now();
      const pages = await pdfToBase64Pages(filePath);
      if (pages.length === 0) throw new Error("PDF has no renderable pages");
      const totalB64 = pages.reduce((s, p) => s + p.length, 0);
      logger.info("upload", "pdf.rasterised",
        `${pages.length} page${pages.length === 1 ? "" : "s"} from ${req.file.filename}`,
        { pages: pages.length, base64_bytes: totalB64, conv_ms: Date.now() - tConv });
      imageBlocks = pages.map(data => ({
        type: "image",
        source: { type: "base64", media_type: "image/jpeg", data },
      }));
    } else {
      imageBlocks = [{
        type: "image",
        source: { type: "base64", media_type: req.file.mimetype, data: fs.readFileSync(filePath).toString("base64") },
      }];
    }

    logger.debug("upload", "ollama.calling", `images=${imageBlocks.length}`,
      { model: OLLAMA_MODEL, images: imageBlocks.length });
    const tApi = Date.now();
    const ollamaRes = await fetch(`${OLLAMA_URL}/api/chat`, {
      method:  "POST",
      headers: { "Content-Type": "application/json" },
      signal:  AbortSignal.timeout(270_000),
      body: JSON.stringify({
        model:  OLLAMA_MODEL,
        messages: [{
          role:    "user",
          content: `Examine the attached document${imageBlocks.length > 1 ? ` (${imageBlocks.length} pages)` : ""} carefully. Do three things:
1. Identify what kind of document this is and summarise its visible content.
2. Extract all visible text exactly as it appears, combining all pages.
3. Parse the invoice fields below — leave them null if the document is NOT an invoice.

Reply with ONLY a JSON object in this exact shape (no markdown, no explanation):
{
  "document_type": "<one of: invoice, receipt, contract, letter, statement, other>",
  "is_invoice": <true or false>,
  "summary": "<one-line description of what is visible in the document>",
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
          images: imageBlocks.map(b => b.source.data),
        }],
        stream: false,
        format: "json",
      }),
    });
    const apiMs = Date.now() - tApi;

    if (!ollamaRes.ok) {
      const err = await ollamaRes.text();
      throw new Error(`Ollama error: ${err}`);
    }

    const ollamaData = await ollamaRes.json();
    logger.info("upload", "ollama.responded",
      `api_ms=${apiMs} in=${ollamaData.prompt_eval_count ?? "?"} out=${ollamaData.eval_count ?? "?"}`,
      {
        api_ms:        apiMs,
        input_tokens:  ollamaData.prompt_eval_count,
        output_tokens: ollamaData.eval_count,
        done_reason:   ollamaData.done_reason,
      });

    let parsed;
    try {
      parsed = JSON.parse(ollamaData.message?.content || "{}");
    } catch {
      parsed = { raw_text: ollamaData.message?.content || "" };
    }

    const invoiceId      = `INV-${uuidv4().slice(0, 8).toUpperCase()}`;
    const documentType   = parsed.document_type || "unknown";
    const summary        = parsed.summary        || "";
    const isInvoiceFlag  = parsed.is_invoice ?? (documentType === "invoice");
    const filledFields   = ["invoice_number","supplier_name","supplier_vat","invoice_date","due_date","amount","currency","bank_account","payment_terms"]
                             .filter(k => parsed[k] != null && parsed[k] !== "").length;

    logger.info("upload", "context.detected",
      `${invoiceId} → ${documentType} (${filledFields}/9 fields)`,
      {
        invoice_id:     invoiceId,
        document_type:  documentType,
        is_invoice:     isInvoiceFlag,
        summary,
        fields_filled:  filledFields,
        page_count:     imageBlocks.length,
      });
    if (!isInvoiceFlag) {
      logger.warn("upload", "context.not_invoice",
        `${invoiceId} document does NOT look like an invoice (type=${documentType})`,
        { invoice_id: invoiceId, document_type: documentType });
    }
    logger.info("upload", "done",
      `${invoiceId} total_ms=${Date.now() - t0}`,
      { invoice_id: invoiceId, total_ms: Date.now() - t0 });

    res.json({
      invoice_id:     invoiceId,
      image_url:      `/api/upload/image/${req.file.filename}`,
      raw_text:       parsed.raw_text  || "",
      context: {
        document_type:   documentType,
        is_invoice:      isInvoiceFlag,
        summary,
        page_count:      imageBlocks.length,
        file_size_bytes: req.file.size,
        file_size_human: fmtBytes(req.file.size),
        mime_type:       req.file.mimetype,
        processing_ms:   Date.now() - t0,
        fields_filled:   filledFields,
      },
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
    logger.error("upload", "failed", err.message, { filename: req.file.filename, mime_type: req.file.mimetype });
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

    logger.info("upload", "confirmed", `${invoice_id} → invoices.validated`,
      { invoice_id, fields });
    res.json({ ok: true, invoice_id });

  } catch (err) {
    logger.error("upload", "confirm.failed", err.message, { invoice_id });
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
