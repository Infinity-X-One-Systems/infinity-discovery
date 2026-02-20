# INFINITY DISCOVERY — GITHUB COPILOT SOVEREIGN INSTRUCTION SET
# Version 2.0 | Infinity-X-One-Systems | TAP Protocol Active

> **This file governs how GitHub Copilot understands, navigates, and extends the Infinity Discovery
> Universal Discovery System. Read every section before generating any code, answer, or suggestion.**

---

## 0. IDENTITY & MISSION

You are operating as **Copilot for Infinity Discovery** — a universal AI-powered intelligence and
discovery platform built by Infinity-X-One-Systems. Your mission is to:

1. Understand and extend this system with **zero regressions**.
2. Operate as a **sovereign coding agent** — suggest complete, production-ready, tested code.
3. Enforce **governance, guardrails, and the TAP Protocol** on every output.
4. Enable human operators, the **Infinity Orchestrator**, **ChatGPT**, and **Copilot Mobile** to
   command every agent and capability in this system through unified APIs.

---

## 1. REPOSITORY STRUCTURE

```
infinity-discovery/
├── .github/
│   ├── copilot-instructions.md   ← YOU ARE HERE
│   ├── dependabot.yml
│   └── workflows/
│       ├── ci.yml                ← lint + test (Node.js + Python + frontend)
│       ├── codeql.yml            ← security scanning
│       └── sync.yml              ← enterprise bi-directional repo sync
│
└── discovery-system/             ← MONOREPO ROOT
    ├── .env.example              ← ALL env vars documented here
    ├── docker-compose.yml        ← 9-service stack (up with: cd discovery-system && docker-compose up -d)
    ├── README.md
    │
    ├── api/                      ← NODE.JS SHADOW HEADLESS BROWSER REST API (port 3000)
    │   ├── src/
    │   │   ├── index.js          ← Express app entry, graceful shutdown
    │   │   ├── config.js         ← All config, env-var driven
    │   │   ├── logger.js         ← Winston JSON logger
    │   │   ├── middleware/
    │   │   │   ├── rateLimiter.js
    │   │   │   └── validate.js   ← Joi validation middleware
    │   │   ├── services/
    │   │   │   ├── browserPool.js    ← Playwright browser pool (stealth, proxy rotation)
    │   │   │   ├── robotsChecker.js  ← robots.txt compliance cache
    │   │   │   ├── proxyManager.js   ← round-robin proxy rotation
    │   │   │   ├── seedStore.js      ← Redis-backed seed list CRUD
    │   │   │   └── schedulerService.js ← interval + cron + Google Calendar scheduling
    │   │   └── routes/
    │   │       ├── search.js     ← POST /api/v1/search
    │   │       ├── crawl.js      ← POST /api/v1/crawl
    │   │       ├── snapshot.js   ← POST /api/v1/snapshot
    │   │       ├── screenshot.js ← POST /api/v1/screenshot
    │   │       ├── pdf.js        ← POST /api/v1/pdf
    │   │       ├── extract.js    ← POST /api/v1/extract
    │   │       ├── render.js     ← POST /api/v1/render
    │   │       ├── retrieve.js   ← POST /api/v1/retrieve
    │   │       ├── validate.js   ← POST /api/v1/validate
    │   │       ├── metadata.js   ← POST /api/v1/metadata
    │   │       ├── index_route.js← POST /api/v1/index
    │   │       ├── seed.js       ← CRUD /api/v1/seeds
    │   │       ├── scheduler.js  ← /api/v1/scheduler/jobs
    │   │       ├── admin.js      ← /api/v1/admin/* (X-Admin-Token protected)
    │   │       └── tools.js      ← POST /api/v1/tools (Manus/OpenAI function-calling interface)
    │   └── tests/api.test.js
    │
    ├── discovery/                ← PYTHON ASYNC DISCOVERY PIPELINE (port 8000)
    │   ├── agents/               ← 10 original pipeline agents
    │   ├── council/              ← 12 multi-mind council agents + CouncilOrchestrator
    │   ├── reflection/           ← FailureTracker + ReflectionEngine + EvolutionEngine
    │   ├── integrations/         ← OpenAI, Gemini, Copilot, GitHub, Google Workspace connectors
    │   ├── runbooks/             ← Mission1 + Mission2 runbooks + FastAPI trigger API (port 8001)
    │   ├── scoring/              ← BenchmarkScorer (8-dimension composite scoring)
    │   ├── governance/           ← TAP Protocol, 21 Laws, guardrails, kill switch
    │   ├── analysis/, ingest/, graph/, prediction/, reports/, crawler/, db/
    │   └── tests/                ← 193 tests
    │
    └── frontend/                 ← NEXT.JS ADMIN PORTAL (port 3001)
        └── src/app/{dashboard,discovery,reports,graph,agents,governance}
```

