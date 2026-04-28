"use strict";
const express = require("express");
const { v4: uuidv4 } = require("uuid");
const { listTransactions, saveTransaction, deleteTransaction } = require("../redis");
const logger = require("../logger");

const router = express.Router();

// GET /api/transactions
router.get("/", async (_req, res) => {
  try {
    res.json(await listTransactions());
  } catch (e) {
    logger.error("transactions", "list.failed", e.message);
    res.status(500).json({ error: e.message });
  }
});

// POST /api/transactions
router.post("/", async (req, res) => {
  const { supplier, amount, currency, date, reference } = req.body;
  if (!supplier || !amount || !currency || !date)
    return res.status(400).json({ error: "supplier, amount, currency and date are required" });

  const txn = {
    id:        `TXN-${uuidv4().slice(0, 6).toUpperCase()}`,
    supplier:  supplier.trim(),
    amount:    Number(amount),
    currency:  currency.toUpperCase(),
    date,
    reference: reference || "",
  };

  try {
    await saveTransaction(txn);
    logger.info("transactions", "created", `${txn.id} ${txn.supplier} ${txn.amount} ${txn.currency}`, txn);
    res.status(201).json(txn);
  } catch (e) {
    logger.error("transactions", "create.failed", e.message, txn);
    res.status(500).json({ error: e.message });
  }
});

// PUT /api/transactions/:id
router.put("/:id", async (req, res) => {
  const { supplier, amount, currency, date, reference } = req.body;
  const txn = {
    id:        req.params.id,
    supplier:  (supplier || "").trim(),
    amount:    Number(amount),
    currency:  (currency || "EUR").toUpperCase(),
    date:      date || "",
    reference: reference || "",
  };
  try {
    await saveTransaction(txn);
    logger.info("transactions", "updated", `${txn.id} ${txn.supplier} ${txn.amount} ${txn.currency}`, txn);
    res.json(txn);
  } catch (e) {
    logger.error("transactions", "update.failed", e.message, txn);
    res.status(500).json({ error: e.message });
  }
});

// DELETE /api/transactions/:id
router.delete("/:id", async (req, res) => {
  try {
    await deleteTransaction(req.params.id);
    logger.info("transactions", "deleted", req.params.id, { id: req.params.id });
    res.json({ ok: true });
  } catch (e) {
    logger.error("transactions", "delete.failed", e.message, { id: req.params.id });
    res.status(500).json({ error: e.message });
  }
});

module.exports = router;
