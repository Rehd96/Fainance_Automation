# Fainance Automation — Technical Architecture Specification

## 1. Executive Summary

This document describes the redesigned Fainance Automation system.
The application is split into two independent layers — a **Producer** and a **Consumer** —
communicating exclusively through Apache Kafka.
The system runs entirely on a single VPS (2 vCPU / 4 GB RAM / 128 GB SSD)
using Docker Compose for service orchestration.

---

## 2. High-Level Architecture

```
╔══════════════════════════════════════════════════════════════════════════════╗
║              VPS  —  2 vCPU · 4 GB RAM · 128 GB SSD                         ║
║                                                                              ║
║  ┌──────────────────────────────┐     ┌──────────────────────────────────┐  ║
║  │       PRODUCER  LAYER        │     │        CONSUMER  LAYER           │  ║
║  │         (Python)             │     │      (Node.js + Vue.js)          │  ║
║  │                              │     │                                  │  ║
║  │  ┌────────────────────────┐  │     │  ┌──────────────────────────┐   │  ║
║  │  │   Invoice Generator    │  │     │  │   Kafka Consumer         │   │  ║
║  │  │   (mock data factory)  │  │     │  │   (Node.js / kafkajs)    │   │  ║
║  │  └───────────┬────────────┘  │     │  └────────────┬─────────────┘   │  ║
║  │              │               │     │               │                  │  ║
║  │      ┌───────▼──────┐        │     │               ▼                  │  ║
║  │      │  Readable?   │        │     │  ┌──────────────────────────┐   │  ║
║  │      └──┬───────┬───┘        │     │  │   Redis                  │   │  ║
║  │      YES│    NO │            │     │  │   · Invoice state store  │   │  ║
║  │         │       │            │     │  │   · Pub/Sub channel      │   │  ║
║  │  ┌──────▼──┐ ┌──▼─────────┐ │     │  │   · Real-time counters   │   │  ║
║  │  │ Parser  │ │ AI Enricher│ │     │  └────────────┬─────────────┘   │  ║
║  │  │(Python) │ │(Claude API)│ │     │               │                  │  ║
║  │  └──────┬──┘ └──────┬─────┘ │     │               ▼                  │  ║
║  │         └─────┬─────┘       │     │  ┌──────────────────────────┐   │  ║
║  │               │             │     │  │   Express + Socket.io    │   │  ║
║  │               ▼             │     │  │   REST API + WS server   │   │  ║
║  │  ┌────────────────────────┐ │     │  └────────────┬─────────────┘   │  ║
║  │  │   Kafka Producer       │ │     │               │  WebSocket       │  ║
║  │  │   (kafka-python)       │ │     │               ▼                  │  ║
║  │  └────────────────────────┘ │     │  ┌──────────────────────────┐   │  ║
║  └──────────────┬───────────────┘     │  │   Vue.js  SPA            │   │  ║
║                 │                     │  │   (Nginx static serve)   │   │  ║
║                 ▼                     │  └──────────────────────────┘   │  ║
║  ┌──────────────────────────────────┐ └──────────────────────────────────┘  ║
║  │              KAFKA               │                                        ║
║  │   ┌────────────────────────────┐ │         ┌──────────────────────────┐  ║
║  │   │  invoices.raw              │ │         │   Zookeeper              │  ║
║  │   │  invoices.parsed           │◄──────────│   (Kafka coordinator)    │  ║
║  │   │  invoices.ai_enriched      │ │         └──────────────────────────┘  ║
║  │   │  invoices.validated        │ │                                        ║
║  │   │  invoices.matched          │ │                                        ║
║  │   │  invoices.decisions        │ │                                        ║
║  │   └────────────────────────────┘ │                                        ║
║  └──────────────────────────────────┘                                        ║
╚══════════════════════════════════════════════════════════════════════════════╝
```

---

## 3. Component Catalogue

### 3.1 Producer Layer

#### Invoice Generator (`producer/generator.py`)
- Generates a configurable stream of fake invoices at a defined rate (default: 1 invoice every 3 seconds)
- Each invoice is either **readable** (clean structured text, ~80% of cases) or
  **unreadable** (garbled / missing fields, ~20% of cases)
- Assigns a unique `invoice_id`, `actor_type`, `supplier`, `amount`, `currency`, and `created_at`
- Pushes raw invoice objects to `invoices.raw` Kafka topic

