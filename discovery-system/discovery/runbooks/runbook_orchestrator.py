"""
RunbookOrchestrator — coordinates Mission 1 and Mission 2 runbooks.

Provides:
- A FastAPI-compatible trigger endpoint handler
- Status tracking per run
- Result aggregation
- Integration with reflection system
"""

from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from discovery.logger import get_logger
from discovery.runbooks.mission_1_seed_crawler import Mission1Config, Mission1SeedCrawler
from discovery.runbooks.mission_2_industry_discovery import Mission2IndustryDiscovery
from discovery.scoring.benchmark_scorer import BenchmarkScorer

log = get_logger(__name__)

_VALID_RUNBOOKS = {"mission1", "mission2"}


# ---------------------------------------------------------------------------
# RunbookRun dataclass
# ---------------------------------------------------------------------------


@dataclass
class RunbookRun:
    """Represents a single runbook execution."""

    run_id: str
    runbook: str
    status: str  # "pending" | "running" | "completed" | "failed"
    started_at: datetime
    completed_at: datetime | None = None
    result: Any = None
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "runbook": self.runbook,
            "status": self.status,
            "started_at": self.started_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "result": (
                self.result.to_dict()
                if self.result and hasattr(self.result, "to_dict")
                else self.result
            ),
            "error": self.error,
        }


# ---------------------------------------------------------------------------
# RunbookOrchestrator
# ---------------------------------------------------------------------------


