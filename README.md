# Fainance Automation

A real-time, event-driven invoice processing platform built for Accounts Payable automation. Users upload invoice photos directly from their device — the system OCRs the image via Claude AI, extracts structured fields, lets the user review and correct them, then runs the invoice through a full validation, matching, and routing pipeline, surfacing results live in the browser.

---

## Overview

Invoices arrive through a web upload portal (or from a configurable synthetic generator for demos). Each one flows through a staged pipeline and receives one of three outcomes:

| Decision | Condition |
|---|---|
| **Approved** | Valid fields, matched transaction, amount within threshold, high confidence |
| **Rejected** | Formal validation errors — returned with structured feedback |
| **Escalated** | Requires human review: high value, no matching transaction, amount discrepancy, or low match confidence |

Target KPIs: **STP rate > 60%** · **Escalation rate < 15%**

---

## Architecture

```
  Browser
     │  upload image
     ▼
┌─────────────────────────────────────┐
│          Backend  (Node.js)         │
│                                     │
│  POST /api/upload                   │
│    └─ Claude Vision OCR             │
│    └─ field extraction              │
│                                     │
│  POST /api/upload/confirm           │
│    └─ publish → invoices.validated  │
│                                     │
│  Kafka consumer (decisions/stage)   │
│  Redis state store                  │
│  Socket.io WebSocket push           │
│  REST API                           │
└──────────────┬──────────────────────┘
               │ Kafka topics
               ▼
┌─────────────────────────────────────┐
│          Producer  (Python)         │
│                                     │
│  parser   → invoices.parsed         │
│  enricher → invoices.ai_enriched    │
│  validator→ invoices.validated      │
│  matcher  → invoices.matched   ◄── reads transactions from Redis
│  router   → invoices.decisions      │
│  generator (optional, for demos)    │
└─────────────────────────────────────┘
```

### Kafka pipeline — 6 topics

```
invoices.raw
    ├─► invoices.parsed        (regex parser — readable text)
    │       └─► invoices.validated
    └─► invoices.ai_enriched   (Claude API — unreadable/low-confidence)
            └─► invoices.validated
                    └─► invoices.matched
                            └─► invoices.decisions
```

OCR uploads skip directly to `invoices.validated` (user has already reviewed the fields), so only the matcher and router run.

---

## User Interfaces

| View | Path | Audience |
|---|---|---|
| **Upload** | `/` | Anyone — photograph or select an invoice, review extracted fields, submit |
| **Dashboard** | `/dashboard` | Management — live KPI cards, volume chart, decision distribution, invoice table |
| **Operator Workbench** | `/operator` | AP team — invoice queue, pipeline timeline, full detail panel, manual overrides |
| **Transaction Ledger** | `/transactions` | Finance admin — add, edit, delete the transactions the matcher uses for approval |

---

## Components

### Backend (`backend/`)

Node.js service — Express, KafkaJS, Socket.io, ioredis.

| File | Role |
|---|---|
| `server.js` | Express app, Socket.io, bootstrap, seed transactions |
| `consumer.js` | Kafka consumer — decisions + stage updates → WebSocket push |
| `redis.js` | Invoice state, counters, transaction CRUD |
| `kafka-producer.js` | Shared Kafka producer singleton for upload route |
| `routes/upload.js` | `POST /api/upload` — Claude Vision OCR + field extraction · `POST /api/upload/confirm` — publish to Kafka |
| `routes/invoices.js` | `GET /api/invoices` — paginated list with filters |
| `routes/stats.js` | `GET /api/stats` — aggregate counters |
| `routes/transactions.js` | `GET/POST/PUT/DELETE /api/transactions` — live ledger management |

### Producer (`producer/`)

Single Python process — six async workers via `asyncio.gather()`.

| Worker | Consumes | Produces | Notes |
|---|---|---|---|
| `generator` | — | `invoices.raw` | Synthetic invoice flood — disabled by default |
| `parser` | `invoices.raw` | `invoices.parsed` or `invoices.ai_enriched` | Regex extraction; routes low-confidence to AI |
| `enricher` | `invoices.ai_enriched` | `invoices.validated` | Claude `claude-haiku-4-5-20251001` structured output |
| `validator` | `invoices.parsed` | `invoices.validated` | Rule checks: VAT, dates, amounts, line items |
| `matcher` | `invoices.validated` | `invoices.matched` | Fuzzy match against Redis transaction ledger |
| `router` | `invoices.matched` | `invoices.decisions` | APPROVED / REJECTED / ESCALATED with feedback |

**Matching logic:** amount proximity ±5% (65% weight) + Jaccard supplier name similarity (35% weight) within ±14-day date window.

**Routing thresholds:** auto-approval cap €10,000 · discrepancy escalation >€50 · low confidence <75%.

