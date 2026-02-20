"""
Tests for agents/base_agent.py and key concrete agents
(with all external calls mocked).
"""

from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from discovery.agents.base_agent import AgentStatus, BaseAgent
from discovery.agents.trend_detector import TrendDetectorAgent
from discovery.agents.simulation_orchestrator import SimulationOrchestratorAgent
from discovery.agents.validation_gatekeeper import ValidationGatekeeperAgent


# ---------------------------------------------------------------------------
# Concrete stub for BaseAgent (abstract)
# ---------------------------------------------------------------------------


class StubAgent(BaseAgent):
    """Minimal concrete agent for testing BaseAgent behaviour."""

    async def execute(self, task: dict[str, Any]) -> dict[str, Any]:
        if task.get("raise"):
            raise ValueError("deliberate error")
        return {"result": "ok", "echo": task.get("value")}


class FailingStubAgent(BaseAgent):
    """Agent that always raises a transient error."""

    RETRYABLE_EXCEPTIONS = (ValueError,)

    async def execute(self, task: dict[str, Any]) -> dict[str, Any]:
        raise ValueError("always fails")


# ---------------------------------------------------------------------------
# BaseAgent tests
# ---------------------------------------------------------------------------


class TestBaseAgent:
    @pytest.mark.asyncio
    async def test_run_returns_result(self) -> None:
        agent = StubAgent()
        result = await agent.run({"value": "hello"})
        assert result["result"] == "ok"
        assert result["echo"] == "hello"

    @pytest.mark.asyncio
    async def test_status_done_after_success(self) -> None:
        agent = StubAgent()
        await agent.run({"value": 42})
        assert agent.status == AgentStatus.DONE

    @pytest.mark.asyncio
    async def test_status_failed_on_exception(self) -> None:
        agent = StubAgent()
        with pytest.raises(ValueError):
            await agent.run({"raise": True})
        assert agent.status == AgentStatus.FAILED

    @pytest.mark.asyncio
    async def test_task_id_is_uuid(self) -> None:
        import uuid

        agent = StubAgent()
        await agent.run({})
        # Should be a valid UUID string.
        uuid.UUID(agent.task_id)

    @pytest.mark.asyncio
    async def test_status_starts_pending(self) -> None:
        agent = StubAgent()
        assert agent.status == AgentStatus.PENDING

    @pytest.mark.asyncio
    async def test_retry_exhausted_raises(self) -> None:
        agent = FailingStubAgent(max_retries=2, retry_min_wait=0.01, retry_max_wait=0.05)
        with pytest.raises(ValueError, match="always fails"):
            await agent.run({})
        assert agent.status == AgentStatus.FAILED

    def test_repr(self) -> None:
        agent = StubAgent(name="MyAgent")
        r = repr(agent)
        assert "MyAgent" in r
        assert "pending" in r


# ---------------------------------------------------------------------------
# TrendDetectorAgent tests
# ---------------------------------------------------------------------------


class TestTrendDetectorAgent:
    @pytest.mark.asyncio
    async def test_empty_time_series(self) -> None:
        agent = TrendDetectorAgent()
        result = await agent.run({"time_series": [], "topics": []})
        assert result["trends"] == []
        assert result["breakouts"] == []
        assert result["signals"] == []

    @pytest.mark.asyncio
    async def test_rising_trend_detected(self) -> None:
        ts = [
            {"ts": f"2024-01-{i+1:02d}", "value": float(i * 10), "label": "topic_a"}
            for i in range(10)
        ]
        agent = TrendDetectorAgent()
        result = await agent.run({"time_series": ts})
        trends = result["trends"]
        assert len(trends) == 1
        assert trends[0]["direction"] == "rising"

    @pytest.mark.asyncio
    async def test_falling_trend_detected(self) -> None:
        ts = [
            {"ts": f"2024-01-{i+1:02d}", "value": float(100 - i * 10), "label": "topic_b"}
            for i in range(10)
        ]
        agent = TrendDetectorAgent()
        result = await agent.run({"time_series": ts})
        trends = result["trends"]
        assert trends[0]["direction"] == "falling"

    @pytest.mark.asyncio
    async def test_breakout_detected(self) -> None:
        # Insert a clear outlier.
        ts = [{"ts": f"2024-01-{i+1:02d}", "value": 1.0, "label": "sig"} for i in range(9)]
        ts.append({"ts": "2024-01-10", "value": 100.0, "label": "sig"})
        agent = TrendDetectorAgent()
        result = await agent.run({"time_series": ts, "sensitivity": 1.5})
        assert len(result["breakouts"]) > 0

    @pytest.mark.asyncio
    async def test_topics_added_as_signals(self) -> None:
        ts = [
            {"ts": f"2024-01-{i+1:02d}", "value": float(i), "label": "t"}
            for i in range(5)
        ]
        agent = TrendDetectorAgent()
        result = await agent.run({"time_series": ts, "topics": ["AI", "fintech"]})
        signal_labels = [s["label"] for s in result["signals"]]
        assert "AI" in signal_labels
        assert "fintech" in signal_labels


