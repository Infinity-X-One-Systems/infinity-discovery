# Infinity Discovery — Universal Discovery System Runbook

## Table of Contents

1. [Overview](#1-overview)
2. [Architecture Diagram](#2-architecture-diagram)
3. [Quick Start](#3-quick-start)
4. [Mission 1: Seed Crawler](#4-mission-1-seed-crawler)
5. [Mission 2: Industry Discovery](#5-mission-2-industry-discovery)
6. [Seed List Management](#6-seed-list-management)
7. [Admin Control Plane](#7-admin-control-plane)
8. [Scheduler](#8-scheduler)
9. [Multi-Mind Council](#9-multi-mind-council)
10. [Reflection System](#10-reflection-system)
11. [External Integrations](#11-external-integrations)
12. [Scoring System](#12-scoring-system)
13. [Governance & Safety](#13-governance--safety)
14. [Troubleshooting](#14-troubleshooting)
15. [Configuration Reference](#15-configuration-reference)

---

## 1. Overview

The **Infinity Discovery Universal Discovery System** is an autonomous AI-powered intelligence platform that:

- **Crawls the web** using a Shadow Headless Browser API to discover seeds, keywords, and URLs across all domains of human knowledge
- **Discovers industries** — top 30 globally, top 20 sub-industries each, top 2 companies per sub-industry
- **Analyses companies** using a 12-agent Multi-Mind Council
- **Scores systems** using an 8-dimension benchmark scorer (user happiness, efficiency, profitability, etc.)
- **Simulates improvements** using Monte Carlo and time-series forecasting
- **Generates dev handoff documents** with concrete implementation plans
- **Delivers reports** to Google Workspace (Drive + Docs)
- **Self-reflects and evolves** using the Reflection Engine and Failure Tracker

The system continuously finds *intelligence hidden in plain sight* across all industries, businesses, financial systems, AI systems, government systems, and knowledge systems.

---

## 2. Architecture Diagram

```
┌────────────────────────────────────────────────────────────────────────┐
│                    Infinity Discovery System                           │
│                                                                        │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────────────────┐ │
│  │  Mission 1   │    │  Mission 2   │    │   Admin Control Plane    │ │
│  │ Seed Crawler │    │  Industry    │    │  /admin/v1/...           │ │
│  │              │    │  Discovery   │    └──────────────────────────┘ │
│  └──────┬───────┘    └──────┬───────┘                                 │
│         │                  │                                          │
│  ┌──────▼──────────────────▼───────────────────────────────────────┐  │
│  │              RunbookOrchestrator (runbooks/api.py)              │  │
│  │         POST /api/v1/runbook/trigger                            │  │
│  │         GET  /api/v1/runbook/runs                               │  │
│  └──────┬──────────────────────────────────────────────────────────┘  │
│         │                                                              │
│  ┌──────▼──────────────────────────────────────────────────────────┐  │
│  │                    Core Services                                 │  │
│  │  ┌─────────────┐  ┌──────────────┐  ┌──────────────────────┐   │  │
│  │  │  12-Agent   │  │  Reflection  │  │  BenchmarkScorer     │   │  │
│  │  │  Council    │  │  Engine      │  │  (8 dimensions)      │   │  │
│  │  └─────────────┘  └──────────────┘  └──────────────────────┘   │  │
│  │  ┌─────────────┐  ┌──────────────┐  ┌──────────────────────┐   │  │
│  │  │  Forecaster │  │ Monte Carlo  │  │  ReportGenerator     │   │  │
│  │  │  (Prophet)  │  │  Simulator   │  │  (Markdown + PDF)    │   │  │
│  │  └─────────────┘  └──────────────┘  └──────────────────────┘   │  │
│  └──────┬──────────────────────────────────────────────────────────┘  │
│         │                                                              │
│  ┌──────▼──────────────────────────────────────────────────────────┐  │
│  │                    External Integrations                         │  │
│  │  ┌────────────┐  ┌────────────┐  ┌──────────┐  ┌───────────┐   │  │
│  │  │ OpenAI /   │  │  GitHub    │  │ Google   │  │ Headless  │   │  │
│  │  │ Gemini /   │  │ Connector  │  │Workspace │  │ Browser   │   │  │
│  │  │ Copilot /  │  │            │  │          │  │ API       │   │  │
│  │  │ Mock LLM   │  └────────────┘  └──────────┘  └───────────┘   │  │
│  │  └────────────┘                                                  │  │
│  └──────────────────────────────────────────────────────────────────┘  │
│                                                                        │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │  Storage: PostgreSQL │ Redis │ Qdrant Vector Store              │  │
│  └──────────────────────────────────────────────────────────────────┘  │
└────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Quick Start

### Prerequisites

- Docker + Docker Compose
- Python 3.11+
- Environment file (copy `.env.example` to `.env` and fill in secrets)

### Start with Docker Compose

```bash
cd discovery-system
docker-compose up -d
```

This starts:
- PostgreSQL (port 5432)
- Redis (port 6379)
- Qdrant (port 6333)
- Discovery API (port 8000)
- Runbook API (port 8002)
- Headless Browser API (port 8080)
- Admin Control Plane (port 8001)

### First Run — Trigger Mission 1

```bash
curl -X POST http://localhost:8002/api/v1/runbook/trigger \
  -H "Content-Type: application/json" \
  -d '{"runbook": "mission1"}'
```

### First Run — Trigger Mission 2

```bash
curl -X POST http://localhost:8002/api/v1/runbook/trigger \
  -H "Content-Type: application/json" \
  -d '{"runbook": "mission2", "options": {"top_n_industries": 5}}'
```

---

## 4. Mission 1: Seed Crawler

### What It Does

Mission 1 is the **Universal Knowledge Crawler**. Starting from a minimal seed list, it:

1. Uses LLMs to expand keywords into related topics
2. Crawls the web via the Headless Browser API
3. Extracts keywords and URLs from each page
4. Searches GitHub for relevant repositories
5. Queries external LLMs for additional seed ideas
6. Updates the seed store via the admin API
7. Repeats for N expansion rounds

**Target domains:** all industries, financial systems, AI systems, intelligence systems, library systems, knowledge systems, philosophical systems, government systems, wealthy-catering businesses, social media financial growth accounts.

### Configuration Options

| Option | Default | Description |
|--------|---------|-------------|
| `max_seeds_per_run` | 500 | Maximum seeds to discover per run |
| `max_depth` | 3 | Crawl depth |
| `expansion_rounds` | 5 | Number of keyword expansion iterations |
| `query_external_llms` | true | Query LLMs for seed ideas |
| `use_github` | true | Search GitHub for repos |
| `keyword_expansion` | true | LLM-based keyword expansion |
| `interval_minutes` | 60 | Scheduling interval |

### How to Trigger

```bash
# Basic trigger
curl -X POST http://localhost:8002/api/v1/runbook/trigger \
  -H "Content-Type: application/json" \
  -d '{"runbook": "mission1"}'

# With custom options
curl -X POST http://localhost:8002/api/v1/runbook/trigger \
  -H "Content-Type: application/json" \
  -d '{
    "runbook": "mission1",
    "options": {
      "max_seeds_per_run": 1000,
      "expansion_rounds": 10,
      "initial_seeds": ["fintech", "healthcare AI", "smart cities"]
    }
  }'

# Check status
RUN_ID="<run_id from above>"
curl http://localhost:8002/api/v1/runbook/runs/$RUN_ID
```

### Expected Output

```json
{
  "started_at": "2024-01-15T10:00:00Z",
  "completed_at": "2024-01-15T10:15:00Z",
  "seeds_added": 342,
  "keywords_discovered": ["fintech", "blockchain", "defi", ...],
  "urls_discovered": ["https://...", ...],
  "external_llm_suggestions": ["quantum computing", ...],
  "github_repos": ["openai/whisper", ...],
  "expansion_rounds_completed": 5,
  "failures": []
}
```

### Scheduling

Mission 1 can be scheduled via the Scheduler service (see §8). Recommended: every 1 hour.

```bash
# Schedule Mission 1 every hour via admin API
curl -X POST http://localhost:8001/api/v1/scheduler/jobs \
  -H "Content-Type: application/json" \
  -d '{
    "name": "mission1-hourly",
    "runbook": "mission1",
    "interval_minutes": 60
  }'
```

---

## 5. Mission 2: Industry Discovery

### Pipeline Stages

```
Stage 1: Get Top 30 Industries (LLM-enriched or hardcoded fallback)
    │
Stage 2: For Each Industry → Get Top 20 Sub-Industries
    │
Stage 3: For Each Sub-Industry → Get Top 2 Companies
    │
Stage 4: For Each Company → Full Discovery Analysis
         (strengths, weaknesses, growth, partnerships, complaints, keywords)
    │
Stage 5: Run 12-Agent Council Analysis
    │
Stage 6: Build Best-Practice Benchmark (max scores across companies)
    │
Stage 7: Identify 10-30% Improvement Opportunities
    │
Stage 8: Monte Carlo Simulation (5+ iterations)
    │
Stage 9: Time-Series Forecasting (Prophet)
    │
Stage 10: Score Final Blueprint (8-dimension composite score)
    │
Stage 11: Generate Dev Handoff Document (Markdown)
    │
Stage 12: Save to Discovery Results Folder
    │
Stage 13: Send to Google Workspace (Drive + Docs)
```

### Configuration Options

| Option | Default | Description |
|--------|---------|-------------|
| `top_n_industries` | 30 | Number of industries to analyse |

### How to Trigger

```bash
# Full run (30 industries)
curl -X POST http://localhost:8002/api/v1/runbook/trigger \
  -H "Content-Type: application/json" \
  -d '{"runbook": "mission2"}'

# Quick test (5 industries)
curl -X POST http://localhost:8002/api/v1/runbook/trigger \
  -H "Content-Type: application/json" \
  -d '{
    "runbook": "mission2",
    "options": {"top_n_industries": 5}
  }'

# Monitor progress
curl http://localhost:8002/api/v1/runbook/runs
```

### Expected Output Structure

```
/discovery/mission2/
├── mission2_result_20240115_100000.json     # Full result summary
├── handoff_Ideal_Technology_System_20240115_100000.md
├── handoff_Ideal_Healthcare_System_20240115_100000.md
└── ...
```

### Scoring System Explained

Each system blueprint is scored on 8 dimensions (0-100):

| Dimension | Weight | What It Measures |
|-----------|--------|-----------------|
| `user_happiness` | 18% | Customer satisfaction, NPS, CSAT |
| `profitability` | 16% | Revenue growth, margins, ROI |
| `efficiency` | 14% | Operational efficiency, process speed |
| `market_position` | 12% | Market share, brand strength |
| `innovation` | 12% | R&D, patents, new product launches |
| `employee_happiness` | 10% | Staff satisfaction, retention |
| `automation_level` | 10% | AI/RPA adoption, digitisation |
| `ai_readiness` | 8% | ML maturity, data infrastructure |

**Composite score** = weighted average of all 8 dimensions.

### Simulation Iteration Loop

The Monte Carlo simulation runs 5+ iterations per blueprint:

```
Iteration 1: Baseline scores from company analysis
Iteration 2: Apply +10% improvement to weakest dimension
Iteration 3: Apply +15% improvement, model uncertainty
Iteration 4: Apply +20% improvement, stress-test assumptions
Iteration 5: Optimal scenario — maximum achievable scores
```

### Dev Handoff Document Format

Each dev handoff document contains:

1. **Overview** — what system is being built, source companies
2. **Scorecard table** — all 8 dimensions with scores and notes
3. **Improvement opportunities** — per-dimension targets with tactics
4. **Simulation results** — all Monte Carlo iterations
5. **Prediction results** — time-series forecast (Prophet)
6. **Recommended architecture** — 5-layer technical blueprint
7. **Implementation phases** — 3-phase 16-week plan
8. **Success metrics** — measurable targets per dimension

---

## 6. Seed List Management

### List Seeds

```bash
curl http://localhost:8001/api/v1/seeds
```

### Add a Seed

```bash
curl -X POST http://localhost:8001/api/v1/seeds \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://example.com/knowledge-base",
    "keyword": "knowledge management",
    "priority": 8,
    "tags": ["knowledge", "ai", "enterprise"]
  }'
```

### Bulk Add Seeds

```bash
curl -X POST http://localhost:8001/api/v1/seeds/bulk \
  -H "Content-Type: application/json" \
  -d '{
    "seeds": [
      {"keyword": "fintech", "source": "manual"},
      {"keyword": "healthtech", "source": "manual"},
      {"keyword": "edtech", "source": "manual"}
    ]
  }'
```

### Delete a Seed

```bash
curl -X DELETE http://localhost:8001/api/v1/seeds/{seed_id}
```

### Update Seed Priority

```bash
curl -X PATCH http://localhost:8001/api/v1/seeds/{seed_id} \
  -H "Content-Type: application/json" \
  -d '{"priority": 10, "tags": ["high-value"]}'
```

---

## 7. Admin Control Plane

The infinity-admin-control-plane runs on port 8001 and provides full control over all system components.

### Authentication

```bash
# Set admin token
export ADMIN_TOKEN="your-admin-token"
curl -H "Authorization: Bearer $ADMIN_TOKEN" http://localhost:8001/api/v1/...
```

### Key Endpoints

```bash
# System status
curl http://localhost:8001/api/v1/status

# List all agents
curl http://localhost:8001/api/v1/agents

# Enable/disable an agent
curl -X POST http://localhost:8001/api/v1/agents/{agent_id}/enable
curl -X POST http://localhost:8001/api/v1/agents/{agent_id}/disable

# Trigger a council session
curl -X POST http://localhost:8001/api/v1/council/run \
  -H "Content-Type: application/json" \
  -d '{"query": "Analyse the global fintech landscape"}'

# Get governance status
curl http://localhost:8001/api/v1/governance/status

# Emergency kill switch
curl -X POST http://localhost:8001/api/v1/governance/kill-switch \
  -H "Authorization: Bearer $ADMIN_TOKEN"

# View failure tracker records
curl http://localhost:8001/api/v1/failures?limit=50

# View reflection engine history
curl http://localhost:8001/api/v1/reflection/history
```

---

## 8. Scheduler

### Interval Scheduling

```bash
# List all scheduled jobs
curl http://localhost:8001/api/v1/scheduler/jobs

# Create a new scheduled job
curl -X POST http://localhost:8001/api/v1/scheduler/jobs \
  -H "Content-Type: application/json" \
  -d '{
    "name": "mission1-hourly",
    "runbook": "mission1",
    "interval_minutes": 60,
    "enabled": true
  }'

# Pause a job
curl -X POST http://localhost:8001/api/v1/scheduler/jobs/{job_id}/pause

# Resume a job
curl -X POST http://localhost:8001/api/v1/scheduler/jobs/{job_id}/resume

# Delete a job
curl -X DELETE http://localhost:8001/api/v1/scheduler/jobs/{job_id}
```

### Google Calendar Integration Setup

The scheduler can read Google Calendar events to trigger runbooks at scheduled times.

1. Set `GOOGLE_SERVICE_ACCOUNT_JSON` or `GOOGLE_OAUTH_CREDENTIALS` env var
2. Share your Google Calendar with the service account email
3. Create calendar events with description containing `runbook:mission1` or `runbook:mission2`

```bash
# Configure calendar integration
curl -X POST http://localhost:8001/api/v1/scheduler/calendar \
  -H "Content-Type: application/json" \
  -d '{
    "calendar_id": "your-calendar-id@gmail.com",
    "check_interval_minutes": 15
  }'
```

---

## 9. Multi-Mind Council

The council consists of 12 specialised agents that analyse every query in sequence, each building on prior outputs.

### All 12 Agents

| # | Agent | Role | Key Output |
|---|-------|------|------------|
| 1 | **Analyst** | Data-first foundation | Quantitative analysis, data gaps |
| 2 | **Historian** | Historical context | Trends, precedents, lessons |
| 3 | **Government Expert** | Regulatory landscape | Compliance requirements, risks |
| 4 | **Validator** | Assumption validation | Data quality, logical consistency |
| 5 | **Financial Expert** | Financial viability | ROI, revenue model, risks |
| 6 | **Predictor** | Outcome forecasts | Probability-weighted scenarios |
| 7 | **Visionary** | Long-range vision | 5-10 year trajectory, disruptions |
| 8 | **Opportunity** | Revenue opportunities | Monetisation, expansion paths |
| 9 | **CEO** | Executive synthesis | Decision-ready summary |
| 10 | **Consensus Expert** | Unified consensus | Agreed positions, unresolved conflicts |
| 11 | **Documentation Expert** | Documentation structure | Report outline, key sections |
| 12 | **Expert Organizer** | Execution plan | Prioritised actions, owners, timeline |

### Execution Order

Agents run **sequentially**. Each agent receives the original query plus all prior agent outputs as context, allowing each agent to build on, validate, or challenge previous findings.

### How to Interpret Output

The `CouncilReport` contains:
- `overall_confidence` — mean confidence across all 12 agents (0-1)
- `overall_risk_score` — aggregate risk (0-1, higher = riskier)
- `consensus` — the unified position from the Consensus Expert
- `execution_plan` — the implementation plan from the Expert Organizer
- `recommendations` — deduplicated list from all agents

---

## 10. Reflection System

### How Self-Reflection Works

The Reflection Engine runs **every hour** and:

1. Reviews the last hour of agent outputs and results
2. Identifies patterns in failures and successes
3. Updates agent weights and strategies
4. Generates evolution rules for the next cycle
5. Logs all insights to the reflection history

### Failure Tracking

The FailureTracker records five types of failures:

| Type | When Triggered |
|------|---------------|
| `search_failure` | A URL or search query fails |
| `idea_failure` | An agent idea is rejected by governance |
| `negative_result` | A discovery returns no useful data |
| `below_benchmark` | A score falls below the set benchmark |
| `agent_failure` | An agent throws an unhandled exception |

```bash
# View recent failures
curl http://localhost:8001/api/v1/failures?limit=20&type=search_failure
```

### Evolution Rules

After reflection, the system may:
- Increase crawl frequency for high-value domains
- Reduce weight on consistently-failing agents
- Add new seed keywords from successful discoveries
- Adjust scoring thresholds based on benchmark updates

### Hourly Loop

```
:00  Reflection starts
:01  Read last hour of outputs from all agents
:05  Identify failure patterns
:10  Generate improvement hypotheses
:15  Update agent configuration
:20  Write evolution rules to config
:25  Notify admin control plane
:30  Reflection complete
```

---

## 11. External Integrations

### OpenAI Setup

```bash
export OPENAI_API_KEY="sk-..."
export OPENAI_MODEL="gpt-4o"  # optional, default: gpt-4o
```

The `OpenAIConnector` uses the official `openai` Python SDK if installed, falling back to direct `httpx` calls.

### Gemini Setup

```bash
export GEMINI_API_KEY="AIza..."
```

Uses the Google Generative Language REST API at `https://generativelanguage.googleapis.com/v1beta/`.

### GitHub Copilot Setup

```bash
export GITHUB_TOKEN="ghp_..."
```

Uses the OpenAI-compatible endpoint at `https://api.githubcopilot.com/chat/completions`.

### Multi-LLM Fallback Chain

The `MultiLLMConnector` tries providers in order: **OpenAI → Gemini → Copilot → Mock**. The first successful response wins. If all fail, it falls back to the deterministic `MockLLMConnector` (never raises in production).

### Google Workspace Setup

1. Create a service account in Google Cloud Console
2. Enable Drive, Docs, and Calendar APIs
3. Download the service account JSON
4. Set the environment variable:

```bash
export GOOGLE_SERVICE_ACCOUNT_JSON='{"type": "service_account", ...}'
# OR point to the file
export GOOGLE_SERVICE_ACCOUNT_JSON="/path/to/service-account.json"
```

5. Share target Google Drive folders with the service account email

**Or use OAuth credentials:**

```bash
export GOOGLE_OAUTH_CREDENTIALS='{"token": "...", "refresh_token": "..."}'
```

---

## 12. Scoring System

### Dimensions Explained

The `BenchmarkScorer` scores any entity on 8 dimensions using either direct data or inferred proxies:

- **user_happiness** — customer satisfaction scores, NPS, CSAT surveys
- **efficiency** — operational metrics, process cycle times, waste reduction
- **profitability** — revenue growth, EBITDA margins, return on investment
- **innovation** — R&D investment, patent filings, new product cadence
- **employee_happiness** — eNPS, retention rate, Glassdoor scores
- **automation_level** — % of processes automated, AI/RPA deployment
- **market_position** — market share, brand recognition, competitive ranking
- **ai_readiness** — ML model deployment, data infrastructure maturity

### How Benchmarks Are Set

The benchmark is the **best observed score** across all analysed companies in a category:

```python
benchmark[dimension] = max(company.analysis_scores[dimension] for company in companies)
```

This sets an aspirational target derived from real-world best performers.

### Improvement Targets

After benchmarking, the system identifies dimensions where 10-30% uplift is achievable:

```
target = min(100, current_score * 1.20)  # 20% stretch target
```

Targets with less than 10% improvement potential are excluded (diminishing returns).

---

## 13. Governance & Safety

### Kill Switch

```bash
# Emergency stop — halts all agent execution immediately
curl -X POST http://localhost:8001/api/v1/governance/kill-switch \
  -H "Authorization: Bearer $ADMIN_TOKEN"
```

### Guardrails

| Guardrail | Default | Description |
|-----------|---------|-------------|
| `GOVERNANCE_ENABLED` | true | Master governance switch |
| `GOVERNANCE_ONLY_PUBLIC_DATA` | true | Restrict to publicly accessible data |
| `GOVERNANCE_LEGAL_RISK_THRESHOLD` | 0.7 | Auto-flag content above this risk score |
| `GOVERNANCE_DUAL_APPROVAL_REQUIRED` | false | Require two approvals for sensitive ops |

### Data Privacy

- The system only processes **publicly accessible data**
- No PII is collected or stored without consent
- All crawl operations respect `robots.txt` by default
- Legal risk scoring runs on all discovered content

---

## 14. Troubleshooting

### Service won't start

```bash
# Check logs
docker-compose logs discovery-api
docker-compose logs runbook-api

# Verify dependencies
docker-compose ps
```

### LLM connector failing

```bash
# Test OpenAI connectivity
curl https://api.openai.com/v1/models \
  -H "Authorization: Bearer $OPENAI_API_KEY"

# System falls back to MockLLM automatically — check logs
grep "multi_llm.chat_fallback" /var/log/discovery/discovery.log
```

### Mission 1 discovers no seeds

1. Check headless browser API is reachable: `curl http://localhost:8080/health`
2. Check seed store is reachable: `curl http://localhost:8001/api/v1/seeds`
3. Increase `expansion_rounds` in trigger options
4. Check failure tracker: `curl http://localhost:8001/api/v1/failures`

### Mission 2 slow / partial results

- Reduce `top_n_industries` for faster runs: `{"options": {"top_n_industries": 5}}`
- Check LLM rate limits — if hitting limits, the system falls back to mock data
- Increase `crawler_concurrency` in settings

### Google Workspace upload failing

```bash
# Verify credentials loaded
curl http://localhost:8001/api/v1/integrations/google/status

# Check service account has Drive access
# Share the target folder with: your-service-account@project.iam.gserviceaccount.com
```

### Scores always 50/100

The system uses 50 as the neutral default when no data is available. To get real scores:
1. Ensure LLM connectors are configured with valid API keys
2. Or provide explicit score data in the `options.initial_data` field

---

## 15. Configuration Reference

All settings are configured via environment variables (or `.env` file).

### Core Database & Cache

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `postgresql+asyncpg://postgres:postgres@localhost:5432/discovery` | PostgreSQL connection URL |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis URL (Celery broker + cache) |
| `QDRANT_URL` | `http://localhost:6333` | Qdrant vector store URL |
| `QDRANT_API_KEY` | — | Optional Qdrant API key |
| `QDRANT_COLLECTION` | `discovery_vectors` | Qdrant collection name |

### LLM APIs

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENAI_API_KEY` | — | OpenAI API key |
| `OPENAI_MODEL` | `gpt-4o` | Default OpenAI model |
| `ANTHROPIC_API_KEY` | — | Anthropic API key |
| `ANTHROPIC_MODEL` | `claude-3-opus-20240229` | Default Anthropic model |
| `GEMINI_API_KEY` | — | Google Gemini API key |
| `GITHUB_TOKEN` | — | GitHub token (Copilot + GitHub API) |

### Google Workspace

| Variable | Default | Description |
|----------|---------|-------------|
| `GOOGLE_SERVICE_ACCOUNT_JSON` | — | Service account JSON (string or file path) |
| `GOOGLE_OAUTH_CREDENTIALS` | — | OAuth credentials JSON string |

### Crawler

| Variable | Default | Description |
|----------|---------|-------------|
| `CRAWLER_CONCURRENCY` | `8` | Concurrent crawler workers |
| `CRAWLER_DELAY_SECONDS` | `1.0` | Delay between requests per domain |
| `CRAWLER_RETRY_COUNT` | `3` | Max retries per URL |
| `CRAWLER_REQUEST_TIMEOUT` | `30` | Request timeout (seconds) |
| `CRAWLER_RESPECT_ROBOTS` | `true` | Honour robots.txt |
| `BROWSER_API_BASE_URL` | `http://localhost:8080` | Headless browser API URL |

### Reports & Output

| Variable | Default | Description |
|----------|---------|-------------|
| `REPORT_OUTPUT_ROOT` | `/discovery` | Root directory for all output |

### Governance

| Variable | Default | Description |
|----------|---------|-------------|
| `GOVERNANCE_ENABLED` | `true` | Master governance switch |
| `GOVERNANCE_KILL_SWITCH` | `false` | Emergency halt switch |
| `GOVERNANCE_DUAL_APPROVAL_REQUIRED` | `false` | Dual approval for sensitive ops |
| `GOVERNANCE_ONLY_PUBLIC_DATA` | `true` | Public data restriction |
| `GOVERNANCE_LEGAL_RISK_THRESHOLD` | `0.7` | Legal risk auto-flag threshold |

### Simulation & Prediction

| Variable | Default | Description |
|----------|---------|-------------|
| `MONTE_CARLO_ITERATIONS` | `1000` | Monte Carlo iterations per simulation |

### Logging & Monitoring

| Variable | Default | Description |
|----------|---------|-------------|
| `LOG_LEVEL` | `INFO` | Log level (DEBUG/INFO/WARNING/ERROR/CRITICAL) |
| `SENTRY_DSN` | — | Sentry error tracking DSN |
| `PROMETHEUS_PORT` | `9090` | Prometheus metrics port |

---

*Infinity Discovery Universal Discovery System — Built to find intelligence hidden in plain sight.*
