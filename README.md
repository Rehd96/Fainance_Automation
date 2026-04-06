# Fainance Automation

A real-time, event-driven invoice processing platform that automates the Accounts Payable cycle end-to-end. Invoices are ingested, parsed, validated, matched against payment transactions, and routed to a decision — all without human intervention for the majority of cases — while surfacing exceptions to operators via a live web interface.

---

## Overview

The system models a realistic AP pipeline where invoices arrive from multiple actor types (internal teams, external partners, coordinators, finance). Each invoice flows through a staged processing pipeline and receives one of three outcomes:

| Decision | Condition |
|---|---|
| **Approved** | Valid, matched transaction, amount within threshold, high confidence |
| **Rejected** | Formal validation errors — returned to sender with structured feedback |
| **Escalated** | Requires human review (high value, no transaction found, amount discrepancy, low match confidence) |

The platform targets a **Straight-Through Processing (STP) rate above 60%** and an **escalation rate below 15%**.

---

## Architecture

```
                         ┌──────────────────────────────────────────┐
                         │              Producer (Python)            │
                         │                                           │
                         │  Generator → Parser ──────────────────►  │
                         │                  └──► AI Enricher ──►    │  invoices.*
                         │  Validator → Matcher → Router             │ ───────────►  Kafka
                         └──────────────────────────────────────────┘
                                                                          │
                                                                          ▼
                         ┌──────────────────────────────────────────┐
                         │              Backend (Node.js)            │
                         │                                           │
                         │  Kafka Consumer → Redis State Store       │
                         │  REST API + Socket.io WebSocket push      │
                         └──────────────────────────────────────────┘
                                                                          │
                                                                          ▼
                         ┌──────────────────────────────────────────┐
                         │              Frontend (Vue.js)            │
                         │                                           │
                         │  Dashboard  ·  Operator Workbench         │
                         └──────────────────────────────────────────┘
```

### Processing pipeline — 6 Kafka topics

```
invoices.raw
    └─► invoices.parsed        (regex parser, readable invoices)
            └─► invoices.validated
    └─► invoices.ai_enriched   (Claude API, unreadable/low-confidence invoices)
            └─► invoices.validated
                    └─► invoices.matched
                            └─► invoices.decisions
```

Each stage reads from one topic and produces to the next, enriching a single `InvoiceEnvelope` message as it advances. Earlier fields are always preserved.

---

## Components

### Producer (`producer/`)

A single Python process running six async workers via `asyncio.gather()`.

| Worker | Responsibility |
|---|---|
| `generator.py` | Emits synthetic invoices at a configurable rate |
| `parser.py` | Extracts structured fields from readable invoice text using regex |
| `enricher.py` | Calls the Claude API (`claude-opus-4-6`) for unreadable or low-confidence invoices |
| `validator.py` | Rule-based checks: required fields, VAT format by country, date logic, line-item sum |
| `matcher.py` | Fuzzy-matches each invoice against a payment transaction ledger |
| `router.py` | Issues the final APPROVED / REJECTED / ESCALATED decision with structured feedback |

**Matching logic** combines amount proximity (±5% tolerance, 65% weight) with supplier name similarity (Jaccard word-set, 35% weight) within a ±14-day date window.

**Routing thresholds:**
- Auto-approval cap: €10,000
- Discrepancy escalation: > €50
- Low confidence escalation: < 75%

### Backend (`backend/`)

Node.js service (KafkaJS + Socket.io + Redis).

- Consumes `invoices.decisions` and `invoices.validated` from Kafka
- Persists invoice state in Redis (sorted set capped at 500 entries, LRU eviction)
- Tracks aggregate counters (total, approved, rejected, escalated) in Redis hashes
- Pushes `invoice:new`, `invoice:stage`, and `stats:update` events over WebSocket
- Exposes a REST API at `/api/invoices` and `/api/stats`

### Frontend (`frontend/`)

Vue 3 SPA (Pinia, Vue Router, Tailwind CSS, Chart.js), served by Nginx.

**Dashboard** (`/`)
- KPI cards: STP rate, total processed, escalation rate, rejected count
- Line chart: invoice volume over the last 60 minutes (per-minute buckets)
- Doughnut chart: decision distribution (approved / rejected / escalated)
- Live-updating invoice table with detail modal

**Operator Workbench** (`/operator`)
- Split-pane layout: scrollable invoice queue (left) + detail panel (right)
- Search by invoice ID or supplier name; filter by decision status
- Detail panel: pipeline timeline, extracted invoice fields, line items, validation errors/warnings, transaction match result, structured feedback
- Manual override actions for escalated invoices (Approve / Reject / Re-escalate)

---

## Tech Stack

| Layer | Technology |
|---|---|
| Message broker | Apache Kafka (Confluent 7.5, 6 topics) |
| State store | Redis 7 (sorted set + hash counters, 128 MB cap) |
| Producer | Python 3.11, aiokafka, Pydantic v2, Anthropic SDK |
| AI extraction | Claude `claude-opus-4-6` with adaptive thinking + JSON structured output |
| Backend | Node.js 20, KafkaJS, Socket.io, ioredis |
| Frontend | Vue 3, Pinia, Vue Router, Tailwind CSS, Chart.js |
| Serving | Nginx (SPA routing, API proxy, WebSocket upgrade) |
| Orchestration | Docker Compose (7 services) |

---

## Getting Started

### Prerequisites

- Docker and Docker Compose
- An Anthropic API key (used for unreadable invoice extraction)

### Setup

```bash
cp .env.example .env
```

Edit `.env` and set your API key:

```
ANTHROPIC_API_KEY=sk-ant-...
```

### Run

```bash
docker-compose up --build
```

The stack takes ~30 seconds to initialise (Kafka broker health checks, topic creation). Once ready:

| Interface | URL |
|---|---|
| Dashboard | http://localhost |
| Operator Workbench | http://localhost/operator |

### Configuration

All tuneable parameters are in `.env`:

| Variable | Default | Description |
|---|---|---|
| `INVOICE_RATE_SECONDS` | `3` | Seconds between generated invoices |
| `UNREADABLE_RATE` | `0.20` | Fraction routed through the AI extraction path |
| `CORS_ORIGIN` | `http://localhost` | Allowed origin for the backend |
| `VITE_API_URL` | `/api` | Frontend API base URL (build-time) |
| `VITE_WS_URL` | `` | WebSocket base URL (defaults to same host) |

---

## Project Structure

```
.
├── docker-compose.yml
├── .env.example
├── producer/
│   ├── main.py                  # asyncio.gather() entrypoint
│   ├── workers/
│   │   ├── generator.py
│   │   ├── parser.py
│   │   ├── enricher.py
│   │   ├── validator.py
│   │   ├── matcher.py
│   │   └── router.py
│   └── shared/
│       ├── models.py            # InvoiceEnvelope + all sub-models
│       ├── mock_data.py         # Synthetic invoice templates
│       └── mock_transactions.py # Payment transaction ledger
├── backend/
│   ├── server.js
│   ├── consumer.js
│   ├── redis.js
│   └── routes/
│       ├── invoices.js
│       └── stats.js
└── frontend/
    ├── src/
    │   ├── views/
    │   │   ├── Dashboard.vue
    │   │   └── Operator.vue
    │   ├── components/
    │   ├── stores/
    │   └── composables/
    ├── nginx.conf
    └── Dockerfile
```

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
