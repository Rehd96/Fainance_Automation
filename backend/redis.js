"use strict";
const Redis = require("ioredis");

const client = new Redis(process.env.REDIS_URL || "redis://redis:6379", {
  lazyConnect: false,
  maxRetriesPerRequest: 3,
});

client.on("connect", () => console.log("[redis] connected"));
client.on("error",   (e) => console.error("[redis] error:", e.message));

// ── Invoice state ─────────────────────────────────────────────────────────────

async function saveInvoice(envelope) {
  const id  = envelope.invoice_id;
  const key = `invoice:${id}`;
  await client.set(key, JSON.stringify(envelope));
  // Add to sorted set (score = epoch ms for ordering)
  const ts = new Date(envelope.created_at).getTime();
  await client.zadd("invoices:recent", ts, id);
  // Keep only last 500 invoices in the sorted set
  await client.zremrangebyrank("invoices:recent", 0, -501);
}

async function getInvoice(id) {
  const data = await client.get(`invoice:${id}`);
  return data ? JSON.parse(data) : null;
}

async function listInvoices({ offset = 0, limit = 50, status, actor } = {}) {
  // Fetch IDs newest-first
  const ids = await client.zrevrange("invoices:recent", offset, offset + limit - 1);
  const pipeline = client.pipeline();
  ids.forEach((id) => pipeline.get(`invoice:${id}`));
  const results = await pipeline.exec();
  let invoices = results
    .map(([, v]) => (v ? JSON.parse(v) : null))
    .filter(Boolean);
  if (status) invoices = invoices.filter((i) => i.decision?.status === status);
  if (actor)  invoices = invoices.filter((i) => i.actor_type === actor);
  return invoices;
}

// ── Counters ──────────────────────────────────────────────────────────────────

async function incrementStats(decision) {
  const pipe = client.pipeline();
  pipe.incr("stats:total");
  if (decision?.status) pipe.incr(`stats:${decision.status}`);
  if (decision?.escalation_reason) pipe.incr(`stats:esc:${decision.escalation_reason}`);
  await pipe.exec();
}

async function getStats() {
  const [total, approved, rejected, escalated] = await client.mget(
    "stats:total", "stats:approved", "stats:rejected", "stats:escalated"
  );
  const t = Number(total) || 0;
  return {
    total:          t,
    approved:       Number(approved)  || 0,
    rejected:       Number(rejected)  || 0,
    escalated:      Number(escalated) || 0,
    stp_rate:       t > 0 ? ((Number(approved) || 0) / t) : 0,
    rejection_rate: t > 0 ? ((Number(rejected) || 0) / t) : 0,
    escalation_rate:t > 0 ? ((Number(escalated)|| 0) / t) : 0,
  };
}

// ── Transactions ──────────────────────────────────────────────────────────────

async function listTransactions() {
  const ids = await client.smembers("transactions:ids");
  if (!ids.length) return [];
  const pipe = client.pipeline();
  ids.forEach((id) => pipe.get(`transaction:${id}`));
  const results = await pipe.exec();
  return results.map(([, v]) => (v ? JSON.parse(v) : null)).filter(Boolean)
    .sort((a, b) => a.id.localeCompare(b.id));
}

async function saveTransaction(txn) {
  await client.set(`transaction:${txn.id}`, JSON.stringify(txn));
  await client.sadd("transactions:ids", txn.id);
  return txn;
}

async function deleteTransaction(id) {
  await client.del(`transaction:${id}`);
  await client.srem("transactions:ids", id);
}

async function seedTransactions(transactions) {
  const exists = await client.exists("transactions:ids");
  if (exists) return;
  for (const txn of transactions) await saveTransaction(txn);
  console.log(`[redis] seeded ${transactions.length} transactions`);
}

module.exports = {
  client,
  saveInvoice, getInvoice, listInvoices, incrementStats, getStats,
  listTransactions, saveTransaction, deleteTransaction, seedTransactions,
};