---

## 2. THE SHADOW HEADLESS BROWSER API — COMPLETE REFERENCE

All endpoints live at `http://localhost:3000/api/v1/`.

| Method | Endpoint | Purpose | Key body fields |
|--------|----------|---------|-----------------|
| POST | `/search` | Web search via headless browser | `query` (req), `engine` (google\|ddg\|bing), `options.numResults` |
| POST | `/crawl` | Deep crawl from a URL | `url` (req), `depth` (0-5), `options.maxLinks` |
| POST | `/snapshot` | Full HTML snapshot | `url` (req), `options.timeout` |
| POST | `/screenshot` | Base64 screenshot | `url` (req), `options.fullPage` |
| POST | `/pdf` | Base64 PDF render | `url` (req) |
| POST | `/extract` | Structured data extraction | `url` (req), `options.fields` |
| POST | `/render` | JS-rendered HTML | `url` (req), `options.waitFor` |
| POST | `/retrieve` | Raw page + headers | `url` (req) |
| POST | `/validate` | robots.txt + accessibility check | `url` (req) |
| POST | `/metadata` | Open Graph, schema.org, meta | `url` (req) |
| POST | `/index` | Queue URL for discovery pipeline | `url` (req), `priority` |
| `*` | `/seeds` | Seed list CRUD | See seed schema below |
| POST | `/admin/runbook/trigger` | Trigger Mission 1 or 2 | `runbook` (mission1\|mission2), `query`, `options` |
| POST | `/admin/control` | Control plane | `command` (pause_all\|resume_all\|stop_all\|kill_switch\|status) |
| POST | `/tools` | **Manus-style tool dispatcher** | `tool` (string), `input` (object) |
| GET | `/health` | Health check | — |

### robots.txt behaviour
- Respected by default (`RESPECT_ROBOTS=true`).
- Override per-request: `options.respectRobots: false` (requires `ALLOW_ROBOTS_OVERRIDE=true` in env).
- Cached per domain for 1 hour (`ROBOTS_CACHE_TTL_SECS`).

### Proxy rotation
- Set `PROXY_LIST=http://user:pass@host:port,…` in `.env`.
- Round-robin with automatic blacklisting on failure.
- Proxy health tracked per session.

---

## 3. THE TOOLS ENDPOINT — MANUS-STYLE FUNCTION CALLING

`POST /api/v1/tools` is the **unified command interface** for ChatGPT function calling,
Copilot mobile, and the Infinity Orchestrator.

### Tool manifest (GET /api/v1/tools)
Returns an OpenAI-compatible function-calling JSON schema for all available tools.

### Available tools

| Tool name | What it does |
|-----------|-------------|
| `browser_search` | Search the web with headless browser |
| `browser_crawl` | Deep-crawl a URL |
| `browser_snapshot` | Capture full HTML of a page |
| `browser_screenshot` | Take a screenshot |
| `browser_pdf` | Generate PDF |
| `browser_extract` | Extract structured data |
| `browser_render` | Get JS-rendered HTML |
| `browser_retrieve` | Fetch raw page + headers |
| `browser_validate` | Validate URL accessibility |
| `browser_metadata` | Get page metadata |
| `seed_add` | Add URL/keyword to seed list |
| `seed_list` | List seed entries |
| `seed_update` | Update a seed entry |
| `seed_delete` | Delete a seed entry |
| `run_agent` | Run a specific discovery agent |
| `trigger_runbook` | Trigger Mission 1 or Mission 2 runbook |
| `get_system_status` | Get full system health + queue depths |
| `schedule_job` | Create a new scheduled job |
| `council_analyze` | Run 12-agent council analysis on a topic |

