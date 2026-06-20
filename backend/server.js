"use strict";
const express    = require("express");
const http       = require("http");
const { Server } = require("socket.io");
const cors       = require("cors");

const { startConsumer } = require("./consumer");
const { getStats, listInvoices, seedTransactions } = require("./redis");
const { seedInvoices } = require("./seed");
const logger = require("./logger");
const { pruneOlderThanDays } = require("./db");
const { RETENTION_DAYS } = require("./auth");

// Default transaction ledger — used only on first boot (Redis empty)
const DEFAULT_TRANSACTIONS = [
  { id: "TXN-001", supplier: "Hotel Adriatic",    amount: 1250.00, currency: "EUR", date: daysAgo(3),  reference: "" },
  { id: "TXN-002", supplier: "Alpine Transport",   amount: 4800.00, currency: "EUR", date: daysAgo(8),  reference: "" },
  { id: "TXN-003", supplier: "Roma Cucina",        amount:  320.00, currency: "EUR", date: daysAgo(2),  reference: "" },
  { id: "TXN-004", supplier: "Alpen Lodge",        amount: 3200.00, currency: "EUR", date: daysAgo(5),  reference: "" },
  { id: "TXN-005", supplier: "NYC Transfers",      amount:  890.00, currency: "USD", date: daysAgo(4),  reference: "" },
  { id: "TXN-006", supplier: "Hotel Riviera",      amount: 1540.00, currency: "EUR", date: daysAgo(6),  reference: "" },
  { id: "TXN-007", supplier: "FlixBus Italia",     amount: 2100.00, currency: "EUR", date: daysAgo(1),  reference: "" },
  { id: "TXN-008", supplier: "Eurostar",           amount:  760.00, currency: "GBP", date: daysAgo(7),  reference: "" },
  { id: "TXN-009", supplier: "Paris Boutique",     amount: 4200.00, currency: "EUR", date: daysAgo(9),  reference: "" },
  { id: "TXN-010", supplier: "Dolomiti Adventures",amount: 1880.00, currency: "EUR", date: daysAgo(3),  reference: "" },
  { id: "TXN-011", supplier: "Lisbon Experience",  amount:  430.00, currency: "EUR", date: daysAgo(2),  reference: "" },
  { id: "TXN-012", supplier: "Ski Chalet",         amount: 3600.00, currency: "EUR", date: daysAgo(5),  reference: "" },
];

function daysAgo(n) {
  const d = new Date();
  d.setDate(d.getDate() - n);
  return d.toISOString().slice(0, 10);
}

const PORT        = Number(process.env.PORT)        || 3000;
const CORS_ORIGIN = process.env.CORS_ORIGIN         || "*";

const app        = express();
const httpServer = http.createServer(app);
const io         = new Server(httpServer, {
  cors: { origin: CORS_ORIGIN, methods: ["GET", "POST"] },
});

// ── Middleware ─────────────────────────────────────────────────────────────────
app.use(cors({ origin: CORS_ORIGIN }));
app.use(express.json());

// ── REST routes ────────────────────────────────────────────────────────────────
app.use("/api/invoices",     require("./routes/invoices"));
app.use("/api/stats",        require("./routes/stats"));
app.use("/api/upload",       require("./routes/upload"));
app.use("/api/transactions", require("./routes/transactions"));
app.use("/api/logs",         require("./routes/logs"));
app.use("/api/export",       require("./routes/export"));
app.get("/api/health",       (_req, res) => res.json({ status: "ok" }));

// ── WebSocket ──────────────────────────────────────────────────────────────────
io.on("connection", async (socket) => {
  logger.info("ws", "client.connected", `socket=${socket.id}`, { socket_id: socket.id });

  // Send snapshot on connect so the dashboard isn't empty
  try {
    const [stats, invoices] = await Promise.all([
      getStats(),
      listInvoices({ limit: 50 }),
    ]);
    socket.emit("snapshot", { stats, invoices });
  } catch (e) {
    logger.error("ws", "snapshot.failed", e.message, { socket_id: socket.id });
  }

  socket.on("disconnect", () =>
    logger.info("ws", "client.disconnected", `socket=${socket.id}`, { socket_id: socket.id })
  );
});

// ── Bootstrap ──────────────────────────────────────────────────────────────────
(async () => {
  try {
    await seedTransactions(DEFAULT_TRANSACTIONS);
    await seedInvoices();
    await startConsumer(io);

    // Daily log retention prune
    setInterval(() => {
      try {
        const removed = pruneOlderThanDays(RETENTION_DAYS);
        if (removed) logger.info("system", "logs.pruned", `removed ${removed} rows older than ${RETENTION_DAYS} days`);
      } catch (e) { logger.error("system", "logs.prune_failed", e.message); }
    }, 24 * 60 * 60 * 1000);

    httpServer.listen(PORT, () => {
      logger.info("system", "server.started", `listening on :${PORT}`, { port: PORT, retention_days: RETENTION_DAYS });
    });
  } catch (e) {
    logger.error("system", "server.fatal", e.message);
    process.exit(1);
  }
})();
