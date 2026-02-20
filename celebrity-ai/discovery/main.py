"""
Universal Discovery System — Main Orchestration Entry Point.

CLI usage::

    python main.py --query "Elon Musk AI ventures" --depth 2

Runs the full discovery pipeline for a given query and prints the
generated report path.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from datetime import date
from typing import Any

from discovery.config import settings
from discovery.logger import configure_logging, get_logger

log = get_logger(__name__)


# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------

async def run_pipeline(
    query: str,
    max_depth: int = 2,
    max_urls: int = 20,
    horizon_days: int = 90,
    dry_run: bool = False,
) -> dict[str, Any]:
    """
    Execute the full end-to-end discovery pipeline.

    Parameters
    ----------
    query:
        The discovery subject / search query.
    max_depth:
        Search graph expansion depth.
    max_urls:
        Maximum URLs to crawl.
    horizon_days:
        Forecast horizon.
    dry_run:
        If True, skip external API calls (useful for testing).

    Returns
    -------
    dict
        Pipeline result including ``report_path``.
    """
    # Import agents here to avoid circular imports at module level.
    from discovery.agents.search_navigator import SearchNavigatorAgent
    from discovery.agents.crawler_scout import CrawlerScoutAgent
    from discovery.agents.data_ingestor import DataIngestorAgent
    from discovery.agents.semantic_analyzer import SemanticAnalyzerAgent
    from discovery.agents.trend_detector import TrendDetectorAgent
    from discovery.agents.strategy_synthesizer import StrategySynthesizerAgent
    from discovery.agents.simulation_orchestrator import SimulationOrchestratorAgent
    from discovery.agents.validation_gatekeeper import ValidationGatekeeperAgent
    from discovery.agents.auto_recommend_director import AutoRecommendDirectorAgent
    from discovery.agents.report_composer import ReportComposerAgent
    from discovery.governance.guardrails import GuardrailSystem

    guardrails = GuardrailSystem()
    guardrails.check_kill_switch()

    report_date = date.today().isoformat()

    log.info(
        "pipeline.start",
        query=query,
        max_depth=max_depth,
        max_urls=max_urls,
        report_date=report_date,
    )

    # ------------------------------------------------------------------
    # Stage 1: Search navigation
    # ------------------------------------------------------------------
    search_agent = SearchNavigatorAgent()
    if dry_run:
        search_result: dict[str, Any] = {
            "query": query,
            "urls": ["https://example.com/article1", "https://example.com/article2"],
            "related_queries": [],
        }
    else:
        search_result = await search_agent.run(
            {"query": query, "max_depth": max_depth, "max_urls": max_urls}
        )

    urls: list[str] = guardrails.enforce_public_data_only(search_result.get("urls", []))

    # ------------------------------------------------------------------
    # Stage 2: Crawl
    # ------------------------------------------------------------------
    crawler = CrawlerScoutAgent()
    if dry_run or not urls:
        crawl_result: dict[str, Any] = {"crawled": []}
    else:
        crawl_result = await crawler.run({"urls": urls, "date": report_date})

    # ------------------------------------------------------------------
    # Stage 3: Ingest
    # ------------------------------------------------------------------
    ingestor = DataIngestorAgent()
    ingest_result: dict[str, Any] = await ingestor.run(
        {"crawled": crawl_result.get("crawled", []), "date": report_date}
    )

    # ------------------------------------------------------------------
    # Stage 4: Semantic analysis
    # ------------------------------------------------------------------
    analyzer = SemanticAnalyzerAgent()
    analysis_result: dict[str, Any] = await analyzer.run(
        {
            "ingested": ingest_result.get("ingested", []),
            "texts": [query],  # seed with the original query
        }
    )

    # ------------------------------------------------------------------
    # Stage 5: Trend detection
    # ------------------------------------------------------------------
    trend_agent = TrendDetectorAgent()
    trend_result: dict[str, Any] = await trend_agent.run(
        {
            "time_series": [],  # extend with real time-series data if available
            "topics": analysis_result.get("topics", []),
        }
    )

    # ------------------------------------------------------------------
    # Stage 6: Strategy synthesis
    # ------------------------------------------------------------------
    strategy_agent = StrategySynthesizerAgent()
    strategy_result: dict[str, Any] = await strategy_agent.run(
        {
            "query": query,
            "entities": analysis_result.get("entities", []),
            "topics": analysis_result.get("topics", []),
            "trends": trend_result.get("trends", []),
            "signals": trend_result.get("signals", []),
        }
    )

    # ------------------------------------------------------------------
    # Stage 7: Simulation
    # ------------------------------------------------------------------
    sim_agent = SimulationOrchestratorAgent()
    simulation_result: dict[str, Any] = await sim_agent.run(
        {
            "scenarios": [
                {"name": "optimistic", "parameters": {"growth": 1.2, "adoption": 0.8}},
                {"name": "base", "parameters": {"growth": 1.0, "adoption": 0.5}},
                {"name": "pessimistic", "parameters": {"growth": 0.7, "adoption": 0.3}},
            ],
            "horizon_days": horizon_days,
        }
    )

    # ------------------------------------------------------------------
    # Stage 8: Validation
    # ------------------------------------------------------------------
    validator = ValidationGatekeeperAgent()
    # Pre-render a lightweight summary for the validator.
    preliminary_content = (
        f"# {query}\n"
        + "\n".join(
            f"- {r.get('title', '')}: {r.get('description', '')}"
            for r in strategy_result.get("recommendations", [])[:5]
        )
    )
    validation_result: dict[str, Any] = await validator.run(
        {
            "report_content": preliminary_content,
            "entities": analysis_result.get("entities", []),
            "query": query,
        }
    )

    # ------------------------------------------------------------------
    # Stage 9: Auto-recommendations
    # ------------------------------------------------------------------
    recommend_agent = AutoRecommendDirectorAgent()
    recommendations: dict[str, Any] = await recommend_agent.run(
        {
            "query": query,
            "strategy_result": strategy_result,
            "simulation_result": simulation_result,
            "trend_result": trend_result,
            "validation_result": validation_result,
        }
    )

    # ------------------------------------------------------------------
    # Stage 10: Report composition
    # ------------------------------------------------------------------
    composer = ReportComposerAgent()
    report_result: dict[str, Any] = await composer.run(
        {
            "query": query,
            "report_date": report_date,
            "search_result": search_result,
            "crawl_result": crawl_result,
            "ingest_result": ingest_result,
            "analysis_result": analysis_result,
            "trend_result": trend_result,
            "strategy_result": strategy_result,
            "simulation_result": simulation_result,
            "validation_result": validation_result,
            "recommendations": recommendations,
        }
    )

    log.info(
        "pipeline.complete",
        query=query,
        report_path=report_result.get("report_path"),
    )

    return {
        "query": query,
        "report_path": report_result.get("report_path"),
        "pdf_path": report_result.get("pdf_path"),
        "validation_status": validation_result.get("status"),
        "risk_score": simulation_result.get("risk_score"),
    }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(
        prog="discovery",
        description="Infinity Universal Discovery System",
    )
    parser.add_argument(
        "--query",
        required=True,
        help="Discovery subject / search query.",
    )
    parser.add_argument(
        "--depth",
        type=int,
        default=2,
        help="Search graph expansion depth (default: 2).",
    )
    parser.add_argument(
        "--max-urls",
        type=int,
        default=20,
        dest="max_urls",
        help="Maximum URLs to crawl (default: 20).",
    )
    parser.add_argument(
        "--horizon",
        type=int,
        default=90,
        help="Forecast horizon in days (default: 90).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        dest="dry_run",
        help="Skip external API calls (for testing).",
    )
    return parser.parse_args()


async def main() -> None:
    """Async entry point."""
    args = parse_args()
    configure_logging(settings.log_level)

    try:
        result = await run_pipeline(
            query=args.query,
            max_depth=args.depth,
            max_urls=args.max_urls,
            horizon_days=args.horizon,
            dry_run=args.dry_run,
        )
        print("\n✅ Discovery complete!")
        print(f"   Report: {result.get('report_path')}")
        if result.get("pdf_path"):
            print(f"   PDF:    {result.get('pdf_path')}")
        print(f"   Status: {result.get('validation_status', 'unknown').upper()}")
        print(f"   Risk:   {result.get('risk_score', 0.0):.2f}")

    except RuntimeError as exc:
        log.error("pipeline.runtime_error", error=str(exc))
        print(f"\n❌ Error: {exc}", file=sys.stderr)
        sys.exit(1)
    except Exception as exc:
        log.error("pipeline.unexpected_error", error=str(exc), exc_info=True)
        print(f"\n❌ Unexpected error: {exc}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    asyncio.run(main())