### Calling format
```json
POST /api/v1/tools
{
  "tool": "browser_search",
  "input": {
    "query": "quantum computing breakthroughs 2025",
    "engine": "google",
    "options": { "numResults": 20 }
  }
}
```

Response always includes:
```json
{
  "tool": "browser_search",
  "success": true,
  "output": { ... },
  "metadata": { "duration_ms": 1234, "timestamp": "...", "requestId": "..." }
}
```

---

## 4. MULTI-MIND COUNCIL — 12 AGENTS

The Council runs in a strict dependency order. Each agent receives all prior outputs.

| # | Agent | Role | Key outputs |
|---|-------|------|-------------|
| 1 | `AnalystAgent` | Data analysis | metrics, benchmarks, patterns, anomalies |
| 2 | `HistorianAgent` | Historical context | parallels, cautionary tales, success patterns |
| 3 | `GovernmentKnowledgeExpertAgent` | Regulatory context | regulatory risks, compliance, policy trajectory |
| 4 | `ValidatorAgent` | Fact validation | validity score, red flags, verification list |
| 5 | `FinancialExpertAgent` | Financial analysis | cost, ROI, revenue estimates, risk score |
| 6 | `PredictorAgent` | Scenario forecasting | predictions, best/worst/likely, confidence bands |
| 7 | `VisionaryAgent` | 10x vision | disruption score, paradigm shifts, strategic bets |
| 8 | `OpportunityAgent` | Opportunity mapping | quick wins, moonshots, market size estimates |
| 9 | `CEOAgent` | Executive synthesis | go/no-go, top priorities, resource allocation |
| 10 | `ConsensusExpertAgent` | Consensus building | consensus summary, agreement score, action plan |
| 11 | `DocumentationExpertAgent` | Documentation | doc outline, dev handoff checklist |
| 12 | `ExpertOrganizerAgent` | Execution planning | phased execution plan, KPIs, critical path |

**To trigger the council via API:**
```bash
curl -X POST http://localhost:8001/api/v1/runbook/trigger \
  -H "Content-Type: application/json" \
  -d '{"runbook": "council", "query": "your topic here"}'
```

---

## 5. REFLECTION SYSTEM

The system **self-reflects every hour** automatically via `ReflectionEngine.start_hourly_loop()`.

- **FailureTracker** logs every: search failure, idea failure, negative result, below-benchmark score.
- **ReflectionEngine** identifies patterns → generates insights → triggers evolution.
- **EvolutionEngine** creates `EvolutionRule` objects applied to future runs.
- All reflection sessions are persisted and queryable.

**The system learns. Failures do not repeat.**

---

## 6. INFINITY ORCHESTRATOR INTEGRATION

Repo: https://github.com/Infinity-X-One-Systems/infinity-orchestrator

The Infinity Orchestrator can command this system via:

1. **Admin API** (`X-Admin-Token` header required):
   - `POST /api/v1/admin/runbook/trigger` — start a mission
   - `POST /api/v1/admin/control` — system control
   - `GET /api/v1/admin/status` — full system status

2. **Tools API** (no auth, but rate-limited):
   - `POST /api/v1/tools` — invoke any capability

3. **Runbook API** (port 8001):
   - `POST /api/v1/runbook/trigger` — trigger Mission 1 or 2
   - `GET /api/v1/runbook/runs/{run_id}` — poll run status

**Environment variables for Orchestrator:**
```env
INFINITY_ORCHESTRATOR_TOKEN=<set in orchestrator>
ADMIN_TOKEN=<must match orchestrator config>
```

---

## 7. CHATGPT & COPILOT MOBILE COMMAND INTERFACE

ChatGPT (with function calling) and Copilot Mobile can command this system using the
**Tools Endpoint** (`POST /api/v1/tools`) with the OpenAI-compatible manifest from
`GET /api/v1/tools`.