### Frontend (`frontend/`)

Vue 3 SPA — Pinia, Vue Router, Tailwind CSS, Chart.js — served by Nginx.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Message broker | Apache Kafka (Confluent 7.5, 6 topics) |
| State store | Redis 7 (sorted set + hash counters + transaction ledger, 128 MB cap) |
| Producer | Python 3.11, aiokafka, Pydantic v2, Anthropic SDK, redis-py |
| AI (OCR + enrichment) | Claude `claude-haiku-4-5-20251001` — Vision + structured JSON output |
| Backend | Node.js 20, KafkaJS, Socket.io, ioredis, multer |
| Frontend | Vue 3, Pinia, Vue Router, Tailwind CSS, Chart.js |
| Serving | Nginx (SPA routing, `/api/` proxy, WebSocket upgrade, 15 MB upload limit) |
| Orchestration | Docker Compose (7 services) |

---

## Getting Started

### Prerequisites

- Docker CE and Docker Compose plugin (v2)
- An Anthropic API key

> **Important:** use Docker CE from the official Docker repository, not `docker.io` from Ubuntu's default packages. See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for install instructions.

### Setup

```bash
cp .env.example .env
nano .env          # set ANTHROPIC_API_KEY and CORS_ORIGIN
```

### Run

```bash
docker compose up --build -d
```

Wait ~30 seconds for Kafka to initialise, then open:

| Interface | URL |
|---|---|
| Upload | http://localhost |
| Dashboard | http://localhost/dashboard |
| Operator | http://localhost/operator |
| Transactions | http://localhost/transactions |

---

## Configuration

| Variable | Default | Description |
|---|---|---|
| `ANTHROPIC_API_KEY` | — | **Required.** Used for OCR and AI enrichment |
| `CORS_ORIGIN` | `http://localhost` | Allowed browser origin for the backend |
| `DISABLE_GENERATOR` | `true` | Set `false` to enable synthetic invoice flood (demo mode) |
| `INVOICE_RATE_SECONDS` | `3` | Seconds between generated invoices (generator only) |
| `UNREADABLE_RATE` | `0.20` | Fraction of generated invoices routed through Claude (generator only) |
| `VITE_API_URL` | `/api` | Frontend API base URL (build-time) |
| `VITE_WS_URL` | `` | WebSocket base URL (defaults to same host) |

---

## Project Structure

```
.
├── docker-compose.yml
├── .env.example
├── producer/
│   ├── main.py                    # asyncio.gather() — all 6 workers
│   ├── workers/
│   │   ├── generator.py           # synthetic invoice emitter (optional)
│   │   ├── parser.py              # regex field extraction
│   │   ├── enricher.py            # Claude AI extraction
│   │   ├── validator.py           # rule-based validation
│   │   ├── matcher.py             # fuzzy transaction matching (reads Redis)
│   │   └── router.py              # decision engine
│   └── shared/
│       ├── models.py              # InvoiceEnvelope + all sub-models
│       ├── mock_data.py           # synthetic invoice templates
│       └── mock_transactions.py   # fallback transaction list (unused at runtime)
├── backend/
│   ├── server.js
│   ├── consumer.js
│   ├── redis.js
│   ├── kafka-producer.js
│   └── routes/
│       ├── upload.js              # OCR + confirm endpoints
│       ├── invoices.js
│       ├── stats.js
│       └── transactions.js        # live ledger CRUD
└── frontend/
    ├── src/
    │   ├── views/
    │   │   ├── Upload.vue         # landing page — OCR, field edit, submit
    │   │   ├── Dashboard.vue      # KPI cards, charts, invoice table
    │   │   ├── Operator.vue       # operator workbench
    │   │   └── Transactions.vue   # transaction ledger management
    │   ├── components/
    │   ├── stores/
    │   └── composables/
    ├── nginx.conf
    └── Dockerfile
```

---

## Deployment

For a full step-by-step guide to deploying on a VPS see **[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)**.

---

## Resource Footprint

Designed to run on a modest VPS (2 vCPU / 4 GB RAM):

| Service | Peak RAM |
|---|---|
| Zookeeper | ~256 MB |
| Kafka | ~512 MB |
| Redis | ~128 MB |
| Producer | ~150 MB |
| Backend | ~80 MB |
| Frontend (Nginx) | ~20 MB |
| **Total** | **~1.15 GB** |

---

## API Cost Estimate

Using `claude-haiku-4-5-20251001` for OCR and field extraction:

| Volume | Estimated monthly cost |
|---|---|
| 500 uploads | ~$1.50 |
| 2,000 uploads | ~$5.70 |
| 10,000 uploads | ~$28 |

Enabling the AI enricher on the generator (20% of synthetic invoices via Claude) adds ~$15–18/month per 2,000 auto-processed invoices.
