# VPS Deployment Guide

Step-by-step instructions to deploy Fainance Automation on a fresh Linux VPS.

**Minimum specs:** 2 vCPU · 4 GB RAM · 20 GB SSD  
**Tested OS:** Ubuntu 22.04 / 24.04 LTS

---

## 1. Connect to the VPS

```bash
ssh root@<your-vps-ip>
```

---

## 2. Install Docker CE

Add the official Docker repository and install:

```bash
apt-get update
apt-get install -y ca-certificates curl gnupg

install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | gpg --dearmor -o /etc/apt/keyrings/docker.gpg
chmod a+r /etc/apt/keyrings/docker.gpg

echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] \
  https://download.docker.com/linux/ubuntu $(lsb_release -cs) stable" \
  > /etc/apt/sources.list.d/docker.list

apt-get update
apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin

systemctl enable docker
systemctl start docker.socket
systemctl start docker
```

Verify:

```bash
docker compose version   # should show v2.x
```

---

## 3. Clone the repository

```bash
apt-get install -y git

git clone https://github.com/Rehd96/Fainance_Automation.git /opt/fainance
cd /opt/fainance
```

---

## 4. Configure environment

```bash
cp .env.example .env
nano .env
```

Set these values:

```env
# Required
ANTHROPIC_API_KEY=sk-ant-...

# Set this to your VPS public IP or domain
CORS_ORIGIN=http://<your-vps-ip>
VITE_API_URL=/api
VITE_WS_URL=

# Generator off by default (only real uploads processed)
DISABLE_GENERATOR=true
```

Save with `Ctrl+O` → `Enter` → `Ctrl+X`.

---

## 5. Open firewall port

```bash
ufw allow 80/tcp
ufw allow 22/tcp   # keep SSH open
ufw enable
```

---

## 6. Build and start

```bash
cd /opt/fainance
docker compose up --build -d
```

The first build takes 3–5 minutes. Watch the startup:

```bash
docker compose logs -f
```

Wait until you see all services healthy:

```
✔ Container fainance_automation-zookeeper-1  Healthy
✔ Container fainance_automation-redis-1      Healthy
✔ Container fainance_automation-kafka-1      Healthy
✔ Container fainance_automation-kafka-setup-1 Exited
✔ Container fainance_automation-producer-1   Running
✔ Container fainance_automation-backend-1    Running
✔ Container fainance_automation-frontend-1   Running
```

---

## 7. Access the application

Open a browser and go to:

| View | URL |
|---|---|
| Upload (landing page) | `http://<your-vps-ip>` |
| Dashboard | `http://<your-vps-ip>/dashboard` |
| Operator Workbench | `http://<your-vps-ip>/operator` |
| Transaction Ledger | `http://<your-vps-ip>/transactions` |

---

## 8. Verify everything works

```bash
# Check all containers are up
docker compose ps

# Check backend health
curl http://localhost/api/health

# Tail live logs
docker compose logs -f backend producer
```

---

## Useful commands

```bash
# Stop everything
docker compose down

# Restart a single service
docker compose restart backend

# View logs for a specific service
docker compose logs -f producer

# Rebuild after a code change
docker compose up --build -d

# Enable fake invoice generator (for demos)
# Edit .env: DISABLE_GENERATOR=false
docker compose up -d --force-recreate producer
```

---

## Updating the application

```bash
cd /opt/fainance
git pull
docker compose up --build -d
```

---

## Persistent data

All data survives container restarts via Docker volumes:

| Volume | Contents |
|---|---|
| `redis_data` | Invoice state, stats, transaction ledger |
| `uploads_data` | Uploaded invoice images |
| `kafka_data` | Kafka message log |
| `zookeeper_data` | Zookeeper metadata |

To fully reset (wipe all data):

```bash
docker compose down -v
docker compose up -d
```

---

## Optional: run with a domain name (HTTPS)

If you have a domain pointing to the VPS, use Nginx + Certbot on the host:

```bash
apt-get install -y nginx certbot python3-certbot-nginx

# Change docker-compose.yml frontend ports to 127.0.0.1:8080:80
# so Nginx on the host proxies to it

certbot --nginx -d yourdomain.com
```

Or use [Caddy](https://caddyserver.com) as a simpler alternative — it handles HTTPS automatically.

---

## Subpath deployment (e.g. `/fai` alongside other apps)

Use this when you already host other applications on the same domain and want Fainance Automation reachable at `https://yourdomain.com/fai`.

### 1. Configure `.env`

```env
# Tell the frontend build its base path
VITE_BASE=/fai/
VITE_API_URL=/fai/api
VITE_WS_PATH=/fai/socket.io/
VITE_WS_URL=

# Bind to localhost only — host Nginx will proxy
FRONTEND_BIND=127.0.0.1
FRONTEND_PORT=8081
BACKEND_BIND=127.0.0.1
BACKEND_PORT=3001

# Set CORS to the actual origin
CORS_ORIGIN=https://yourdomain.com
```

### 2. Build and start

```bash
docker compose up --build -d
```

The frontend container now listens on `127.0.0.1:8081` and the backend on `127.0.0.1:3001`.

### 3. Add Nginx location blocks to your existing host config

Find the `server` block that handles your domain (in `/etc/nginx/sites-available/` or `/etc/nginx/conf.d/`), then add these **before** any `location /` catch-all:

```nginx
# ── Fainance Automation (/fai) ──────────────────────────────────

# Static frontend assets
location /fai/ {
    proxy_pass         http://127.0.0.1:8081/;
    proxy_http_version 1.1;
    proxy_set_header   Host              $host;
    proxy_set_header   X-Real-IP         $remote_addr;
    proxy_set_header   X-Forwarded-For   $proxy_add_x_forwarded_for;
    proxy_set_header   X-Forwarded-Proto $scheme;
}

# REST API  (strips /fai prefix before forwarding)
location /fai/api/ {
    proxy_pass         http://127.0.0.1:3001/api/;
    proxy_http_version 1.1;
    proxy_set_header   Host              $host;
    proxy_set_header   X-Real-IP         $remote_addr;
    proxy_set_header   X-Forwarded-For   $proxy_add_x_forwarded_for;
    proxy_set_header   X-Forwarded-Proto $scheme;
    client_max_body_size 15m;
}

# WebSocket (Socket.io)  —  strips /fai prefix
location /fai/socket.io/ {
    proxy_pass         http://127.0.0.1:3001/socket.io/;
    proxy_http_version 1.1;
    proxy_set_header   Upgrade           $http_upgrade;
    proxy_set_header   Connection        "upgrade";
    proxy_set_header   Host              $host;
    proxy_set_header   X-Real-IP         $remote_addr;
    proxy_read_timeout 86400;
}
```

### 4. Reload Nginx

```bash
nginx -t && systemctl reload nginx
```

### 5. Verify

```bash
# Frontend loads
curl -I https://yourdomain.com/fai/

# API responds
curl https://yourdomain.com/fai/api/health
```

Open `https://yourdomain.com/fai` in a browser — all four views (Upload, Dashboard, Operator, Transactions) should work.