class RunbookOrchestrator:
    """
    Coordinates Mission 1 and Mission 2 runbooks.

    Parameters
    ----------
    settings:
        The :class:`~discovery.config.Settings` singleton.
    llm_connectors:
        Multi-LLM connector.
    council:
        :class:`~discovery.council.council_orchestrator.CouncilOrchestrator`.
    reflection_engine:
        :class:`~discovery.reflection.reflection_engine.ReflectionEngine`.
    failure_tracker:
        :class:`~discovery.reflection.failure_tracker.FailureTracker`.
    report_generator:
        :class:`~discovery.reports.generator.ReportGenerator`.
    workspace_connector:
        :class:`~discovery.integrations.google_workspace.GoogleWorkspaceConnector`.
    seed_store_url:
        Admin API URL for the seed store.
    headless_api_url:
        Headless browser service base URL.
    """

    def __init__(
        self,
        settings: Any,
        llm_connectors: Any,
        council: Any,
        reflection_engine: Any,
        failure_tracker: Any,
        report_generator: Any,
        workspace_connector: Any,
        seed_store_url: str = "http://localhost:8001",
        headless_api_url: str = "http://localhost:8080",
    ) -> None:
        self._settings = settings
        self._llm = llm_connectors
        self._council = council
        self._reflection = reflection_engine
        self._failure_tracker = failure_tracker
        self._report_generator = report_generator
        self._workspace = workspace_connector
        self._seed_store_url = seed_store_url
        self._headless_api_url = headless_api_url
        self._scorer = BenchmarkScorer()

        # In-memory run registry: run_id -> RunbookRun
        self._runs: dict[str, RunbookRun] = {}

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def trigger(
        self,
        runbook: str,
        query: str | None = None,
        options: dict | None = None,
    ) -> RunbookRun:
        """
        Start a runbook execution.

        Parameters
        ----------
        runbook:
            ``"mission1"`` or ``"mission2"``.
        query:
            Optional context query (used for Mission 1 seeds / Mission 2 focus).
        options:
            Runbook-specific overrides dict.

        Returns
        -------
        RunbookRun
            Immediately with status ``"pending"``.
        """
        if runbook not in _VALID_RUNBOOKS:
            raise ValueError(f"Unknown runbook {runbook!r}. Must be one of {_VALID_RUNBOOKS}.")

        opts = dict(options or {})
        if query:
            opts["query"] = query

        run = RunbookRun(
            run_id=str(uuid.uuid4()),
            runbook=runbook,
            status="pending",
            started_at=datetime.now(timezone.utc),
        )
        self._runs[run.run_id] = run

        if runbook == "mission1":
            asyncio.create_task(self.run_mission1_background(run.run_id, opts))
        elif runbook == "mission2":
            asyncio.create_task(self.run_mission2_background(run.run_id, opts))

        log.info("runbook.triggered", run_id=run.run_id, runbook=runbook)
        return run

    async def trigger_mission1(self, options: dict | None = None) -> RunbookRun:
        """Convenience method: trigger Mission 1."""
        return await self.trigger("mission1", options=options)

    async def trigger_mission2(self, options: dict | None = None) -> RunbookRun:
        """Convenience method: trigger Mission 2."""
        return await self.trigger("mission2", options=options)

    def get_run(self, run_id: str) -> RunbookRun | None:
        """Return the :class:`RunbookRun` with *run_id*, or ``None``."""
        return self._runs.get(run_id)

    def list_runs(self, limit: int = 20) -> list[RunbookRun]:
        """Return the *limit* most recent runs (newest first)."""
        sorted_runs = sorted(
            self._runs.values(),
            key=lambda r: r.started_at,
            reverse=True,
        )
        return sorted_runs[:limit]

    # ------------------------------------------------------------------
    # Background tasks
    # ------------------------------------------------------------------

    async def run_mission1_background(self, run_id: str, options: dict) -> None:
        """Asyncio background task that executes Mission 1."""
        run = self._runs[run_id]
        run.status = "running"
        try:
            from discovery.integrations.github_connector import GitHubConnector

            config = Mission1Config(
                max_seeds_per_run=options.get("max_seeds_per_run", 500),
                max_depth=options.get("max_depth", 3),
                expansion_rounds=options.get("expansion_rounds", 5),
                query_external_llms=options.get("query_external_llms", True),
                use_github=options.get("use_github", True),
                keyword_expansion=options.get("keyword_expansion", True),
                interval_minutes=options.get("interval_minutes", 60),
            )
            github = GitHubConnector()
            crawler = Mission1SeedCrawler(
                config=config,
                headless_api_url=self._headless_api_url,
                seed_store_url=self._seed_store_url,
                llm_connectors=self._llm,
                github_connector=github,
                failure_tracker=self._failure_tracker,
            )
            initial_seeds = options.get("initial_seeds") or None
            result = await crawler.run(initial_seeds=initial_seeds)

            # Feed into reflection system
            if self._reflection:
                try:
                    await self._reflection.reflect(
                        {
                            "event": "mission1_completed",
                            "seeds_added": result.seeds_added,
                            "keywords": len(result.keywords_discovered),
                        }
                    )
                except Exception:
                    pass

            run.result = result
            run.status = "completed"
            run.completed_at = datetime.now(timezone.utc)
            log.info("runbook.mission1_completed", run_id=run_id, seeds=result.seeds_added)
        except Exception as exc:
            run.status = "failed"
            run.error = str(exc)
            run.completed_at = datetime.now(timezone.utc)
            log.error("runbook.mission1_failed", run_id=run_id, error=str(exc))

    async def run_mission2_background(self, run_id: str, options: dict) -> None:
        """Asyncio background task that executes Mission 2."""
        run = self._runs[run_id]
        run.status = "running"
        try:
            from discovery.prediction.forecaster import PredictionForecaster
            from discovery.prediction.monte_carlo import MonteCarloSimulator

            mission2 = Mission2IndustryDiscovery(
                headless_api_url=self._headless_api_url,
                council=self._council,
                forecaster=self._forecaster if hasattr(self, "_forecaster") else PredictionForecaster(),
                monte_carlo=self._monte_carlo if hasattr(self, "_monte_carlo") else MonteCarloSimulator(),
                scorer=self._scorer,
                failure_tracker=self._failure_tracker,
                report_generator=self._report_generator,
                workspace_connector=self._workspace,
                llm_connectors=self._llm,
            )
            top_n = options.get("top_n_industries", 30)
            result = await mission2.run(top_n_industries=top_n)

            # Feed into reflection system
            if self._reflection:
                try:
                    await self._reflection.reflect(
                        {
                            "event": "mission2_completed",
                            "industries": result.industries_analyzed,
                            "companies": result.companies_analyzed,
                        }
                    )
                except Exception:
                    pass

            run.result = result
            run.status = "completed"
            run.completed_at = datetime.now(timezone.utc)
            log.info(
                "runbook.mission2_completed",
                run_id=run_id,
                industries=result.industries_analyzed,
                companies=result.companies_analyzed,
            )
        except Exception as exc:
            run.status = "failed"
            run.error = str(exc)
            run.completed_at = datetime.now(timezone.utc)
            log.error("runbook.mission2_failed", run_id=run_id, error=str(exc))

    # ------------------------------------------------------------------
    # Lazy dependency accessors (used by background tasks)
    # ------------------------------------------------------------------

    @property
    def _forecaster(self):
        from discovery.prediction.forecaster import PredictionForecaster

        return PredictionForecaster()

    @property
    def _monte_carlo(self):
        from discovery.prediction.monte_carlo import MonteCarloSimulator

        return MonteCarloSimulator()
