"use strict";
const Database = require("better-sqlite3");
const fs       = require("fs");
const path     = require("path");

const DB_DIR  = process.env.DATA_DIR || "/data";
const DB_PATH = path.join(DB_DIR, "logs.db");

fs.mkdirSync(DB_DIR, { recursive: true });

const db = new Database(DB_PATH);
db.pragma("journal_mode = WAL");

db.exec(`
  CREATE TABLE IF NOT EXISTS logs (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp     TEXT    NOT NULL,
    level         TEXT    NOT NULL,
    source        TEXT    NOT NULL,
    event         TEXT    NOT NULL,
    message       TEXT,
    metadata_json TEXT
  );
  CREATE INDEX IF NOT EXISTS idx_logs_timestamp ON logs(timestamp);
  CREATE INDEX IF NOT EXISTS idx_logs_source    ON logs(source);
  CREATE INDEX IF NOT EXISTS idx_logs_level     ON logs(level);
  CREATE INDEX IF NOT EXISTS idx_logs_event     ON logs(event);
`);

const insertStmt = db.prepare(`
  INSERT INTO logs (timestamp, level, source, event, message, metadata_json)
  VALUES (?, ?, ?, ?, ?, ?)
`);

function insertLog(row) {
  insertStmt.run(row.timestamp, row.level, row.source, row.event, row.message, row.metadata_json);
}

function queryLogs({ offset = 0, limit = 100, level, source, event, q, since } = {}) {
  const where  = [];
  const params = [];
  if (level)  { where.push("level = ?");          params.push(level); }
  if (source) { where.push("source = ?");         params.push(source); }
  if (event)  { where.push("event LIKE ?");       params.push(`%${event}%`); }
  if (q)      { where.push("(message LIKE ? OR metadata_json LIKE ?)"); params.push(`%${q}%`, `%${q}%`); }
  if (since)  { where.push("timestamp >= ?");     params.push(since); }

  const clause = where.length ? `WHERE ${where.join(" AND ")}` : "";
  const total  = db.prepare(`SELECT COUNT(*) AS c FROM logs ${clause}`).get(...params).c;
  const rows   = db.prepare(`SELECT * FROM logs ${clause} ORDER BY id DESC LIMIT ? OFFSET ?`).all(...params, limit, offset);
  return { total, rows };
}

function pruneOlderThanDays(days) {
  const cutoff = new Date(Date.now() - days * 86400_000).toISOString();
  const info   = db.prepare("DELETE FROM logs WHERE timestamp < ?").run(cutoff);
  return info.changes;
}

module.exports = { db, insertLog, queryLogs, pruneOlderThanDays };
