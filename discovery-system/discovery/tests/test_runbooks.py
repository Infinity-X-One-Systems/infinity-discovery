"""
Tests for runbook components.

- Mission1SeedCrawler with mocked HTTP
- Mission2 get_top_industries returns 30 industries
- RunbookOrchestrator trigger returns RunbookRun
- Scoring system integration
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from discovery.integrations.llm_connectors import MockLLMConnector
from discovery.runbooks.mission_1_seed_crawler import (
    Mission1Config,
    Mission1Result,
    Mission1SeedCrawler,
)
from discovery.runbooks.mission_2_industry_discovery import (
    Mission2IndustryDiscovery,
    _TOP_30_INDUSTRIES,
    IndustryEntry,
)
from discovery.runbooks.runbook_orchestrator import RunbookOrchestrator, RunbookRun
from discovery.scoring.benchmark_scorer import BenchmarkScorer


# ---------------------------------------------------------------------------
# Mission1SeedCrawler
# ---------------------------------------------------------------------------


def _make_crawler(llm=None, github=None, failure_tracker=None) -> Mission1SeedCrawler:
    config = Mission1Config(
        max_seeds_per_run=20,
        expansion_rounds=1,
        query_external_llms=True,
        use_github=False,  # disabled in most tests to avoid network
        keyword_expansion=True,
    )
    return Mission1SeedCrawler(
        config=config,
        headless_api_url="http://mock-headless:8080",
        seed_store_url="http://mock-seeds:8001",
        llm_connectors=llm or MockLLMConnector(),
        github_connector=github,
        failure_tracker=failure_tracker,
    )


@pytest.mark.asyncio
async def test_mission1_extract_keywords_from_text():
    crawler = _make_crawler()
    text = "artificial intelligence machine learning knowledge systems automation digital"
    keywords = crawler._extract_keywords_from_text(text)
    assert isinstance(keywords, list)
    assert "intelligence" in keywords or "artificial" in keywords or "automation" in keywords


@pytest.mark.asyncio
async def test_mission1_parse_list_response_json():
    result = Mission1SeedCrawler._parse_list_response(
        '["healthcare", "fintech", "artificial intelligence"]'
    )
    assert "healthcare" in result
    assert "fintech" in result


@pytest.mark.asyncio
async def test_mission1_parse_list_response_lines():
    result = Mission1SeedCrawler._parse_list_response(
        "- machine learning\n- cloud computing\n- data analytics"
    )
    assert len(result) >= 2


@pytest.mark.asyncio
async def test_mission1_run_with_mocked_http():
    """Full run with all HTTP mocked via patch."""
    from unittest.mock import AsyncMock, MagicMock, patch

    mock_response = MagicMock()
    mock_response.json.return_value = {"keywords": ["fintech", "blockchain"], "links": [], "text": "test"}
    mock_response.raise_for_status = MagicMock()

    seed_response = MagicMock()
    seed_response.json.return_value = {"added": 10}
    seed_response.raise_for_status = MagicMock()

    async def mock_post(url, *args, **kwargs):
        if "seeds" in url:
            return seed_response
        return mock_response

    mock_client = MagicMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    mock_client.post = AsyncMock(side_effect=mock_post)

    with patch("httpx.AsyncClient", return_value=mock_client):
        crawler = _make_crawler()
        result = await crawler.run(initial_seeds=["finance", "technology"])

    assert isinstance(result, Mission1Result)
    assert isinstance(result.started_at, datetime)
    assert isinstance(result.completed_at, datetime)
    assert isinstance(result.keywords_discovered, list)
    assert isinstance(result.urls_discovered, list)
    assert isinstance(result.expansion_rounds_completed, int)


@pytest.mark.asyncio
async def test_mission1_run_resilient_to_http_failures():
    """Run completes even when all HTTP calls fail."""
    crawler = _make_crawler()
    # All HTTP calls will fail (connection refused to mock URLs)
    result = await crawler.run(initial_seeds=["ai", "ml"])
    assert isinstance(result, Mission1Result)
    # seeds_added=0 because seed store is unavailable
    assert result.seeds_added == 0
    assert result.expansion_rounds_completed >= 0


@pytest.mark.asyncio
async def test_mission1_expand_keywords_uses_llm():
    mock_llm = MockLLMConnector()
    crawler = _make_crawler(llm=mock_llm)
    keywords = await crawler._expand_keywords(["finance", "technology"])
    # MockLLM returns text that _parse_list_response should handle
    assert isinstance(keywords, list)


# ---------------------------------------------------------------------------
# Mission2IndustryDiscovery
# ---------------------------------------------------------------------------


def _make_mission2(llm=None) -> Mission2IndustryDiscovery:
    council = MagicMock()
    council.run_session = AsyncMock(
        return_value=MagicMock(
            to_dict=lambda: {"session_id": "test", "recommendations": []},
        )
    )
    forecaster = MagicMock()
    forecaster.forecast = MagicMock(return_value={"scenarios": []})
    monte_carlo = MagicMock()
    monte_carlo.simulate = MagicMock(return_value={"mean": 0.7, "std": 0.1})
    scorer = BenchmarkScorer()
    failure_tracker = MagicMock()
    report_generator = MagicMock()
    workspace = MagicMock()
    workspace.available = False
    workspace.send_report = AsyncMock(return_value={"available": False})

    return Mission2IndustryDiscovery(
        headless_api_url="http://mock:8080",
        council=council,
        forecaster=forecaster,
        monte_carlo=monte_carlo,
        scorer=scorer,
        failure_tracker=failure_tracker,
        report_generator=report_generator,
        workspace_connector=workspace,
        llm_connectors=llm or MockLLMConnector(),
    )


def test_top_30_industries_list_length():
    """The hardcoded fallback list must have exactly 30 industries."""
    assert len(_TOP_30_INDUSTRIES) == 30


@pytest.mark.asyncio
async def test_mission2_get_top_industries_fallback_returns_30():
    """When LLM fails to return parseable data, fallback returns 30 entries."""
    m2 = _make_mission2()
    # MockLLM won't return valid JSON for the industries query;
    # the fallback list should kick in.
    industries = await m2._get_top_industries(30)
    assert len(industries) == 30
    assert all(isinstance(i, IndustryEntry) for i in industries)
    assert industries[0].name == "Technology"
    assert industries[-1].name == "Biotech & Life Sciences"


@pytest.mark.asyncio
async def test_mission2_get_sub_industries_returns_list():
    m2 = _make_mission2()
    entry = IndustryEntry(name="Technology", rank=1, market_size_usd_billions=5000, growth_rate_pct=8)
    subs = await m2._get_sub_industries(entry)
    assert isinstance(subs, list)
    assert len(subs) >= 1


@pytest.mark.asyncio
async def test_mission2_get_top_companies_returns_list():
    m2 = _make_mission2()
    companies = await m2._get_top_companies("Cloud Computing")
    assert isinstance(companies, list)
    assert len(companies) >= 1
    assert companies[0].sub_industry == "Cloud Computing"


@pytest.mark.asyncio
async def test_mission2_build_benchmark():
    from discovery.runbooks.mission_2_industry_discovery import CompanyProfile

    m2 = _make_mission2()
    companies = [
        CompanyProfile(
            name="A", industry="Tech", sub_industry="Cloud",
            analysis_scores={"user_happiness": 80, "efficiency": 70, "profitability": 90,
                             "innovation": 85, "employee_happiness": 75, "automation_level": 60,
                             "market_position": 70, "ai_readiness": 65}
        ),
        CompanyProfile(
            name="B", industry="Tech", sub_industry="Cloud",
            analysis_scores={"user_happiness": 60, "efficiency": 85, "profitability": 70,
                             "innovation": 60, "employee_happiness": 80, "automation_level": 75,
                             "market_position": 65, "ai_readiness": 70}
        ),
    ]
    benchmark = await m2._build_benchmark(companies)
    assert benchmark["user_happiness"] == 80.0  # max of 80, 60
    assert benchmark["efficiency"] == 85.0       # max of 70, 85


@pytest.mark.asyncio
async def test_mission2_identify_improvements():
    m2 = _make_mission2()
    benchmark = {k: 60.0 for k in ["user_happiness", "efficiency", "profitability",
                                     "innovation", "employee_happiness", "automation_level",
                                     "market_position", "ai_readiness"]}
    improvements = await m2._identify_improvements(benchmark)
    assert isinstance(improvements, list)
    for imp in improvements:
        assert "dimension" in imp
        assert "improvement_pct" in imp
        assert imp["target"] >= imp["current_benchmark"]


@pytest.mark.asyncio
async def test_mission2_generate_dev_handoff():
    from discovery.runbooks.mission_2_industry_discovery import SystemBlueprint

    m2 = _make_mission2()
    scorer = BenchmarkScorer()
    sc = scorer.score("Test", {k: 70.0 for k in ["user_happiness", "efficiency", "profitability",
                                                   "innovation", "employee_happiness", "automation_level",
                                                   "market_position", "ai_readiness"]})
    blueprint = SystemBlueprint(
        name="Ideal Tech System",
        based_on_companies=["Apple", "Google"],
        benchmark_scores={"user_happiness": 85, "efficiency": 80},
        improvements=[{"dimension": "efficiency", "current_benchmark": 80, "target": 96, "improvement_pct": 20}],
        improvement_pct_total=20.0,
        final_scorecard=sc,
        simulation_results=[{"iteration": 1, "result": {"mean": 0.8}}],
        prediction_results={"scenarios": []},
    )
    doc = await m2._generate_dev_handoff(blueprint)
    assert isinstance(doc, str)
    assert "Ideal Tech System" in doc
    assert "Dev Handoff" in doc
    assert "Apple" in doc
    assert "efficiency" in doc


# ---------------------------------------------------------------------------
# RunbookOrchestrator
# ---------------------------------------------------------------------------


def _make_orchestrator() -> RunbookOrchestrator:
    return RunbookOrchestrator(
        settings=MagicMock(),
        llm_connectors=MockLLMConnector(),
        council=MagicMock(),
        reflection_engine=MagicMock(),
        failure_tracker=MagicMock(),
        report_generator=MagicMock(),
        workspace_connector=MagicMock(),
        seed_store_url="http://mock-seeds:8001",
        headless_api_url="http://mock-headless:8080",
    )


@pytest.mark.asyncio
async def test_orchestrator_trigger_returns_run():
    orch = _make_orchestrator()
    run = await orch.trigger("mission1")
    assert isinstance(run, RunbookRun)
    assert run.runbook == "mission1"
    assert run.status == "pending"
    assert run.run_id is not None


@pytest.mark.asyncio
async def test_orchestrator_trigger_mission2_returns_run():
    orch = _make_orchestrator()
    run = await orch.trigger("mission2")
    assert isinstance(run, RunbookRun)
    assert run.runbook == "mission2"
    assert run.status == "pending"


@pytest.mark.asyncio
async def test_orchestrator_invalid_runbook_raises():
    orch = _make_orchestrator()
    with pytest.raises(ValueError, match="Unknown runbook"):
        await orch.trigger("mission99")


@pytest.mark.asyncio
async def test_orchestrator_get_run():
    orch = _make_orchestrator()
    run = await orch.trigger("mission1")
    fetched = orch.get_run(run.run_id)
    assert fetched is not None
    assert fetched.run_id == run.run_id


@pytest.mark.asyncio
async def test_orchestrator_get_run_nonexistent():
    orch = _make_orchestrator()
    assert orch.get_run("nonexistent-id") is None


@pytest.mark.asyncio
async def test_orchestrator_list_runs():
    orch = _make_orchestrator()
    await orch.trigger("mission1")
    await orch.trigger("mission2")
    runs = orch.list_runs(limit=10)
    assert len(runs) == 2
    assert all(isinstance(r, RunbookRun) for r in runs)


@pytest.mark.asyncio
async def test_orchestrator_trigger_mission1_convenience():
    orch = _make_orchestrator()
    run = await orch.trigger_mission1()
    assert run.runbook == "mission1"


@pytest.mark.asyncio
async def test_orchestrator_trigger_mission2_convenience():
    orch = _make_orchestrator()
    run = await orch.trigger_mission2()
    assert run.runbook == "mission2"


def test_runbook_run_to_dict():
    run = RunbookRun(
        run_id="test-id",
        runbook="mission1",
        status="completed",
        started_at=datetime.now(timezone.utc),
        completed_at=datetime.now(timezone.utc),
        result=None,
        error=None,
    )
    d = run.to_dict()
    assert d["run_id"] == "test-id"
    assert d["runbook"] == "mission1"
    assert d["status"] == "completed"
    assert "started_at" in d
    assert "completed_at" in d
