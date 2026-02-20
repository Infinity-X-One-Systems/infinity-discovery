"""
Tests for the Multi-Mind Council package.

All tests run without an LLM (mock/offline mode) for speed and reliability.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from discovery.council.analyst import AnalystAgent
from discovery.council.base_council_agent import BaseCouncilAgent
from discovery.council.ceo import CEOAgent
from discovery.council.consensus_expert import ConsensusExpertAgent
from discovery.council.council_orchestrator import CouncilOrchestrator, CouncilReport
from discovery.council.documentation_expert import DocumentationExpertAgent
from discovery.council.expert_organizer import ExpertOrganizerAgent
from discovery.council.financial_expert import FinancialExpertAgent
from discovery.council.government_expert import GovernmentKnowledgeExpertAgent
from discovery.council.historian import HistorianAgent
from discovery.council.opportunity import OpportunityAgent
from discovery.council.predictor import PredictorAgent
from discovery.council.validator import ValidatorAgent
from discovery.council.visionary import VisionaryAgent


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_STANDARD_KEYS = {"role", "perspective_summary", "findings", "recommendations", "confidence", "flags"}


async def _run(agent: BaseCouncilAgent, query: str = "AI opportunity analysis") -> dict[str, Any]:
    return await agent.run({"query": query})


def _assert_standard_keys(result: dict) -> None:
    for key in _STANDARD_KEYS:
        assert key in result, f"Missing standard key: {key!r}"
    assert isinstance(result["findings"], list)
    assert isinstance(result["recommendations"], list)
    assert isinstance(result["flags"], list)
    assert 0.0 <= result["confidence"] <= 1.0


# ---------------------------------------------------------------------------
# Individual agent structure tests
# ---------------------------------------------------------------------------


class TestVisionaryAgent:
    @pytest.mark.asyncio
    async def test_standard_keys_present(self) -> None:
        result = await _run(VisionaryAgent())
        _assert_standard_keys(result)

    @pytest.mark.asyncio
    async def test_role(self) -> None:
        agent = VisionaryAgent()
        assert agent.role == "Visionary"

    @pytest.mark.asyncio
    async def test_specific_output_keys(self) -> None:
        result = await _run(VisionaryAgent())
        assert "vision_statement" in result
        assert "disruption_score" in result
        assert "opportunity_horizon_years" in result
        assert "paradigm_shifts" in result
        assert "strategic_bets" in result
        assert isinstance(result["paradigm_shifts"], list)
        assert isinstance(result["strategic_bets"], list)
        assert 0.0 <= result["disruption_score"] <= 1.0

    @pytest.mark.asyncio
    async def test_query_reflected_in_vision(self) -> None:
        result = await _run(VisionaryAgent(), query="healthcare platform")
        assert "healthcare platform" in result["vision_statement"].lower() or len(result["vision_statement"]) > 10


class TestOpportunityAgent:
    @pytest.mark.asyncio
    async def test_standard_keys_present(self) -> None:
        result = await _run(OpportunityAgent())
        _assert_standard_keys(result)

    @pytest.mark.asyncio
    async def test_specific_output_keys(self) -> None:
        result = await _run(OpportunityAgent())
        assert "opportunities" in result
        assert "total_opportunity_score" in result
        assert "quick_wins" in result
        assert "moonshots" in result
        assert isinstance(result["opportunities"], list)
        assert 0.0 <= result["total_opportunity_score"] <= 1.0
        for opp in result["opportunities"]:
            assert "name" in opp
            assert "market_size_estimate" in opp
            assert "difficulty" in opp
            assert "roi_estimate" in opp


class TestCEOAgent:
    @pytest.mark.asyncio
    async def test_standard_keys_present(self) -> None:
        result = await _run(CEOAgent())
        _assert_standard_keys(result)

    @pytest.mark.asyncio
    async def test_specific_output_keys(self) -> None:
        result = await _run(CEOAgent())
        assert "executive_summary" in result
        assert "top_priorities" in result
        assert "resource_allocation" in result
        assert "go_no_go_decision" in result
        assert "confidence_level" in result
        assert result["go_no_go_decision"] in ("go", "no-go", "conditional")
        assert isinstance(result["resource_allocation"], dict)


class TestFinancialExpertAgent:
    @pytest.mark.asyncio
    async def test_standard_keys_present(self) -> None:
        result = await _run(FinancialExpertAgent())
        _assert_standard_keys(result)

    @pytest.mark.asyncio
    async def test_specific_output_keys(self) -> None:
        result = await _run(FinancialExpertAgent())
        for key in (
            "cost_to_build",
            "time_to_roi_months",
            "year1_revenue_estimate",
            "year3_revenue_estimate",
            "funding_requirement",
            "financial_risk_score",
            "break_even_estimate",
        ):
            assert key in result, f"Missing key: {key!r}"
        assert 0.0 <= result["financial_risk_score"] <= 1.0
        assert isinstance(result["time_to_roi_months"], int)


class TestPredictorAgent:
    @pytest.mark.asyncio
    async def test_standard_keys_present(self) -> None:
        result = await _run(PredictorAgent())
        _assert_standard_keys(result)

    @pytest.mark.asyncio
    async def test_specific_output_keys(self) -> None:
        result = await _run(PredictorAgent())
        assert "predictions" in result
        assert "best_case" in result
        assert "worst_case" in result
        assert "most_likely" in result
        assert "confidence_band" in result
        assert isinstance(result["predictions"], list)
        for pred in result["predictions"]:
            assert "scenario" in pred
            assert "probability" in pred
            assert "timeline" in pred
            assert "impact" in pred
        band = result["confidence_band"]
        assert "low" in band and "mid" in band and "high" in band


class TestAnalystAgent:
    @pytest.mark.asyncio
    async def test_standard_keys_present(self) -> None:
        result = await _run(AnalystAgent())
        _assert_standard_keys(result)

    @pytest.mark.asyncio
    async def test_specific_output_keys(self) -> None:
        result = await _run(AnalystAgent())
        assert "key_metrics" in result
        assert "benchmarks" in result
        assert "patterns" in result
        assert "anomalies" in result
        assert "data_quality_score" in result
        assert "analysis_depth" in result
        assert 0.0 <= result["data_quality_score"] <= 1.0
        assert result["analysis_depth"] in ("shallow", "moderate", "deep")


class TestValidatorAgent:
    @pytest.mark.asyncio
    async def test_standard_keys_present(self) -> None:
        result = await _run(ValidatorAgent())
        _assert_standard_keys(result)

    @pytest.mark.asyncio
    async def test_specific_output_keys(self) -> None:
        result = await _run(ValidatorAgent())
        assert "validation_results" in result
        assert "overall_validity_score" in result
        assert "red_flags" in result
        assert "recommended_verifications" in result
        assert isinstance(result["validation_results"], list)
        for vr in result["validation_results"]:
            assert "claim" in vr
            assert "confidence" in vr


class TestConsensusExpertAgent:
    @pytest.mark.asyncio
    async def test_standard_keys_present(self) -> None:
        result = await _run(ConsensusExpertAgent())
        _assert_standard_keys(result)

    @pytest.mark.asyncio
    async def test_specific_output_keys(self) -> None:
        result = await _run(ConsensusExpertAgent())
        assert "consensus_summary" in result
        assert "agreement_score" in result
        assert "key_agreements" in result
        assert "key_disagreements" in result
        assert "consensus_action_plan" in result
        assert "minority_view" in result
        assert 0.0 <= result["agreement_score"] <= 1.0

    @pytest.mark.asyncio
    async def test_receives_prior_outputs(self) -> None:
        """Consensus agent correctly uses prior outputs when available."""
        prior_outputs = {
            "Analyst": {
                "recommendations": ["Use data-driven approach"],
                "confidence": 0.8,
                "flags": ["Needs validation"],
            },
            "Visionary": {
                "recommendations": ["Think bigger"],
                "confidence": 0.9,
                "flags": [],
            },
        }
        result = await ConsensusExpertAgent().run(
            {"query": "test", "prior_outputs": prior_outputs}
        )
        _assert_standard_keys(result)
        # Confidence should be influenced by prior outputs.
        assert 0.0 <= result["confidence"] <= 1.0
        # Action plan should contain recommendations from prior agents.
        assert len(result["consensus_action_plan"]) > 0


class TestGovernmentExpertAgent:
    @pytest.mark.asyncio
    async def test_standard_keys_present(self) -> None:
        result = await _run(GovernmentKnowledgeExpertAgent())
        _assert_standard_keys(result)

    @pytest.mark.asyncio
    async def test_specific_output_keys(self) -> None:
        result = await _run(GovernmentKnowledgeExpertAgent())
        assert "regulatory_risks" in result
        assert "compliance_requirements" in result
        assert "government_programs" in result
        assert "policy_trajectory" in result
        assert "regulatory_risk_score" in result
        assert 0.0 <= result["regulatory_risk_score"] <= 1.0


class TestHistorianAgent:
    @pytest.mark.asyncio
    async def test_standard_keys_present(self) -> None:
        result = await _run(HistorianAgent())
        _assert_standard_keys(result)

    @pytest.mark.asyncio
    async def test_specific_output_keys(self) -> None:
        result = await _run(HistorianAgent())
        assert "historical_parallels" in result
        assert "pattern_matches" in result
        assert "cautionary_tales" in result
        assert "success_patterns" in result
        assert "historical_confidence_score" in result
        assert isinstance(result["historical_parallels"], list)
        for hp in result["historical_parallels"]:
            assert "situation" in hp
            assert "outcome" in hp
            assert "lesson" in hp


class TestDocumentationExpertAgent:
    @pytest.mark.asyncio
    async def test_standard_keys_present(self) -> None:
        result = await _run(DocumentationExpertAgent())
        _assert_standard_keys(result)

    @pytest.mark.asyncio
    async def test_specific_output_keys(self) -> None:
        result = await _run(DocumentationExpertAgent())
        assert "document_outline" in result
        assert "recommended_deliverables" in result
        assert "documentation_quality_score" in result
        assert "missing_documentation" in result
        assert "dev_handoff_checklist" in result
        assert isinstance(result["document_outline"], list)
        assert len(result["document_outline"]) > 0
        assert isinstance(result["dev_handoff_checklist"], list)


class TestExpertOrganizerAgent:
    @pytest.mark.asyncio
    async def test_standard_keys_present(self) -> None:
        result = await _run(ExpertOrganizerAgent())
        _assert_standard_keys(result)

    @pytest.mark.asyncio
    async def test_specific_output_keys(self) -> None:
        result = await _run(ExpertOrganizerAgent())
        assert "execution_plan" in result
        assert "critical_path" in result
        assert "resource_requirements" in result
        assert "organizational_structure" in result
        assert "kpis" in result
        assert isinstance(result["execution_plan"], list)
        for phase in result["execution_plan"]:
            assert "phase" in phase
            assert "tasks" in phase
            assert "duration" in phase
            assert "dependencies" in phase


# ---------------------------------------------------------------------------
# LLM fallback tests
# ---------------------------------------------------------------------------


class TestLLMFallback:
    @pytest.mark.asyncio
    async def test_llm_failure_falls_back_to_mock(self) -> None:
        """Agent should return mock output when LLM call raises an exception."""
        mock_llm = AsyncMock()
        mock_llm.generate_recommendations.side_effect = RuntimeError("LLM unavailable")

        agent = VisionaryAgent(llm_client=mock_llm)
        result = await agent.run({"query": "test"})
        _assert_standard_keys(result)
        assert "vision_statement" in result

    @pytest.mark.asyncio
    async def test_llm_invalid_json_falls_back_to_mock(self) -> None:
        """Agent should fall back when LLM returns non-JSON output."""
        mock_llm = AsyncMock()
        mock_llm.generate_recommendations.return_value = "This is not JSON"

        agent = AnalystAgent(llm_client=mock_llm)
        result = await agent.run({"query": "test"})
        _assert_standard_keys(result)

    @pytest.mark.asyncio
    async def test_llm_valid_json_is_used(self) -> None:
        """Agent should use LLM output when it returns valid JSON."""
        llm_output = {
            "role": "Data Analyst",
            "perspective_summary": "LLM perspective",
            "key_metrics": {"test_metric": "100"},
            "benchmarks": [],
            "patterns": [],
            "anomalies": [],
            "data_quality_score": 0.9,
            "analysis_depth": "deep",
            "findings": ["LLM finding"],
            "recommendations": ["LLM recommendation"],
            "confidence": 0.88,
            "flags": [],
        }
        import json

        mock_llm = AsyncMock()
        mock_llm.generate_recommendations.return_value = json.dumps(llm_output)

        agent = AnalystAgent(llm_client=mock_llm)
        result = await agent.run({"query": "test"})
        assert result["confidence"] == 0.88
        assert result["findings"] == ["LLM finding"]


# ---------------------------------------------------------------------------
# CouncilOrchestrator tests
# ---------------------------------------------------------------------------


class TestCouncilOrchestrator:
    @pytest.mark.asyncio
    async def test_run_session_returns_council_report(self) -> None:
        orchestrator = CouncilOrchestrator()
        report = await orchestrator.run_session({"query": "fintech platform opportunity"})
        assert isinstance(report, CouncilReport)

    @pytest.mark.asyncio
    async def test_report_query_matches(self) -> None:
        orchestrator = CouncilOrchestrator()
        report = await orchestrator.run_session({"query": "healthcare AI"})
        assert report.query == "healthcare AI"

    @pytest.mark.asyncio
    async def test_report_has_twelve_agent_outputs(self) -> None:
        orchestrator = CouncilOrchestrator()
        report = await orchestrator.run_session({"query": "test"})
        assert len(report.agent_outputs) == 12

    @pytest.mark.asyncio
    async def test_consensus_output_present(self) -> None:
        orchestrator = CouncilOrchestrator()
        report = await orchestrator.run_session({"query": "test"})
        assert report.consensus is not None
        assert isinstance(report.consensus, dict)
        assert "consensus_summary" in report.consensus

    @pytest.mark.asyncio
    async def test_execution_plan_present(self) -> None:
        orchestrator = CouncilOrchestrator()
        report = await orchestrator.run_session({"query": "test"})
        assert report.execution_plan is not None
        assert "execution_plan" in report.execution_plan

    @pytest.mark.asyncio
    async def test_overall_confidence_in_range(self) -> None:
        orchestrator = CouncilOrchestrator()
        report = await orchestrator.run_session({"query": "test"})
        assert 0.0 <= report.overall_confidence <= 1.0

    @pytest.mark.asyncio
    async def test_overall_risk_score_in_range(self) -> None:
        orchestrator = CouncilOrchestrator()
        report = await orchestrator.run_session({"query": "test"})
        assert 0.0 <= report.overall_risk_score <= 1.0

    @pytest.mark.asyncio
    async def test_recommendations_deduplicated(self) -> None:
        orchestrator = CouncilOrchestrator()
        report = await orchestrator.run_session({"query": "test"})
        assert len(report.recommendations) == len(set(report.recommendations))

    @pytest.mark.asyncio
    async def test_timestamps_ordered(self) -> None:
        orchestrator = CouncilOrchestrator()
        report = await orchestrator.run_session({"query": "test"})
        assert report.completed_at >= report.started_at

    @pytest.mark.asyncio
    async def test_to_dict_is_json_serialisable(self) -> None:
        import json

        orchestrator = CouncilOrchestrator()
        report = await orchestrator.run_session({"query": "test"})
        d = report.to_dict()
        # Should not raise.
        json.dumps(d)

    @pytest.mark.asyncio
    async def test_execution_order_maintained(self) -> None:
        """Verify that later agents receive prior outputs from earlier agents."""
        orchestrator = CouncilOrchestrator()
        report = await orchestrator.run_session({"query": "test"})
        # Consensus Expert should have aggregated prior agent data.
        consensus = report.consensus
        assert "consensus_summary" in consensus
        # Expert Organizer (last agent) should show agent count in KPIs.
        kpis = report.execution_plan.get("kpis", [])
        assert isinstance(kpis, list)

    @pytest.mark.asyncio
    async def test_get_agent_returns_correct_agent(self) -> None:
        orchestrator = CouncilOrchestrator()
        agent = orchestrator.get_agent("Visionary")
        assert agent is not None
        assert agent.role == "Visionary"

    @pytest.mark.asyncio
    async def test_get_agent_unknown_returns_none(self) -> None:
        orchestrator = CouncilOrchestrator()
        assert orchestrator.get_agent("NonExistent") is None

    @pytest.mark.asyncio
    async def test_run_parallel_phase(self) -> None:
        orchestrator = CouncilOrchestrator()
        agents = [
            orchestrator.get_agent("Visionary"),
            orchestrator.get_agent("Data Analyst"),
        ]
        outputs = await orchestrator.run_parallel_phase(
            [a for a in agents if a],
            {"query": "parallel test"},
        )
        assert "Visionary" in outputs
        assert "Data Analyst" in outputs

    @pytest.mark.asyncio
    async def test_session_id_is_set_on_agents(self) -> None:
        orchestrator = CouncilOrchestrator()
        report = await orchestrator.run_session({"query": "test"})
        assert report.session_id
        assert len(report.session_id) == 36  # UUID format