#### Invoice Parser (`producer/parser.py`)
- Consumes from `invoices.raw`
- Applies regex + rule-based field extraction (no API cost)
- If extraction succeeds with confidence > 0.85 → produces to `invoices.parsed`
- If extraction fails → routes to `invoices.ai_enriched` queue for the AI Enricher

#### AI Enricher (`producer/enricher.py`)
- Consumes only unreadable invoices
- Calls `claude-opus-4-6` with adaptive thinking + structured JSON output
- Extracts what it can and adds an `ai_processed: true` flag and `confidence_score`
- Produces enriched payload to `invoices.ai_enriched`

#### Validation Worker (`producer/validator_worker.py`)
- Consumes from both `invoices.parsed` and `invoices.ai_enriched`
- Applies the rule-based validator (VAT format, date checks, amount checks)
- Produces to `invoices.validated` with `validation_result` embedded

#### Matching Worker (`producer/matcher_worker.py`)
- Consumes from `invoices.validated`
- Runs fuzzy transaction matching against a mock transaction store
- Produces to `invoices.matched` with `match_result` embedded

#### Decision Worker (`producer/router_worker.py`)
- Consumes from `invoices.matched`
- Applies routing logic (APPROVE / REJECT / ESCALATE)
- Produces final decision to `invoices.decisions`

---

### 3.2 Message Broker (Kafka + Zookeeper)

Single-broker Kafka instance, sufficient for demo scale.

| Topic | Partitions | Retention | Description |
|-------|-----------|-----------|-------------|
| `invoices.raw` | 3 | 24h | Raw invoice as submitted by actor |
| `invoices.parsed` | 3 | 24h | Structurally parsed, human-readable invoices |
| `invoices.ai_enriched` | 2 | 24h | AI-processed unreadable invoices |
| `invoices.validated` | 3 | 24h | Validated invoices with error list |
| `invoices.matched` | 3 | 24h | Invoices with transaction match result |
| `invoices.decisions` | 3 | 7d | Final routing decisions |

#### Kafka Message Schema (all topics share this envelope)

```json
{
  "invoice_id":       "INV-2024-A3F9",
  "schema_version":   "1.0",
  "topic_stage":      "raw | parsed | ai_enriched | validated | matched | decided",
  "created_at":       "2024-04-06T10:30:00Z",
  "processed_at":     "2024-04-06T10:30:01Z",
  "actor_type":       "PARTNER | TO_TEAM | COORDINATOR | FINANCE",
  "ai_processed":     false,
  "confidence_score": 0.97,
  "payload": {
    "supplier_name":  "Hotel Adriatic Split",
    "supplier_vat":   "HR12345678901",
    "invoice_date":   "2024-04-03",
    "due_date":       "2024-05-03",
    "amount":         1250.00,
    "currency":       "EUR",
    "invoice_number": "2024-ADR-0421",
    "line_items":     []
  },
  "validation_result": {
    "is_valid":  true,
    "errors":    [],
    "warnings":  []
  },
  "match_result": {
    "matched":          true,
    "transaction_id":   "TXN-001",
    "discrepancy":      0.00,
    "confidence":       1.00
  },
  "decision": {
    "status":            "approved | rejected | escalated",
    "escalation_reason": null,
    "feedback":          null
  }
}
```

---

### 3.3 Consumer Layer

#### Kafka Consumer (`backend/consumer.js`)
- Connects to Kafka using `kafkajs`
- Subscribes to `invoices.decisions` (primary) and `invoices.validated` (for real-time pipeline view)
- On each message:
  1. Writes full invoice state to Redis hash (`invoice:{id}`)
  2. Increments Redis counters (`stats:approved`, `stats:rejected`, `stats:escalated`)
  3. Publishes to Redis Pub/Sub channel `invoice-updates` for Socket.io broadcast
  4. Appends to Redis sorted set `invoices:recent` (score = timestamp, for paginated list)

#### Redis Data Layout

```
invoice:{id}          → Hash    — full invoice JSON state
invoices:recent       → ZSet    — invoice_id sorted by created_at (latest first)
stats:total           → Counter
stats:approved        → Counter
stats:rejected        → Counter
stats:escalated       → Counter
stats:ai_processed    → Counter
stats:stp_rate        → Float   — recomputed on each write
invoice-updates       → Pub/Sub channel
```

