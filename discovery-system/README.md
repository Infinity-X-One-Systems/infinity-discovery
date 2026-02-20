# Infinity Discovery — Universal Discovery System

An AI-powered, multi-agent platform that performs deep-web discovery, semantic analysis, trend detection, Monte Carlo simulation, and auto-generates intelligence reports on any subject.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     discovery-net (bridge)                      │
│                                                                 │
│  ┌──────────────┐    ┌──────────────────┐    ┌──────────────┐  │
│  │   Frontend   │    │       API        │    │  Discovery   │  │
│  │  (Next.js)   │───▶│  (Node/Playwright│◀───│  (Python AI) │  │
│  │   :3001      │    │    :3000)        │    │   :8000      │  │
│  └──────────────┘    └──────────────────┘    └──────┬───────┘  │
│                                │                     │          │
│                         ┌──────▼──────┐      ┌──────▼──────┐  │
│                         │    Redis    │      │  PostgreSQL │  │
│                         │  :6379      │      │   :5432     │  │
│                         └─────────────┘      └─────────────┘  │
│                                                     │          │
│                                             ┌───────▼──────┐  │
│                                             │    Qdrant    │  │
│                                             │  (vectors)   │  │
│                                             │   :6333      │  │
│                                             └──────────────┘  │
│                                                                 │
│  ┌──────────────┐    ┌──────────────────┐                      │
│  │   Grafana    │◀───│   Prometheus     │                      │
│  │   :3002      │    │     :9090        │                      │
│  └──────────────┘    └──────────────────┘                      │
└─────────────────────────────────────────────────────────────────┘
```

### Components

| Service      | Image / Stack         | Port | Purpose                                     |
|--------------|-----------------------|------|---------------------------------------------|
| `api`        | Node.js + Playwright  | 3000 | Headless browser REST API; page rendering, screenshots, crawl |
| `discovery`  | Python 3.11           | 8000 | 10-stage AI discovery pipeline              |
| `frontend`   | Next.js 14            | 3001 | Discovery portal UI                         |
| `postgres`   | postgres:15-alpine    | 5432 | Persistent relational storage               |
| `redis`      | redis:7-alpine        | 6379 | Job queue broker + ephemeral cache          |
| `qdrant`     | qdrant/qdrant         | 6333 | Vector similarity search                    |
| `prometheus` | prom/prometheus       | 9090 | Metrics scraping & storage                  |
| `grafana`    | grafana/grafana       | 3002 | Dashboards & alerting                       |

---

## Quick Start

### Prerequisites

- Docker ≥ 24 and Docker Compose v2
- 8 GB RAM recommended

### 1. Clone and configure

```bash
git clone https://github.com/your-org/infinity-discovery.git
cd infinity-discovery/discovery-system
cp .env.example .env
# Edit .env — at minimum set OPENAI_API_KEY or ANTHROPIC_API_KEY
```

### 2. Start the stack

```bash
docker compose up -d
```

### 3. Verify

```bash
docker compose ps          # all services should be "healthy"
curl http://localhost:3000/health
curl http://localhost:8000/health
```

### 4. Open the portal

- Discovery Portal: http://localhost:3001
- Grafana:          http://localhost:3002  (admin / value of `GRAFANA_ADMIN_PASSWORD`)
- Prometheus:       http://localhost:9090
- Qdrant UI:        http://localhost:6333/dashboard

### 5. Stop

```bash
docker compose down          # keep volumes
docker compose down -v       # also destroy volumes
```

---

## API Documentation

Base URL: `http://localhost:3000`

All discovery endpoints live under `/api/v1`.

### Health

```
GET /health
```

**Response 200**
```json
{
  "status": "ok",
  "service": "shadow-headless-api",
  "version": "1.0.0",
  "uptime": 42.1,
  "timestamp": "2024-02-20T10:00:00.000Z",
  "browserPool": { "total": 3, "available": 2, "inUse": 1 }
}
```

---

### Render

Executes JavaScript and returns final rendered HTML.

```
POST /api/v1/render
Content-Type: application/json
```

**Request**
```json
{
  "url": "https://example.com",
  "options": {
    "waitUntil": "networkidle",
    "timeout": 30000
  }
}
```

**Response 200**
```json
{
  "requestId": "uuid",
  "url": "https://example.com",
  "html": "<!DOCTYPE html>…",
  "status": 200,
  "durationMs": 1234
}
```

---

### Screenshot

Captures a PNG screenshot of a page.

