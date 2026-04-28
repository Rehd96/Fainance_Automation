"use strict";
const fs     = require("fs");
const path   = require("path");
const crypto = require("crypto");
const yaml   = require("js-yaml");

const CONFIG_PATH = process.env.CONFIG_PATH || "/app/config.yml";

let cfg;
try {
  cfg = yaml.load(fs.readFileSync(CONFIG_PATH, "utf8")) || {};
} catch (e) {
  console.warn(`[auth] config.yml not found at ${CONFIG_PATH} — falling back to defaults (password=changeme)`);
  cfg = {};
}

const LOGS_PASSWORD   = cfg?.logs?.password   || "changeme";
const RETENTION_DAYS  = Number(cfg?.logs?.retention_days || 30);
const TOKEN_TTL_MS    = 24 * 60 * 60 * 1000;
const TOKEN_SECRET    = crypto.randomBytes(32);                           // regenerated per-process
const PASSWORD_HASH   = crypto.createHash("sha256").update(LOGS_PASSWORD).digest();

if (LOGS_PASSWORD === "changeme")
  console.warn("[auth] WARNING: logs password is the default 'changeme' — set it in config.yml");

function verifyPassword(input) {
  if (typeof input !== "string") return false;
  const inputHash = crypto.createHash("sha256").update(input).digest();
  return crypto.timingSafeEqual(inputHash, PASSWORD_HASH);
}

function issueToken() {
  const exp     = Date.now() + TOKEN_TTL_MS;
  const payload = Buffer.from(JSON.stringify({ exp })).toString("base64url");
  const sig     = crypto.createHmac("sha256", TOKEN_SECRET).update(payload).digest("base64url");
  return `${payload}.${sig}`;
}

function verifyToken(token) {
  if (!token || typeof token !== "string") return false;
  const [payload, sig] = token.split(".");
  if (!payload || !sig) return false;
  const expected = crypto.createHmac("sha256", TOKEN_SECRET).update(payload).digest("base64url");
  if (sig.length !== expected.length) return false;
  if (!crypto.timingSafeEqual(Buffer.from(sig), Buffer.from(expected))) return false;
  try {
    const { exp } = JSON.parse(Buffer.from(payload, "base64url").toString("utf8"));
    return Date.now() < exp;
  } catch { return false; }
}

function authMiddleware(req, res, next) {
  const auth  = req.headers.authorization || "";
  const token = auth.startsWith("Bearer ") ? auth.slice(7) : null;
  if (!verifyToken(token)) return res.status(401).json({ error: "unauthorized" });
  next();
}

module.exports = { verifyPassword, issueToken, authMiddleware, RETENTION_DAYS };
