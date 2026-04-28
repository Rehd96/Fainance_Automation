"use strict";
const { insertLog } = require("./db");

const LEVELS = new Set(["debug", "info", "warn", "error"]);

function log({ level = "info", source, event, message = "", metadata = null }) {
  if (!LEVELS.has(level)) level = "info";
  const ts  = new Date().toISOString();
  const md  = metadata ? JSON.stringify(metadata) : null;
  const row = { timestamp: ts, level, source, event, message, metadata_json: md };

  try { insertLog(row); }
  catch (e) { console.error("[logger] insert failed:", e.message); }

  const tag = `[${source}/${event}]`;
  const out = level === "error" ? console.error
            : level === "warn"  ? console.warn
            : console.log;
  out(`${ts} ${level.toUpperCase().padEnd(5)} ${tag} ${message}${md ? `  ${md}` : ""}`);
}

const logger = {
  debug: (source, event, message, metadata) => log({ level: "debug", source, event, message, metadata }),
  info:  (source, event, message, metadata) => log({ level: "info",  source, event, message, metadata }),
  warn:  (source, event, message, metadata) => log({ level: "warn",  source, event, message, metadata }),
  error: (source, event, message, metadata) => log({ level: "error", source, event, message, metadata }),
};

module.exports = logger;
