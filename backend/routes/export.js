"use strict";
const express = require("express");
const { listInvoices, listTransactions, getStats } = require("../redis");

const router = express.Router();

router.get("/", async (_req, res) => {
  try {
    const [invoices, transactions, stats] = await Promise.all([
      listInvoices({ limit: 500 }),
      listTransactions(),
      getStats(),
    ]);

    const data = {
      exportedAt: new Date().toISOString(),
      version: "1",
      data: { stats, invoices, transactions },
    };

    const date = new Date().toISOString().slice(0, 10);
    res.setHeader("Content-Type", "application/json");
    res.setHeader("Content-Disposition", `attachment; filename="fainance-backup-${date}.json"`);
    res.send(JSON.stringify(data, null, 2));
  } catch (e) {
    res.status(500).json({ error: e.message });
  }
});

module.exports = router;
