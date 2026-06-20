"use strict";
const express = require("express");
const { queryLogs } = require("../db");
const { verifyPassword, issueToken, authMiddleware } = require("../auth");
const logger = require("../logger");

const router = express.Router();

// POST /api/logs/auth — exchange password for a token
router.post("/auth", express.json(), (req, res) => {
  const { password } = req.body || {};
  if (!verifyPassword(password)) {
    logger.warn("auth", "login.failure", "Invalid password attempt", { ip: req.ip });
    return res.status(401).json({ error: "invalid password" });
  }
  logger.info("auth", "login.success", "Logs viewer login", { ip: req.ip });
  res.json({ token: issueToken() });
});

// GET /api/logs — paginated, filterable
router.get("/", authMiddleware, (req, res) => {
  const offset = Math.max(0, Number(req.query.offset) || 0);
  const limit  = Math.min(500, Math.max(1, Number(req.query.limit) || 100));
  const { level, source, event, q, since } = req.query;
  res.json(queryLogs({ offset, limit, level, source, event, q, since }));
});

module.exports = router;