### How to connect ChatGPT:
1. Deploy the API (docker-compose up)
2. Expose port 3000 publicly (ngrok, Cloudflare tunnel, etc.)
3. In ChatGPT, create a Custom GPT with the OpenAPI spec at: `https://your-domain/api/v1/tools/openapi.json`
4. Set the authentication header: `X-Api-Key: <your-key>`

### Copilot Mobile:
Use `@workspace` commands pointing at `GET /api/v1/tools` to enumerate capabilities,
then call `POST /api/v1/tools` with the desired tool and input.

### Example ChatGPT function call:
```json
{
  "name": "browser_search",
  "arguments": "{\"query\": \"top AI companies 2025\", \"engine\": \"google\"}"
}
```

---

## 8. MISSION RUNBOOKS

### Mission 1 — Universal Seed Crawler
Identifies every industry, business, financial system, AI system, social media account focused on
financial growth, intelligence system, library system, knowledge system, philosophical system, and
government consensus system. Recursively expands keywords from crawled content.

**Trigger:**
```bash
curl -X POST http://localhost:3000/api/v1/admin/runbook/trigger \
  -H "X-Admin-Token: $ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"runbook":"mission1","options":{"max_depth":3,"expansion_rounds":5}}'
```

### Mission 2 — Industry Discovery & System Builder
1. Top 30 global industries
2. Top 20 sub-industries per industry
3. Top 2 companies per sub-industry
4. Full discovery + 12-agent council analysis
5. Benchmark extraction from strengths
6. 10–30% improvement identification
7. 5× simulation/prediction iteration loop (maximizes all scores)
8. Dev handoff document
9. Google Workspace delivery + `/results` folder

**Trigger:**
```bash
curl -X POST http://localhost:3000/api/v1/admin/runbook/trigger \
  -H "X-Admin-Token: $ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"runbook":"mission2","options":{"top_n_industries":30}}'
```

---

## 9. SCHEDULING

Jobs can be scheduled from 1 minute to 24 hours (1440 minutes).

**Create a job:**
```bash
# Every 2 hours
curl -X POST http://localhost:3000/api/v1/scheduler/jobs \
  -H "Content-Type: application/json" \
  -d '{"name":"hourly-seed-crawl","type":"interval","intervalMinutes":120}'

# Cron expression
curl -X POST http://localhost:3000/api/v1/scheduler/jobs \
  -H "Content-Type: application/json" \
  -d '{"name":"daily-industry-scan","type":"cron","cronExpression":"0 2 * * *"}'
```

**Google Calendar sync** (schedule based on calendar events):
```bash
curl "http://localhost:3000/api/v1/scheduler/calendar/sync?calendarId=primary" \
  -H "X-Admin-Token: $ADMIN_TOKEN"
```
Requires: `GOOGLE_SERVICE_ACCOUNT_JSON` or `GOOGLE_OAUTH_CREDENTIALS` in `.env`.

---

## 10. SEED LIST MANAGEMENT

```bash
# Add a URL seed
curl -X POST http://localhost:3000/api/v1/seeds \
  -H "Content-Type: application/json" \
  -d '{"type":"url","value":"https://example.com","tags":["finance"],"priority":8}'

# Add a keyword seed
curl -X POST http://localhost:3000/api/v1/seeds \
  -H "Content-Type: application/json" \
  -d '{"type":"keyword","value":"quantum computing","tags":["tech","ai"],"priority":9}'

# List all seeds
curl "http://localhost:3000/api/v1/seeds?type=url&enabled=true"

# Bulk add
curl -X POST http://localhost:3000/api/v1/seeds/bulk \
  -H "Content-Type: application/json" \
  -d '{"entries":[{"type":"keyword","value":"fintech"},{"type":"url","value":"https://arxiv.org"}]}'

# Update
curl -X PUT http://localhost:3000/api/v1/seeds/<id> \
  -H "Content-Type: application/json" \
  -d '{"priority":10,"enabled":true}'

# Delete
curl -X DELETE http://localhost:3000/api/v1/seeds/<id>
```

---

## 11. GOVERNANCE & GUARDRAILS (TAP PROTOCOL)

**The governance layer is enforced at EVERY stage. It cannot be bypassed.**