# ---------------------------------------------------------------------------
# SimulationOrchestratorAgent tests
# ---------------------------------------------------------------------------


class TestSimulationOrchestratorAgent:
    @pytest.mark.asyncio
    async def test_default_scenario_when_empty(self) -> None:
        agent = SimulationOrchestratorAgent()
        result = await agent.run({"scenarios": []})
        assert "scenario_results" in result
        assert "risk_score" in result
        assert 0.0 <= result["risk_score"] <= 1.0

    @pytest.mark.asyncio
    async def test_multiple_scenarios(self) -> None:
        scenarios = [
            {"name": "optimistic", "parameters": {"growth": 1.5}},
            {"name": "pessimistic", "parameters": {"growth": 0.5}},
        ]
        agent = SimulationOrchestratorAgent()
        result = await agent.run({"scenarios": scenarios, "iterations": 100})
        assert len(result["scenario_results"]) == 2
        names = [r["name"] for r in result["scenario_results"]]
        assert "optimistic" in names
        assert "pessimistic" in names

    @pytest.mark.asyncio
    async def test_confidence_bands_present(self) -> None:
        agent = SimulationOrchestratorAgent()
        result = await agent.run(
            {"scenarios": [{"name": "base", "parameters": {"x": 1.0}}], "iterations": 50}
        )
        bands = result["confidence_bands"]
        assert "p5" in bands
        assert "p50" in bands
        assert "p95" in bands


# ---------------------------------------------------------------------------
# ValidationGatekeeperAgent tests
# ---------------------------------------------------------------------------


class TestValidationGatekeeperAgent:
    @pytest.mark.asyncio
    async def test_clean_content_validates(self) -> None:
        agent = ValidationGatekeeperAgent()
        result = await agent.run(
            {
                "report_content": (
                    "# Test Report\n\n## Summary\n\n"
                    "This is a clean report with proper structure and no PII."
                ),
                "query": "test",
            }
        )
        assert "status" in result
        assert "risk_score" in result
        assert 0.0 <= result["risk_score"] <= 1.0

    @pytest.mark.asyncio
    async def test_pii_content_flagged(self) -> None:
        agent = ValidationGatekeeperAgent()
        result = await agent.run(
            {
                "report_content": (
                    "# Report\n\n## Summary\n\n"
                    "The subject SSN is 123-45-6789."
                ),
                "query": "test",
            }
        )
        assert result["status"] == "flagged"
        assert len(result["flags"]) > 0

    @pytest.mark.asyncio
    async def test_empty_content_flagged(self) -> None:
        agent = ValidationGatekeeperAgent()
        result = await agent.run({"report_content": "", "query": "test"})
        assert len(result["flags"]) > 0

    @pytest.mark.asyncio
    async def test_result_has_required_keys(self) -> None:
        agent = ValidationGatekeeperAgent()
        result = await agent.run(
            {
                "report_content": "# R\n\n## S\n\nOK.",
                "query": "q",
            }
        )
        for key in ("status", "flags", "risk_score", "passed", "details"):
            assert key in result
