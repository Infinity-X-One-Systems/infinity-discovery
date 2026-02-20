# Infinity Discovery — First-Time Setup Guide

> **If you are seeing "404 — The main branch does not contain the path `.github/workflows`"**
> or are unsure which option to pick on the GitHub Pages settings screen, follow this guide.

---

## Why the 404 Happens

Everything (workflows, discovery system, frontend, docs) was built on the pull-request branch
**`copilot/build-shadow-headless-browser-api`**.  Until that PR is merged into `main`, the `main`
branch is still the original empty repo — so GitHub cannot find `.github/workflows` there.

**Step 1 — Merge the PR first.**

Once merged, `main` will contain `.github/workflows/pages.yml` and all other files, and every
GitHub feature below will work correctly.

---

## Step-by-Step First-Time Setup

### 1 — Merge the Pull Request

1. Go to **Pull Requests** in this repository.
2. Open the PR named **"Build Shadow Headless Browser API + Universal Discovery System"**.
3. Click **Merge pull request → Confirm merge**.
4. After merge, `main` will contain all the code, workflows, and docs.

---

### 2 — Enable GitHub Pages

> **Which option to choose:** Select **"GitHub Actions"** (not "Deploy from a branch").

1. Go to **Settings → Pages**.
2. Under **Source**, click the dropdown and choose **`GitHub Actions`**.
3. That's it — the `pages.yml` workflow will automatically deploy the docs site at:
   `https://infinity-x-one-systems.github.io/infinity-discovery`
4. The deployment runs automatically on every push to `main` that changes `docs/`.
5. You can also trigger it manually: **Actions → GitHub Pages — Documentation Portal → Run workflow**.

---

### 3 — Enable GitHub Projects Board Automation

1. Create a project board in the **Infinity-X-One-Systems** organization (or in this repo).
2. Note the project number from the URL (e.g., `.../projects/1` → `1`).
3. Go to **Settings → Secrets and variables → Actions → Variables** and add:
   - `PROJECT_NUMBER` = the number from step 2
   - `PROJECT_ORG` = `Infinity-X-One-Systems`
4. Add a **Secret** named `PROJECT_TOKEN` — a Personal Access Token (PAT) with `project` scope.
5. From now on, new issues are added to `Todo`, new PRs to `In Progress`, closed items to `Done`.

---

### 4 — Open in GitHub Codespaces

> Full cloud dev environment with all 10 services running — no local setup needed.

Click this link (or paste into your browser):

```
https://github.com/codespaces/new?hide_repo_select=true&repo=Infinity-X-One-Systems/infinity-discovery
```

- All ports are forwarded: 3000 (API), 3001 (Frontend), 3002 (Grafana), 8000 (Discovery),
  8001 (Runbook), 9090 (Prometheus), 6333 (Qdrant), 6379 (Redis), 11434 (Ollama)
- The Admin Portal opens automatically in your browser.
- Recommended machine: **4 CPUs / 16 GB RAM / 32 GB storage**.

---

### 5 — Register a Self-Hosted Runner (Optional)

> Skip this if you are happy using GitHub's default cloud runners.

Self-hosted runners give you GPU acceleration for Ollama, faster builds, and access to your local
Docker mesh.

```bash
# Get your runner token:
# Settings → Actions → Runners → New self-hosted runner → copy the token

RUNNER_TOKEN=<your-token-here> .github/runner/register-runner.sh
```

Then enable self-hosted runners for CI:

1. Go to **Settings → Secrets and variables → Actions → Variables**.
2. Add variable `USE_SELF_HOSTED_RUNNER` = `true`.

---

### 6 — Configure Environment Variables

```bash
cd discovery-system
cp .env.example .env
```

Open `.env` and set at minimum:

| Variable | Required | Description |
|----------|----------|-------------|
| `ADMIN_TOKEN` | **YES** | Secret token for admin endpoints and infinity-admin-control-plane |
| `OPENAI_API_KEY` | No | GPT-4 LLM (falls back to Ollama/mock if not set) |
| `OLLAMA_BASE_URL` | No | Override Ollama URL (default: `http://ollama:11434`) |
| `GROQ_API_KEY` | No | Groq ultra-fast inference |
| `GEMINI_API_KEY` | No | Google Gemini |
| `GITHUB_TOKEN` | No | GitHub API (boosts rate limit for Mission 1 repo crawling) |
| `GOOGLE_SERVICE_ACCOUNT_JSON` | No | Google Workspace / Calendar integration |

---

### 7 — Start the Full Local Stack

```bash
cd discovery-system
docker-compose up -d
docker-compose ps        # verify all services are healthy
```

Services:

| Service | URL | Purpose |
|---------|-----|---------|
| Shadow API | http://localhost:3000 | Headless browser REST API + Tools endpoint |
| Discovery | http://localhost:8000 | Python AI pipeline |
| Runbook API | http://localhost:8001 | Mission 1 & 2 trigger |
| Frontend | http://localhost:3001 | Admin portal |
| Grafana | http://localhost:3002 | Dashboards |
| Prometheus | http://localhost:9090 | Metrics |
| Qdrant | http://localhost:6333 | Vector store |

---

### 8 — Trigger Your First Mission

```bash
# Check system health
curl http://localhost:3000/health
curl http://localhost:8001/health

# Trigger Mission 1 — Universal Seed Crawler
curl -X POST http://localhost:3000/api/v1/tools \
  -H "Content-Type: application/json" \
  -d '{"tool":"trigger_runbook","input":{"runbook":"mission1"}}'

# Trigger Mission 2 — Industry Discovery & System Builder
curl -X POST http://localhost:3000/api/v1/admin/runbook/trigger \
  -H "X-Admin-Token: YOUR_ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"runbook":"mission2","options":{"top_n_industries":30}}'
```

---

## Quick Reference: "What option do I choose?"

| GitHub UI Screen | Question | Answer |
|-----------------|----------|--------|
| Settings → Pages | Source | **GitHub Actions** |
| Settings → Pages → GitHub Actions workflow | Which workflow? | **GitHub Pages — Documentation Portal** |
| Settings → Actions → Runners | Runner type for self-hosted | **Linux / x64** |
| Codespaces new instance | Machine type | **4-core** (recommended) |
| Projects new board | Board template | **Board** (Kanban) |

---

## Bi-Directional Sync to VS Code (`C:\AI\SINGULARITY_PRIME\infinity-discovery`)

The sync workflow (`.github/workflows/sync.yml`) runs daily and on every push to `main`.
It pushes shared config files to all repos in the `Infinity-X-One-Systems` org.

To sync with your local VS Code workspace:

```bash
# In C:\AI\SINGULARITY_PRIME
git remote add origin https://github.com/Infinity-X-One-Systems/infinity-discovery.git
git pull origin main
```

The `infinity-discovery.code-workspace` file at the repo root opens the full monorepo in VS Code
with all debug configs, tasks (Docker up/down, Ollama pull, test runners), and extension recommendations.

```
File → Open Workspace from File → select infinity-discovery.code-workspace
```