```
POST /api/v1/screenshot
Content-Type: application/json
```

**Request**
```json
{
  "url": "https://example.com",
  "options": {
    "fullPage": true,
    "viewport": { "width": 1280, "height": 720 }
  }
}
```

**Response 200** — `image/png` binary

---

### PDF

Generates a PDF of a page.

```
POST /api/v1/pdf
Content-Type: application/json
```

**Request**
```json
{
  "url": "https://example.com",
  "options": { "format": "A4" }
}
```

**Response 200** — `application/pdf` binary

---

### Snapshot

Returns a structured DOM snapshot (accessibility tree + metadata).

```
POST /api/v1/snapshot
Content-Type: application/json
```

**Request**
```json
{ "url": "https://example.com" }
```

**Response 200**
```json
{
  "requestId": "uuid",
  "url": "https://example.com",
  "title": "Example Domain",
  "snapshot": { … }
}
```

---

### Search

Executes a search query via a headless browser.

```
POST /api/v1/search
Content-Type: application/json
```

**Request**
```json
{
  "query": "Elon Musk AI ventures 2024",
  "engine": "google",
  "maxResults": 10
}
```

**Response 200**
```json
{
  "query": "Elon Musk AI ventures 2024",
  "results": [
    { "title": "…", "url": "https://…", "snippet": "…" }
  ]
}
```

---

### Crawl

Crawls a list of URLs and returns extracted text content.

```
POST /api/v1/crawl
Content-Type: application/json
```

**Request**
```json
{
  "urls": ["https://example.com/article1", "https://example.com/article2"],
  "options": { "timeout": 20000 }
}
```

**Response 200**
```json
{
  "crawled": [
    { "url": "https://…", "title": "…", "text": "…", "status": 200 }
  ]
}
```

---

### Extract

Extracts structured data (entities, links, metadata) from a URL.

```
POST /api/v1/extract
Content-Type: application/json
```

**Request**
```json
{
  "url": "https://example.com",
  "selectors": { "title": "h1", "body": "article" }
}
```

**Response 200**
```json
{
  "url": "https://example.com",
  "extracted": { "title": "…", "body": "…" },
  "links": ["https://…"],
  "metadata": { "description": "…" }
}
```

---

### Retrieve

Retrieves a page respecting robots.txt and rate limits.

```
POST /api/v1/retrieve
Content-Type: application/json
```

**Request**
```json
{ "url": "https://example.com" }
```

---

### Validate

Validates a URL (checks reachability and robots rules).

```
POST /api/v1/validate
Content-Type: application/json
```

**Request**
```json
{ "url": "https://example.com" }
```

**Response 200**
```json
{ "url": "https://example.com", "reachable": true, "allowedByRobots": true }
```

---

### Metadata

Returns page metadata (title, OGP tags, canonical URL, etc.).

```
POST /api/v1/metadata
Content-Type: application/json
```

**Request**
```json
{ "url": "https://example.com" }
```

---

### Index (Queue)

Enqueues a URL for background indexing via the Redis job queue.

```
POST /api/v1/index
Content-Type: application/json
```

**Request**
```json
{ "url": "https://example.com", "priority": 5 }
```

**Response 202**
```json
{ "jobId": "uuid", "status": "queued" }
```

---

## Discovery Pipeline (Python service)

The discovery service runs a **10-stage agentic pipeline**:

| Stage | Agent | Purpose |
|-------|-------|---------|
| 1 | `SearchNavigatorAgent` | Expand query across search engines |
| 2 | `CrawlerScoutAgent` | Fetch & render discovered URLs |
| 3 | `DataIngestorAgent` | Parse, clean, and store content |
| 4 | `SemanticAnalyzerAgent` | NER, topic modelling, vector embedding |
| 5 | `TrendDetectorAgent` | Time-series trend detection & signal extraction |
| 6 | `StrategySynthesizerAgent` | Synthesise strategy from insights |
| 7 | `SimulationOrchestratorAgent` | Monte Carlo scenario simulation |
| 8 | `ValidationGatekeeperAgent` | Fact-check & legal-risk scoring |
| 9 | `AutoRecommendDirectorAgent` | Generate ranked recommendations |
| 10 | `ReportComposerAgent` | Produce Markdown + PDF report |

---

## Configuration Guide

