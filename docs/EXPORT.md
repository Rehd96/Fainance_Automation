# Data Export & Backup

How to download a snapshot of all invoice and transaction data from Fainance Automation.

---

## From the Dashboard UI (recommended)

1. Open the app at `http://localhost` (or the VPS URL).
2. Go to the **Dashboard** view.
3. In the **Recent Invoices** section, click **Export Backup**.
4. The button shows **Exporting…** while the download is prepared.
5. The browser downloads `fainance-backup-YYYY-MM-DD.json`.

---

## Via API

The export endpoint is unauthenticated (same as other `/api/*` routes — the app runs
on a private VPS, not exposed publicly):

```bash
curl -s http://localhost:3000/api/export \
  -o "fainance-backup-$(date +%F).json"
```

From the VPS:

```bash
curl -s http://127.0.0.1/api/export \
  -o "fainance-backup-$(date +%F).json"
```

---

## What is exported

```json
{
  "exportedAt": "2026-06-20T14:00:00.000Z",
  "version": "1",
  "data": {
    "stats": { … },
    "invoices": [ … ],
    "transactions": [ … ]
  }
}
```

| Key | Contents |
|---|---|
| `stats` | Aggregate counters: total, approved, rejected, escalated, per-reason escalation counts, rates |
| `invoices` | Up to 500 most-recent processed invoices with full `InvoiceEnvelope` (parsed fields, validation result, match result, decision) |
| `transactions` | Complete payment ledger (all `TXN-*` records: supplier, amount, currency, date, reference) |

**Not included:** raw uploaded files (invoice images/PDFs). Those are processed in memory
and not persisted to disk. Re-upload originals if needed.

**Not included:** Kafka topic offsets or producer internal state — these reset on
container restart and are not meant to be restored.

---

## Redis state note

All application data lives in Redis. If the Redis container is removed with `docker compose down -v`,
the data is wiped. Export **before** doing a full teardown or before upgrading the stack.

---

## Recommended schedule

Run a cron or script that hits `/api/export` nightly and stores the JSON off-site:

```bash
# On the VPS — add to crontab
0 3 * * * curl -s http://127.0.0.1/api/export \
  -o "/backups/fainance-backup-$(date +\%F).json" && \
  find /backups -name "fainance-backup-*.json" -mtime +30 -delete
```

To also export the Redis dump file directly:

```bash
docker exec fainance-redis-1 redis-cli BGSAVE
docker cp fainance-redis-1:/data/dump.rdb "/backups/redis-$(date +%F).rdb"
```
