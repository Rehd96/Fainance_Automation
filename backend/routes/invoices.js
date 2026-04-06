"use strict";
const { Router } = require("express");
const { getInvoice, listInvoices } = require("../redis");

const router = Router();

router.get("/", async (req, res) => {
  try {
    const { offset = 0, limit = 50, status, actor } = req.query;
    const invoices = await listInvoices({
      offset: Number(offset),
      limit:  Math.min(Number(limit), 200),
      status,
      actor,
    });
    res.json({ invoices, count: invoices.length });
  } catch (e) {
    res.status(500).json({ error: e.message });
  }
});

router.get("/:id", async (req, res) => {
  try {
    const inv = await getInvoice(req.params.id);
    if (!inv) return res.status(404).json({ error: "Not found" });
    res.json(inv);
  } catch (e) {
    res.status(500).json({ error: e.message });
  }
});

module.exports = router;
