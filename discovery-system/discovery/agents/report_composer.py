"""
ReportComposerAgent — Combines all agent outputs into Markdown and PDF reports.

Delegates to ReportGenerator and saves artefacts under the dated
directory tree.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

from discovery.agents.base_agent import BaseAgent
from discovery.reports.generator import ReportGenerator
from discovery.logger import get_logger

log = get_logger(__name__)


class ReportComposerAgent(BaseAgent):
    """
    Combines all agent outputs and produces a Markdown + PDF discovery
    report, saved to ``/discovery/YYYY/MM/DD/reports/``.

    Expected *task* keys
    --------------------
    - ``query`` (str): Original discovery query / subject name.
    - ``search_result`` (dict): Output from SearchNavigatorAgent.
    - ``crawl_result`` (dict): Output from CrawlerScoutAgent.
    - ``ingest_result`` (dict): Output from DataIngestorAgent.
    - ``analysis_result`` (dict): Output from SemanticAnalyzerAgent.
    - ``trend_result`` (dict): Output from TrendDetectorAgent.
    - ``strategy_result`` (dict): Output from StrategySynthesizerAgent.
    - ``simulation_result`` (dict): Output from SimulationOrchestratorAgent.
    - ``validation_result`` (dict): Output from ValidationGatekeeperAgent.
    - ``recommendations`` (dict, optional): Output from AutoRecommendDirectorAgent.
    - ``report_date`` (str, optional): ISO date override (YYYY-MM-DD).
    """

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(name="ReportComposerAgent", **kwargs)
        self._generator = ReportGenerator()

    # ------------------------------------------------------------------
    # BaseAgent interface
    # ------------------------------------------------------------------

    async def execute(self, task: dict[str, Any]) -> dict[str, Any]:
        """
        Generate Markdown and PDF reports from aggregated agent outputs.

        Returns
        -------
        dict
            ``report_path`` (str), ``pdf_path`` (str | None),
            ``report_date`` (str), ``query`` (str).
        """
        query: str = task.get("query", "discovery_report")
        report_date_str: str = task.get("report_date", date.today().isoformat())

        combined: dict[str, Any] = {
            "query": query,
            "report_date": report_date_str,
            "search_result": task.get("search_result", {}),
            "crawl_result": task.get("crawl_result", {}),
            "ingest_result": task.get("ingest_result", {}),
            "analysis_result": task.get("analysis_result", {}),
            "trend_result": task.get("trend_result", {}),
            "strategy_result": task.get("strategy_result", {}),
            "simulation_result": task.get("simulation_result", {}),
            "validation_result": task.get("validation_result", {}),
            "recommendations": task.get("recommendations", {}),
        }

        log.info(
            "report_composer.generating",
            query=query,
            report_date=report_date_str,
        )

        try:
            result = self._generator.generate(combined)
        except Exception as exc:
            log.error(
                "report_composer.generation_failed",
                query=query,
                error=str(exc),
                exc_info=True,
            )
            raise

        log.info(
            "report_composer.complete",
            query=query,
            report_path=result.get("report_path"),
            pdf_path=result.get("pdf_path"),
        )

        return {
            "query": query,
            "report_path": result.get("report_path"),
            "pdf_path": result.get("pdf_path"),
            "report_date": report_date_str,
        }
