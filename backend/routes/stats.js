"use strict";
const { Router } = require("express");
const { getStats } = require("../redis");

const router = Router();

router.get("/", async (_req, res) => {
  try {
    res.json(await getStats());
  } catch (e) {
    res.status(500).json({ error: e.message });
  }
});

module.exports = router;
