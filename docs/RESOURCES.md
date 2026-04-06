# Resource Sizing — Fainance Automation

## VPS Fit Analysis

Target machine: **2 vCPU · 4 GB RAM · 128 GB SSD**

### RAM Budget

| Service | Baseline | Peak | Notes |
|---------|----------|------|-------|
| Zookeeper | 200 MB | 300 MB | JVM minimum heap |
| Kafka broker | 512 MB | 700 MB | `-Xmx512m` JVM flag |
| Redis | 64 MB | 128 MB | ~50K invoice hashes at ~2KB each |
| Python Producer (all workers) | 180 MB | 256 MB | 5 workers in one container |
| Python AI Enricher | 120 MB | 200 MB | Idle most of the time |
| Node.js Backend | 180 MB | 256 MB | Express + kafkajs + ioredis |
| Nginx + Vue.js static | 32 MB | 64 MB | Static files, minimal |
| OS kernel + Docker daemon | 400 MB | 500 MB | Fixed overhead |
| **TOTAL** | **1,688 MB** | **2,404 MB** | |
| **Available** | **4,096 MB** | **4,096 MB** | |
| **Headroom** | **2,408 MB** | **1,692 MB** | ✓ Comfortable |

### CPU Budget

| Service | Avg load | Peak load |
|---------|----------|-----------|
| Zookeeper | 1% | 3% |
| Kafka | 5% | 15% |
| Redis | 1% | 3% |
| Python workers | 8% | 20% |
| AI Enricher | 2% | 5% (API-bound) |
| Node.js | 5% | 15% |
| Nginx | 1% | 3% |
| **TOTAL** | **23%** | **64%** |
| **Available** | **200%** | **200%** |
| **Headroom** | **177%** | **136%** | ✓ Comfortable |

### Disk Budget

| Purpose | Size |
|---------|------|
| OS + Docker images | 12 GB |
| Kafka log segments (24h retention) | 8 GB |
| Redis AOF persistence | 1 GB |
| Application code | 1 GB |
| Nginx logs | 500 MB |
| **TOTAL** | **22.5 GB** |
| **Available** | **128 GB** |
| **Headroom** | **105.5 GB** | ✓ Comfortable |

---

## Service Count

**7 Docker containers, 1 Docker network, 1 Docker Compose file.**

```
┌──────────────────────────────────────────┐
│  docker-compose services                 │
│                                          │
│  1. zookeeper                            │
│  2. kafka                                │
│  3. redis                                │
│  4. producer     (Python workers)        │
│  5. enricher     (Python + Claude API)   │
│  6. backend      (Node.js)               │
│  7. frontend     (Nginx + Vue.js build)  │
└──────────────────────────────────────────┘
```

---

## External Dependencies

| Dependency | Required | Cost |
|------------|----------|------|
| Anthropic API key | Yes (AI Enricher) | ~$0.01/demo run |
| Domain name + DNS | Recommended | ~$10/year |
| TLS certificate | Let's Encrypt | Free |

---

## Scaling Limits on This VPS

| Metric | Current design | Limit before scaling |
|--------|---------------|---------------------|
| Invoices/min | 20 | ~200 (CPU bound) |
| Concurrent WS connections | N/A | ~500 (Node.js single thread) |
| Redis keys | ~50K | ~2M (within 128MB) |
| Kafka throughput | 20 msg/s | ~5,000 msg/s (single broker) |

For production scale (2,000 invoices/month real):
- Peak is ~8 invoices/hour in off-peak → this VPS handles it with <5% utilization
- The current design has ~10× headroom over real CompanyABC volume
