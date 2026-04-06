"use strict";
const express    = require("express");
const http       = require("http");
const { Server } = require("socket.io");
const cors       = require("cors");

const { startConsumer } = require("./consumer");
const { getStats, listInvoices } = require("./redis");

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
app.use("/api/invoices", require("./routes/invoices"));
app.use("/api/stats",    require("./routes/stats"));
app.get("/api/health",   (_req, res) => res.json({ status: "ok" }));

// ── WebSocket ──────────────────────────────────────────────────────────────────
io.on("connection", async (socket) => {
  console.log(`[ws] client connected  ${socket.id}`);

  // Send snapshot on connect so the dashboard isn't empty
  try {
    const [stats, invoices] = await Promise.all([
      getStats(),
      listInvoices({ limit: 50 }),
    ]);
    socket.emit("snapshot", { stats, invoices });
  } catch (e) {
    console.error("[ws] snapshot error:", e.message);
  }

  socket.on("disconnect", () =>
    console.log(`[ws] client disconnected  ${socket.id}`)
  );
});

// ── Bootstrap ──────────────────────────────────────────────────────────────────
(async () => {
  try {
    await startConsumer(io);
    httpServer.listen(PORT, () =>
      console.log(`[server] listening on :${PORT}`)
    );
  } catch (e) {
    console.error("[server] fatal startup error:", e);
    process.exit(1);
  }
})();