#### Express API + Socket.io (`backend/server.js`)

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/stats` | Live KPI counters from Redis |
| GET | `/api/invoices` | Paginated invoice list (most recent first) |
| GET | `/api/invoices/:id` | Full detail for one invoice |
| GET | `/api/invoices?status=rejected` | Filter by status |
| GET | `/api/invoices?actor=PARTNER` | Filter by actor type |
| GET | `/api/health` | Service health check |
| WS | `socket.io` | Pushes `invoice:new` and `stats:update` events |

#### Vue.js Frontend (`frontend/`)

Two views, unified SPA with role-based routing:

**View 1 — General Dashboard** (`/dashboard`)
- KPI cards: STP rate, rejection rate, escalation rate, avg processing time
- Live donut chart: decision distribution (approved / rejected / escalated)
- Area chart: invoice volume over time (last 60 minutes, 1-min buckets)
- Recent invoices table (last 20, auto-updating via WebSocket)
- Status badge pulses green/amber/red on new arrivals

**View 2 — Operator Workbench** (`/operator`)
- Split-pane layout: invoice queue (left) + detail panel (right)
- Live feed of invoices as they arrive, grouped by stage (raw → parsed → validated → decided)
- Per-invoice timeline showing each Kafka stage and timestamp
- Inline action buttons: Approve / Reject / Escalate (for manual override)
- AI-processed invoices flagged with a distinct badge and confidence score
- Filter/search bar by supplier, actor, amount range, date
- Escalation queue: dedicated panel showing all escalated invoices pending Finance review

---

## 4. Data Flow — Step by Step

```
 t=0s   Invoice Generator emits fake invoice
        │
        ▼
 t=0s   → Kafka: invoices.raw
        │
        ▼
 t=0s   Parser reads invoice
        │
        ├── readable (80%) ──────────────────────────────────────────┐
        │                                                              │
        └── unreadable (20%) → AI Enricher (Claude API, ~1-2s) ──────┤
                                                                       │
                                                                       ▼
 t=1s   → Kafka: invoices.parsed  OR  invoices.ai_enriched
        │
        ▼
 t=1s   Validation Worker checks formal rules
        │
        ▼
 t=1s   → Kafka: invoices.validated
        │
        ▼
 t=1s   Matching Worker searches transaction store
        │
        ▼
 t=1s   → Kafka: invoices.matched
        │
        ▼
 t=1s   Decision Worker applies routing logic
        │
        ▼
 t=1s   → Kafka: invoices.decisions
        │
        ▼
 t=1s   Node.js Consumer reads decision
        │
        ├── Redis: store full state
        ├── Redis: update counters
        └── Redis Pub/Sub → Socket.io → Vue.js browser
                                              │
                                              ▼
 t=1s   Dashboard updates in real time (no page refresh)