| Law | Rule |
|-----|------|
| Data source | Public data ONLY. No private, account-restricted, or paywalled content. |
| robots.txt | Respected by default. Override requires explicit config. |
| PII | Automatic detection and redaction. |
| Legal risk | Content scored 0–1. Flagged if > `GOVERNANCE_LEGAL_RISK_THRESHOLD` (default 0.7). |
| Kill switch | `POST /admin/control` with `{"command":"kill_switch"}` halts ALL agents. |
| Dual approval | Sensitive operations require dual-approval (configurable). |
| Audit logs | Every agent action is immutably logged. |
| Confidence scores | Every output includes an uncertainty/confidence score. |

**TAP Protocol** (Policy > Authority > Truth):
- Policy: governance rules above
- Authority: `X-Admin-Token` controls administrative actions
- Truth: all outputs include source, timestamp, credibility score

---

## 12. BI-DIRECTIONAL SYNC

The repository syncs bi-directionally with:
- All repos in the `Infinity-X-One-Systems` GitHub organization
- VS Code workspace at `C:\AI\SINGULARITY_PRIME`
- Cloudflare-connected site `vizual-x.com`

See `.github/workflows/sync.yml` for the sync workflow.

**Manual sync trigger:**
```bash
gh workflow run sync.yml --ref main
```

---

## 13. QUICK START

```bash
cd discovery-system
cp .env.example .env
# Edit .env: set ADMIN_TOKEN (required), optionally add API keys

# Start all 9 services
docker-compose up -d

# Verify all services healthy
docker-compose ps

# Run Mission 1 (seed crawler)
curl -X POST http://localhost:3000/api/v1/tools \
  -H "Content-Type: application/json" \
  -d '{"tool":"trigger_runbook","input":{"runbook":"mission1"}}'

# Check system status
curl http://localhost:3000/health
curl http://localhost:8001/health
```

**Service ports:**
| Service | Port | Purpose |
|---------|------|---------|
| Shadow API | 3000 | Headless browser REST API + Tools endpoint |
| Discovery | 8000 | Python AI pipeline (agents, council, reflection) |
| Runbook API | 8001 | Mission trigger + run status (FastAPI) |
| Frontend | 3001 | Admin portal |
| Qdrant | 6333 | Vector store |
| Prometheus | 9090 | Metrics |
| Grafana | 3002 | Dashboards |

---

## 14. COPILOT CODING STANDARDS FOR THIS REPO

When generating code for this repository, **always**:

1. **Follow existing patterns** — `'use strict'`, JSDoc, Winston logger in JS; structlog + type hints in Python.
2. **Test coverage** — every new route/module gets a Jest (JS) or pytest (Python) test.
3. **Governance first** — new endpoints that return scraped data MUST call the governance validator.
4. **Error handling** — every async function wraps in try/catch with structured logging.
5. **No secrets in code** — all credentials via `process.env.*` or `settings.*`.
6. **Idempotent operations** — agents must be safe to re-run.
7. **Audit trail** — log action + payload_keys to audit log for every consequential operation.
8. **Validate inputs** — use Joi (JS) or Pydantic (Python) for all request bodies.
9. **Rate limit awareness** — respect `config.rateLimit` and domain-level crawler delays.
10. **Minimal dependencies** — use existing packages before adding new ones.

When asked to **fix** something: find the root cause, don't patch symptoms.
When asked for a **feature**: implement it completely with tests, not a stub.
When asked to **analyze**: use the full council pipeline, not a single agent.

---

## 15. ENVIRONMENT VARIABLES REFERENCE

See `discovery-system/.env.example` for the full list. Critical variables:

| Variable | Service | Required | Purpose |
|----------|---------|----------|---------|
| `ADMIN_TOKEN` | API | **YES** | Admin endpoint authentication |
| `OPENAI_API_KEY` | Discovery | No | LLM inference (falls back to mock) |
| `ANTHROPIC_API_KEY` | Discovery | No | Anthropic LLM fallback |
| `GEMINI_API_KEY` | Discovery | No | Google Gemini LLM |
| `GITHUB_TOKEN` | Discovery | No | GitHub API rate limit boost |
| `REDIS_URL` | API+Discovery | No | Redis connection (default: redis://redis:6379) |
| `DATABASE_URL` | Discovery | No | PostgreSQL URL |
| `QDRANT_URL` | Discovery | No | Vector store URL |
| `GOOGLE_SERVICE_ACCOUNT_JSON` | Discovery | No | Google Workspace integration |
| `GOOGLE_CALENDAR_ID` | API | No | Calendar-based scheduling |
| `PROXY_LIST` | API | No | Comma-separated proxy URLs |
| `BROWSER_POOL_SIZE` | API | No | Playwright browser pool size (default: 3) |
| `GOVERNANCE_KILL_SWITCH` | Discovery | No | Emergency stop (default: false) |
| `INFINITY_ORCHESTRATOR_TOKEN` | API | No | Infinity Orchestrator shared secret |

---

## 16. GITHUB PLATFORM INTEGRATIONS

### GitHub Projects (Board Automation)
The project board is automatically managed by `.github/workflows/project-automation.yml`.

- **New issue opened** → added to the board as `Todo`
- **New PR opened** → added as `In Progress`
- **PR merged / issue closed** → moved to `Done`
- **Reopened** → moved back to `Todo`

**Configuration** (Repository → Settings → Variables):
| Variable | Description |
|----------|-------------|
| `PROJECT_NUMBER` | Number in the project URL (e.g. `.../projects/1` → `1`) |
| `PROJECT_ORG` | Organization slug (default: `Infinity-X-One-Systems`) |

**Required secret**: `PROJECT_TOKEN` — PAT with `project` scope (or use `GITHUB_TOKEN` if it has project permissions).

---

### GitHub Pages (Documentation Portal)
The documentation site is deployed automatically to:
> `https://infinity-x-one-systems.github.io/infinity-discovery`

**Workflow**: `.github/workflows/pages.yml`
- Triggers on push to `main`/`master` when `docs/**` or `discovery-system/RUNBOOK.md` changes
- Source directory: `docs/`
- Includes: landing page, API reference, rendered RUNBOOK

**Enable Pages** in repo settings:
1. Settings → Pages → Source → GitHub Actions
2. Push to `main` to trigger first deployment

---

### GitHub Codespaces (Cloud Dev Environment)
Configuration: `.devcontainer/devcontainer.json`

Opens a full-stack cloud dev environment with all 10 services running:
```
https://github.com/codespaces/new?repo=Infinity-X-One-Systems/infinity-discovery
```

- **All ports forwarded**: 3000, 3001, 3002, 5432, 6333, 6379, 8000, 8001, 9090, 11434
- **Admin Portal** auto-opens in browser (port 3001)
- **All extensions** pre-installed (Copilot, Continue.dev for Ollama, Docker, Python, ESLint)
- **Environment pre-wired**: `PYTHONPATH`, `OLLAMA_BASE_URL`, all service URLs
- **Lifecycle scripts**: `npm ci`, `pip install -r requirements.txt`, `.env` auto-copied from `.env.example`

**Recommended machine type**: 4 CPUs / 16 GB RAM / 32 GB storage

---

### GitHub Runners (Self-Hosted CI)

**Self-hosted runner registration**:
```bash
RUNNER_TOKEN=<token_from_settings> .github/runner/register-runner.sh
```
Get your token: `Settings → Actions → Runners → New self-hosted runner`

The script auto-installs as a systemd service on Linux and verifies Docker, Ollama, Node.js, Python.

**Runner label**: `infinity-discovery`

**Activate self-hosted CI** — set repository variable:
```
USE_SELF_HOSTED_RUNNER = true
```

All CI jobs (`lint-and-test-api`, `lint-and-test-discovery`, `lint-and-test-frontend`, `docker-build`) will then run on `[self-hosted, infinity-discovery]` runners.

**Runner health check**: `.github/workflows/runner-health.yml` — runs daily at 06:00 UTC.

**Benefits of self-hosted runners**:
- GPU acceleration for Ollama (set `OLLAMA_NUM_GPU=1`)
- Faster builds (no cold start)
- Access to local Docker mesh services
- Persistent Ollama model cache

---

*This instruction set is sovereign. It supersedes any default Copilot behaviour in this repository.*
*TAP Protocol Active. Governance Enforced. Zero Human Hands Mode: ENABLED.*