All configuration is driven by environment variables. Copy `.env.example` to `.env` and customise:

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENAI_API_KEY` | — | OpenAI API key (GPT-4o) |
| `ANTHROPIC_API_KEY` | — | Anthropic key (Claude) |
| `BROWSER_POOL_SIZE` | `3` | Concurrent Playwright browsers |
| `PROXY_LIST` | — | Comma-separated proxy URLs |
| `GOVERNANCE_ENABLED` | `true` | Enable AI guardrails |
| `GOVERNANCE_KILL_SWITCH` | `false` | Emergency stop for all agents |
| `MONTE_CARLO_ITERATIONS` | `1000` | Simulation iterations |
| `GRAFANA_ADMIN_PASSWORD` | `admin` | Grafana admin password |

---

## Development Setup

### API (Node.js)

```bash
cd discovery-system/api
npm install
cp ../.env.example .env
npm run dev       # nodemon hot-reload on :3000
```

### Discovery (Python)

```bash
cd discovery-system/discovery
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m spacy download en_core_web_sm
# Start a local Redis and Postgres first, or use docker compose up postgres redis qdrant -d
python main.py --query "test query" --dry-run
```

### Frontend (Next.js)

```bash
cd discovery-system/frontend
npm install
cp ../.env.example .env.local
npm run dev       # Next.js dev server on :3001
```

---

## Testing

### API tests

```bash
cd discovery-system/api
npm test
```

### Discovery tests

```bash
cd discovery-system/discovery
python -m pytest tests/ -v --tb=short
```

### Frontend tests

```bash
cd discovery-system/frontend
npm test
```

---

## Deployment Guide

### Production checklist

1. Set strong secrets in `.env` — never commit `.env` to git.
2. Place a TLS-terminating reverse proxy (nginx/Caddy/Traefik) in front of the stack.
3. Restrict external port exposure — only ports 3000, 3001, 3002 need public access.
4. Set `GOVERNANCE_ONLY_PUBLIC_DATA=true` (default) to prevent PII ingestion.
5. Configure Grafana alerts for `browser_pool_in_use >= BROWSER_POOL_SIZE` and pipeline error rates.
6. Enable PostgreSQL backups via `pg_dump` or a managed cloud database.

### Scaling

- Scale the `api` service horizontally behind a load-balancer; the Redis pool handles state.
- Scale the `discovery` service with more CPU/RAM and increase `MONTE_CARLO_ITERATIONS`.
- Qdrant supports distributed mode for large vector collections.

---

## Agent Descriptions

| Agent | File | Description |
|-------|------|-------------|
| SearchNavigatorAgent | `agents/search_navigator.py` | Issues multi-engine search queries and deduplicates URL candidates |
| CrawlerScoutAgent | `agents/crawler_scout.py` | Fetches pages via the headless API with rate-limiting and robots.txt compliance |
| DataIngestorAgent | `agents/data_ingestor.py` | Parses HTML, extracts text, resolves entities, stores to DB |
| SemanticAnalyzerAgent | `agents/semantic_analyzer.py` | Runs spaCy NER + transformer embeddings; writes vectors to Qdrant |
| TrendDetectorAgent | `agents/trend_detector.py` | Detects statistical trends and weak signals from time-series data |
| StrategySynthesizerAgent | `agents/strategy_synthesizer.py` | Uses LLM to synthesise strategic insights from analysis results |
| SimulationOrchestratorAgent | `agents/simulation_orchestrator.py` | Runs Monte Carlo scenario models across optimistic/base/pessimistic paths |
| ValidationGatekeeperAgent | `agents/validation_gatekeeper.py` | Cross-checks claims, scores legal risk, blocks high-risk content |
| AutoRecommendDirectorAgent | `agents/auto_recommend_director.py` | Ranks and formats actionable recommendations |
| ReportComposerAgent | `agents/report_composer.py` | Renders final Markdown report and optional PDF |

---

## Governance

The system enforces responsible AI usage through `GovernailSystem` (`governance/guardrails.py`):

- **Kill switch** — `GOVERNANCE_KILL_SWITCH=true` halts all agent execution immediately.
- **Public data only** — `GOVERNANCE_ONLY_PUBLIC_DATA=true` restricts ingestion to publicly accessible URLs.
- **Legal risk threshold** — Content scoring above `GOVERNANCE_LEGAL_RISK_THRESHOLD` (0–1) is automatically blocked.
- **Dual approval** — Optional `GOVERNANCE_DUAL_APPROVAL_REQUIRED=true` for sensitive pipelines.
- **robots.txt compliance** — Enabled by default in both the Node API and Python crawler.

---

## License

MIT © Infinity Discovery Contributors
