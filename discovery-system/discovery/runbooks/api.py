"""
FastAPI application for the RunbookOrchestrator.

Endpoints:
  POST /api/v1/runbook/trigger  — trigger a runbook run
  GET  /api/v1/runbook/runs     — list runs
  GET  /api/v1/runbook/runs/{run_id} — get run status
  GET  /health                  — health check
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from discovery.config import settings
from discovery.council.council_orchestrator import CouncilOrchestrator
from discovery.integrations.google_workspace import GoogleWorkspaceConnector
from discovery.integrations.llm_connectors import MultiLLMConnector
from discovery.logger import get_logger
from discovery.reflection.failure_tracker import FailureTracker
from discovery.reflection.reflection_engine import ReflectionEngine
from discovery.reports.generator import ReportGenerator
from discovery.runbooks.runbook_orchestrator import RunbookOrchestrator

log = get_logger(__name__)

app = FastAPI(
    title="Infinity Discovery — Runbook API",
    description="Trigger and monitor Mission 1 and Mission 2 runbooks.",
    version="1.0.0",
)

# ---------------------------------------------------------------------------
# Dependency singletons (created once on startup)
# ---------------------------------------------------------------------------

_orchestrator: RunbookOrchestrator | None = None


def _get_orchestrator() -> RunbookOrchestrator:
    global _orchestrator
    if _orchestrator is None:
        llm = MultiLLMConnector()
        council = CouncilOrchestrator(llm_client=None)
        reflection = ReflectionEngine()
        failure_tracker = FailureTracker()
        report_gen = ReportGenerator()
        workspace = GoogleWorkspaceConnector()

        _orchestrator = RunbookOrchestrator(
            settings=settings,
            llm_connectors=llm,
            council=council,
            reflection_engine=reflection,
            failure_tracker=failure_tracker,
            report_generator=report_gen,
            workspace_connector=workspace,
            seed_store_url=getattr(settings, "seed_store_url", "http://localhost:8001"),
            headless_api_url=settings.browser_api_base_url,
        )
    return _orchestrator


# ---------------------------------------------------------------------------
# Request / Response models
# ---------------------------------------------------------------------------


class TriggerRequest(BaseModel):
    runbook: str  # "mission1" | "mission2"
    query: str | None = None
    options: dict[str, Any] | None = None


class RunResponse(BaseModel):
    run_id: str
    runbook: str
    status: str
    started_at: str
    completed_at: str | None = None
    result: Any = None
    error: str | None = None


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@app.get("/health", tags=["system"])
async def health() -> dict:
    """Liveness probe."""
    return {"status": "ok", "service": "runbook-api"}


@app.post("/api/v1/runbook/trigger", response_model=RunResponse, tags=["runbooks"])
async def trigger_runbook(body: TriggerRequest) -> RunResponse:
    """Trigger a runbook execution and return immediately with the run ID."""
    orchestrator = _get_orchestrator()
    try:
        run = await orchestrator.trigger(
            runbook=body.runbook,
            query=body.query,
            options=body.options,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return RunResponse(**run.to_dict())


@app.get("/api/v1/runbook/runs", response_model=list[RunResponse], tags=["runbooks"])
async def list_runs(limit: int = 20) -> list[RunResponse]:
    """List recent runbook runs."""
    orchestrator = _get_orchestrator()
    runs = orchestrator.list_runs(limit=max(1, min(limit, 200)))
    return [RunResponse(**r.to_dict()) for r in runs]


@app.get("/api/v1/runbook/runs/{run_id}", response_model=RunResponse, tags=["runbooks"])
async def get_run(run_id: str) -> RunResponse:
    """Get status and result of a specific run."""
    orchestrator = _get_orchestrator()
    run = orchestrator.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail=f"Run {run_id!r} not found")
    return RunResponse(**run.to_dict())


# ---------------------------------------------------------------------------
# Entry point (for direct execution)
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("discovery.runbooks.api:app", host="0.0.0.0", port=8002, reload=False)