```

Total end-to-end latency:
- Readable invoice: **~200–500ms**
- Unreadable invoice (Claude API): **~1,500–3,000ms**

---

## 5. Resource Requirements

### 5.1 Services (Docker containers)

| # | Service | Image | vCPU | RAM | Disk |
|---|---------|-------|------|-----|------|
| 1 | Zookeeper | `confluentinc/cp-zookeeper:7.5` | 0.2 | 300 MB | 1 GB |
| 2 | Kafka | `confluentinc/cp-kafka:7.5` | 0.4 | 700 MB | 10 GB |
| 3 | Redis | `redis:7-alpine` | 0.1 | 128 MB | 1 GB |
| 4 | Python Producer | custom | 0.3 | 256 MB | — |
| 5 | Python AI Enricher | custom | 0.2 | 200 MB | — |
| 6 | Node.js Backend | custom | 0.3 | 256 MB | — |
| 7 | Nginx + Vue.js | `nginx:alpine` + static build | 0.1 | 64 MB | 200 MB |
| | **OS + Docker overhead** | | 0.4 | 600 MB | 15 GB |
| | **TOTAL** | | **2.0 vCPU** | **2.5 GB** | **27.2 GB** |

**Headroom:** 1.5 GB RAM free · 100 GB SSD free · fits comfortably on a 4 GB / 128 GB VPS.

### 5.2 Network ports

| Port | Service | Exposed |
|------|---------|---------|
| 9092 | Kafka broker | Internal only |
| 2181 | Zookeeper | Internal only |
| 6379 | Redis | Internal only |
| 3000 | Node.js API | Public (behind Nginx) |
| 80 / 443 | Nginx reverse proxy | Public |

### 5.3 External API calls

| Service | Calls/min (steady state) | Calls/min (peak) |
|---------|--------------------------|-----------------|
| Claude API (AI Enricher) | ~4 (20% of 20 invoices/min) | ~10 |

At $5.00 / 1M input tokens, 8 hours of demo = ~1,920 AI calls × ~500 tokens avg = ~960K tokens ≈ **$0.005** per demo run.

---

## 6. Technology Stack

### Producer
| Concern | Technology |
|---------|-----------|
| Language | Python 3.11 |
| Kafka client | `kafka-python` |
| AI extraction | `anthropic` SDK (`claude-opus-4-6`) |
| Data validation | `pydantic` |
| Scheduling | `asyncio` + `aiokafka` |

### Consumer
| Concern | Technology |
|---------|-----------|
| API server | Node.js 20 + Express 4 |
| WebSocket | Socket.io 4 |
| Kafka client | `kafkajs` |
| Redis client | `ioredis` |
| Frontend | Vue.js 3 + Vite |
| UI components | PrimeVue 4 (or Vuetify 3) |
| Charts | Chart.js + vue-chartjs |
| Real-time state | Pinia store + Socket.io client |
| Styling | Tailwind CSS |

### Infrastructure
| Concern | Technology |
|---------|-----------|
| Containerisation | Docker + Docker Compose |
| Reverse proxy | Nginx |
| Message broker | Apache Kafka 3.5 (single broker) |
| Cache / state | Redis 7 |
| TLS termination | Certbot / Let's Encrypt |

---

## 7. Frontend Wireframes

### View 1 — General Dashboard (`/dashboard`)

```
┌─────────────────────────────────────────────────────────────────────┐
│  ⬡ Fainance Automation          [Dashboard] [Operator]    ● Live   │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐ ┌───────────┐  │
│  │  STP Rate    │ │  Processed   │ │  Escalated   │ │ Avg. Time │  │
│  │   68.5%  ▲  │ │  1,247  ▲   │ │   11.2%  ▼  │ │  1.3s  ▼  │  │
│  │  target >60% │ │  today       │ │  target <15% │ │           │  │
│  └──────────────┘ └──────────────┘ └──────────────┘ └───────────┘  │
│                                                                      │
│  ┌──────────────────────────────┐ ┌───────────────────────────────┐ │
│  │  Invoice Volume (60 min)     │ │  Decision Distribution        │ │
│  │                              │ │                               │ │
│  │  ▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄  │ │        ╭───╮                 │ │
│  │  ▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀  │ │      ╭─┤   ├─╮               │ │
│  │  00:00            01:00      │ │  ● Approved  68.5%            │ │
│  └──────────────────────────────┘ │  ● Rejected  20.3%            │ │
│                                   │  ● Escalated 11.2%            │ │
│                                   └───────────────────────────────┘ │
│                                                                      │
│  Recent Invoices                                          [View all] │
│  ┌────────────┬──────────────────┬──────────┬────────┬────────────┐ │
│  │ ID         │ Supplier         │ Amount   │ Actor  │ Status     │ │
│  ├────────────┼──────────────────┼──────────┼────────┼────────────┤ │
│  │ INV-A3F9   │ Hotel Adriatic   │ €1,250   │ PARTNER│ ✓ Approved │ │
│  │ INV-B7C2   │ Alpine Transport │ €4,800   │ PARTNER│ ↑ Escalated│ │
│  │ INV-D1E8   │ Roma Cucina SRL  │ €320     │ COORD  │ ✓ Approved │ │
│  │ INV-F5G3   │ Ski Chalet SA    │ €8,500   │ PARTNER│ ✗ Rejected │ │
│  └────────────┴──────────────────┴──────────┴────────┴────────────┘ │
└─────────────────────────────────────────────────────────────────────┘
```

### View 2 — Operator Workbench (`/operator`)

```
┌─────────────────────────────────────────────────────────────────────┐
│  ⬡ Fainance Automation          [Dashboard] [Operator]    ● Live   │
├──────────────────────────┬──────────────────────────────────────────┤
│  INVOICE QUEUE           │  INVOICE DETAIL                          │
│  [All] [Pending] [Escal] │                                          │
│  ─────────────────────── │  INV-B7C2  ·  Alpine Transport GmbH      │
│  ● INV-A3F9  ✓ approved  │  ─────────────────────────────────────── │
│    Hotel Adriatic  €1250 │  Pipeline stages:                        │
│    0.3s ago              │  ✓ raw         10:31:00.012              │
│  ─────────────────────── │  ✓ parsed      10:31:00.089              │
│  ▶ INV-B7C2  ↑ escalated │  ✓ validated   10:31:00.201              │
│    Alpine Trans.  €4800  │  ✓ matched     10:31:00.388              │
│    1.1s ago         [!]  │  ✓ decided     10:31:00.412              │
│  ─────────────────────── │                                          │
│  ● INV-C9H1  ✗ rejected  │  Supplier:   Alpine Transport GmbH       │
│    Ski Chalet     €8500  │  VAT:        DE123456789                  │
│    2.4s ago              │  Amount:     EUR 4,800.00                 │
│  ─────────────────────── │  Invoice date: 2024-04-01                 │
│  ● INV-D1E8  ✓ approved  │  Matched tx: TXN-002  (conf: 94%)        │
│    Roma Cucina    €320   │  Discrepancy: €0.00                       │
│    3.8s ago              │                                          │
│  ─────────────────────── │  Decision: ESCALATED                     │
│  ⟳ INV-E2K5  processing  │  Reason: above payment threshold         │
│    NYC Transfers  $890   │                                          │
│    just now       [AI]   │  ┌──────────┐ ┌──────────┐ ┌──────────┐ │
│                          │  │ ✓ Approve│ │ ✗ Reject │ │ ↑ Escalate│ │
│                          │  └──────────┘ └──────────┘ └──────────┘ │
└──────────────────────────┴──────────────────────────────────────────┘
```

---

## 8. Invoice Generation Strategy (Mock Data)

To maintain a consistent and realistic UI, the generator uses a weighted
distribution across scenarios:

| Scenario | Weight | Kafka path | Expected decision |
|----------|--------|-----------|------------------|
| Clean invoice + matching transaction | 45% | raw → parsed → validated → matched | APPROVED |
| Valid invoice + no transaction found | 12% | raw → parsed → validated → matched | ESCALATED |
| Invoice above €10,000 | 8% | raw → parsed → validated → matched | ESCALATED |
| Missing VAT or required fields | 15% | raw → parsed → validated | REJECTED |
| Line items don't sum to total | 10% | raw → parsed → validated | REJECTED |
| Unreadable invoice (AI path) | 10% | raw → ai_enriched → validated → matched | APPROVED or REJECTED |

Generator rate: **1 invoice every 3 seconds** (≈ 20/min).
This creates enough volume for the dashboard to feel live without exhausting
Claude API credits on unreadable invoices (~2/min → ~120 AI calls/hour).

---

## 9. Deployment Structure

```
fainance-automation/
├── docker-compose.yml
├── .env
│
├── producer/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── generator.py        ← emits fake invoices
│   ├── parser.py           ← rule-based extraction
│   ├── enricher.py         ← Claude API enrichment
│   ├── validator_worker.py ← validation rules
│   ├── matcher_worker.py   ← transaction matching
│   ├── router_worker.py    ← routing decisions
│   └── shared/
│       ├── models.py
│       ├── kafka_client.py
│       └── mock_transactions.py
│
├── backend/
│   ├── Dockerfile
│   ├── package.json
│   ├── server.js           ← Express + Socket.io
│   ├── consumer.js         ← kafkajs consumer
│   ├── redis.js            ← Redis client + helpers
│   └── routes/
│       ├── invoices.js
│       └── stats.js
│
└── frontend/
    ├── Dockerfile
    ├── nginx.conf
    ├── package.json
    ├── vite.config.js
    └── src/
        ├── main.js
        ├── App.vue
        ├── router/index.js
        ├── stores/
        │   ├── invoices.js   ← Pinia
        │   └── stats.js
        ├── composables/
        │   └── useSocket.js  ← Socket.io integration
        └── views/
            ├── Dashboard.vue
            └── Operator.vue
```

---

## 10. Open Questions / Assumptions Made

| Topic | Assumption |
|-------|-----------|
| Authentication | Not in scope for prototype. Single shared frontend with role switching. |
| Invoice input | Text-only in prototype. Real system would add PDF OCR (e.g. `pdfplumber`). |
| Transaction store | Static mock JSON file. Real system would query ERP via REST. |
| Kafka clustering | Single broker sufficient for ≤ 100 msg/s. Scale to 3 brokers for production. |
| TLS / HTTPS | Nginx + Certbot on the VPS. Kafka internal only, no TLS needed for prototype. |
| Data persistence | Redis persistence (`appendonly yes`). Kafka log retention 24h for most topics. |
| Invoice generation rate | 1/3s default. Configurable via `INVOICE_RATE_SECONDS` env var. |
