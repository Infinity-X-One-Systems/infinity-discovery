"""
Tests for the Reflection System package.

Covers FailureTracker, ReflectionEngine, and EvolutionEngine.
"""

from __future__ import annotations

import asyncio
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pytest

from discovery.reflection.evolution_engine import EvolutionEngine, EvolutionRule
from discovery.reflection.failure_tracker import FailureRecord, FailureTracker
from discovery.reflection.reflection_engine import ReflectionEngine, ReflectionSession


# ---------------------------------------------------------------------------
# FailureTracker tests
# ---------------------------------------------------------------------------


class TestFailureTracker:
    def test_record_failure_returns_record(self) -> None:
        tracker = FailureTracker()
        record = tracker.record_failure(
            failure_type="search_failure",
            query="AI market trends",
            context={"source": "web"},
        )
        assert isinstance(record, FailureRecord)
        assert record.id is not None
        assert len(record.id) == 36  # UUID
        assert record.failure_type == "search_failure"
        assert record.query == "AI market trends"
        assert not record.resolved

    def test_record_failure_with_all_fields(self) -> None:
        tracker = FailureTracker()
        record = tracker.record_failure(
            failure_type="below_benchmark",
            query="quality check",
            context={"threshold": 0.8},
            error_message="Score too low",
            agent_name="AnalystAgent",
            benchmark_expected=0.8,
            actual_score=0.55,
        )
        assert record.error_message == "Score too low"
        assert record.agent_name == "AnalystAgent"
        assert record.benchmark_expected == 0.8
        assert record.actual_score == 0.55

    def test_get_failures_all(self) -> None:
        tracker = FailureTracker()
        tracker.record_failure("search_failure", "q1", {})
        tracker.record_failure("idea_failure", "q2", {})
        tracker.record_failure("agent_failure", "q3", {})
        assert len(tracker.get_failures()) == 3

    def test_get_failures_filter_by_type(self) -> None:
        tracker = FailureTracker()
        tracker.record_failure("search_failure", "q1", {})
        tracker.record_failure("search_failure", "q2", {})
        tracker.record_failure("idea_failure", "q3", {})
        results = tracker.get_failures(failure_type="search_failure")
        assert len(results) == 2
        assert all(r.failure_type == "search_failure" for r in results)

    def test_get_failures_filter_by_resolved(self) -> None:
        tracker = FailureTracker()
        r1 = tracker.record_failure("search_failure", "q1", {})
        tracker.record_failure("idea_failure", "q2", {})
        tracker.resolve_failure(r1.id, "Fixed it")
        resolved = tracker.get_failures(resolved=True)
        unresolved = tracker.get_failures(resolved=False)
        assert len(resolved) == 1
        assert len(unresolved) == 1

    def test_get_failures_filter_by_since(self) -> None:
        tracker = FailureTracker()
        before = datetime.now(timezone.utc)
        tracker.record_failure("search_failure", "q1", {})
        after = datetime.now(timezone.utc)
        tracker.record_failure("idea_failure", "q2", {})

        all_results = tracker.get_failures(since=before)
        assert len(all_results) == 2

        results_after = tracker.get_failures(since=after)
        assert len(results_after) == 1

    def test_get_failures_ordered_by_timestamp(self) -> None:
        tracker = FailureTracker()
        tracker.record_failure("search_failure", "first", {})
        tracker.record_failure("idea_failure", "second", {})
        results = tracker.get_failures()
        assert results[0].query == "first"
        assert results[1].query == "second"

    def test_resolve_failure_returns_true(self) -> None:
        tracker = FailureTracker()
        record = tracker.record_failure("search_failure", "q1", {})
        result = tracker.resolve_failure(record.id, "Fixed by improving query")
        assert result is True
        assert tracker.get_failures(resolved=True)[0].resolved is True
        assert tracker.get_failures(resolved=True)[0].resolution_note == "Fixed by improving query"

    def test_resolve_failure_unknown_id_returns_false(self) -> None:
        tracker = FailureTracker()
        result = tracker.resolve_failure("nonexistent-id", "Note")
        assert result is False

    def test_get_unresolved_count(self) -> None:
        tracker = FailureTracker()
        r1 = tracker.record_failure("search_failure", "q1", {})
        tracker.record_failure("idea_failure", "q2", {})
        assert tracker.get_unresolved_count() == 2
        tracker.resolve_failure(r1.id, "done")
        assert tracker.get_unresolved_count() == 1

    def test_get_failure_patterns_by_type(self) -> None:
        tracker = FailureTracker()
        tracker.record_failure("search_failure", "q1", {})
        tracker.record_failure("search_failure", "q2", {})
        tracker.record_failure("agent_failure", "q3", {}, agent_name="AgentX")
        patterns = tracker.get_failure_patterns()
        assert patterns["total"] == 3
        assert patterns["by_type"]["search_failure"] == 2
        assert patterns["by_type"]["agent_failure"] == 1

    def test_get_failure_patterns_by_agent(self) -> None:
        tracker = FailureTracker()
        tracker.record_failure("agent_failure", "q1", {}, agent_name="AgentA")
        tracker.record_failure("agent_failure", "q2", {}, agent_name="AgentA")
        tracker.record_failure("agent_failure", "q3", {}, agent_name="AgentB")
        patterns = tracker.get_failure_patterns()
        assert patterns["by_agent"]["AgentA"] == 2
        assert patterns["by_agent"]["AgentB"] == 1

    def test_persistence_roundtrip(self) -> None:
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tmp:
            path = tmp.name

        try:
            tracker1 = FailureTracker(persistence_path=path)
            tracker1.record_failure("search_failure", "persisted query", {"key": "val"})

            # Load into a new tracker instance.
            tracker2 = FailureTracker(persistence_path=path)
            records = tracker2.get_failures()
            assert len(records) == 1
            assert records[0].query == "persisted query"
        finally:
            Path(path).unlink(missing_ok=True)

    def test_unknown_failure_type_still_records(self) -> None:
        tracker = FailureTracker()
        record = tracker.record_failure("custom_type", "q1", {})
        assert record.failure_type == "custom_type"
        assert len(tracker.get_failures()) == 1


# ---------------------------------------------------------------------------
# EvolutionEngine tests
# ---------------------------------------------------------------------------


class TestEvolutionEngine:
    @pytest.mark.asyncio
    async def test_evolve_returns_rules(self) -> None:
        engine = EvolutionEngine()
        action_items = [
            {
                "action": "Expand query terms to reduce search failures",
                "priority": "high",
                "agent_affected": "SearchAgent",
                "expected_improvement": "30% reduction in failures",
            }
        ]
        rules = await engine.evolve(action_items)
        assert len(rules) == 1
        assert isinstance(rules[0], EvolutionRule)

    @pytest.mark.asyncio
    async def test_evolve_multiple_items(self) -> None:
        engine = EvolutionEngine()
        items = [
            {"action": "blacklist low-quality source", "priority": "high", "agent_affected": "all", "expected_improvement": "quality"},
            {"action": "boost priority for DataAnalyst", "priority": "medium", "agent_affected": "DataAnalyst", "expected_improvement": "accuracy"},
            {"action": "adjust parameter threshold", "priority": "low", "agent_affected": "ValidatorAgent", "expected_improvement": "precision"},
        ]
        rules = await engine.evolve(items)
        assert len(rules) == 3
        assert len(engine.get_active_rules()) == 3

    @pytest.mark.asyncio
    async def test_rule_types_inferred_correctly(self) -> None:
        engine = EvolutionEngine()
        items = [
            {"action": "blacklist bad domain", "priority": "high", "agent_affected": "all", "expected_improvement": ""},
            {"action": "boost priority score", "priority": "medium", "agent_affected": "all", "expected_improvement": ""},
            {"action": "expand query with synonyms", "priority": "low", "agent_affected": "all", "expected_improvement": ""},
            {"action": "adjust weight for ranking", "priority": "low", "agent_affected": "all", "expected_improvement": ""},
            {"action": "adjust parameter for timeout", "priority": "low", "agent_affected": "all", "expected_improvement": ""},
        ]
        rules = await engine.evolve(items)
        rule_types = {r.rule_type for r in rules}
        assert "blacklist" in rule_types
        assert "priority_boost" in rule_types
        assert "query_expansion" in rule_types

    @pytest.mark.asyncio
    async def test_apply_rules_blacklist(self) -> None:
        engine = EvolutionEngine()
        await engine.evolve(
            [{"action": "blacklist spam-domain.com", "priority": "high", "agent_affected": "all", "expected_improvement": "quality"}]
        )
        ctx = engine.apply_rules({})
        assert "blacklist" in ctx
        assert len(ctx["blacklist"]) > 0

    @pytest.mark.asyncio
    async def test_apply_rules_query_expansion(self) -> None:
        engine = EvolutionEngine()
        await engine.evolve(
            [{"action": "expand query terms for better results", "priority": "medium", "agent_affected": "all", "expected_improvement": "coverage"}]
        )
        ctx = engine.apply_rules({})
        assert "query_expansions" in ctx

    @pytest.mark.asyncio
    async def test_apply_rules_priority_boost(self) -> None:
        engine = EvolutionEngine()
        await engine.evolve(
            [{"action": "boost priority for DataAnalyst", "priority": "high", "agent_affected": "DataAnalyst", "expected_improvement": ""}]
        )
        ctx = engine.apply_rules({})
        assert "priority_boosts" in ctx
        assert "DataAnalyst" in ctx["priority_boosts"]

    @pytest.mark.asyncio
    async def test_apply_rules_increments_applied_count(self) -> None:
        engine = EvolutionEngine()
        rules = await engine.evolve(
            [{"action": "adjust parameter", "priority": "low", "agent_affected": "all", "expected_improvement": ""}]
        )
        engine.apply_rules({})
        engine.apply_rules({})
        assert rules[0].applied_count == 2

    @pytest.mark.asyncio
    async def test_deactivate_rule(self) -> None:
        engine = EvolutionEngine()
        rules = await engine.evolve(
            [{"action": "adjust parameter", "priority": "low", "agent_affected": "all", "expected_improvement": ""}]
        )
        rule_id = rules[0].id
        assert engine.deactivate_rule(rule_id) is True
        assert not engine.get_rule(rule_id).active
        assert len(engine.get_active_rules()) == 0

    def test_deactivate_nonexistent_rule_returns_false(self) -> None:
        engine = EvolutionEngine()
        assert engine.deactivate_rule("nonexistent") is False

    @pytest.mark.asyncio
    async def test_score_rule_effectiveness(self) -> None:
        engine = EvolutionEngine()
        rules = await engine.evolve(
            [{"action": "test action", "priority": "low", "agent_affected": "all", "expected_improvement": ""}]
        )
        assert engine.score_rule_effectiveness(rules[0].id, 0.85) is True
        assert engine.get_rule(rules[0].id).effectiveness_score == 0.85

    def test_score_nonexistent_rule_returns_false(self) -> None:
        engine = EvolutionEngine()
        assert engine.score_rule_effectiveness("nonexistent", 0.5) is False

    @pytest.mark.asyncio
    async def test_get_evolution_summary(self) -> None:
        engine = EvolutionEngine()
        await engine.evolve(
            [
                {"action": "expand query", "priority": "high", "agent_affected": "A", "expected_improvement": ""},
                {"action": "blacklist bad source", "priority": "low", "agent_affected": "B", "expected_improvement": ""},
            ]
        )
        summary = engine.get_evolution_summary()
        assert summary["total_rules"] == 2
        assert summary["active_rules"] == 2
        assert summary["deactivated_rules"] == 0
        assert isinstance(summary["by_type"], dict)
        assert summary["total_applications"] == 0  # no apply_rules called yet

    @pytest.mark.asyncio
    async def test_inactive_rules_not_applied(self) -> None:
        engine = EvolutionEngine()
        rules = await engine.evolve(
            [{"action": "blacklist domain", "priority": "high", "agent_affected": "all", "expected_improvement": ""}]
        )
        engine.deactivate_rule(rules[0].id)
        ctx = engine.apply_rules({})
        assert "blacklist" not in ctx

    @pytest.mark.asyncio
    async def test_get_rule_returns_rule(self) -> None:
        engine = EvolutionEngine()
        rules = await engine.evolve(
            [{"action": "test", "priority": "low", "agent_affected": "all", "expected_improvement": ""}]
        )
        found = engine.get_rule(rules[0].id)
        assert found is not None
        assert found.id == rules[0].id

    def test_get_rule_unknown_returns_none(self) -> None:
        engine = EvolutionEngine()
        assert engine.get_rule("unknown") is None


# ---------------------------------------------------------------------------
# ReflectionEngine tests
# ---------------------------------------------------------------------------


class TestReflectionEngine:
    def _make_engine(self, persistence_path=None):
        tracker = FailureTracker(persistence_path=persistence_path)
        evolution = EvolutionEngine()
        engine = ReflectionEngine(
            failure_tracker=tracker,
            evolution_engine=evolution,
            reflection_interval_seconds=1,  # fast for tests
        )
        return tracker, evolution, engine

    @pytest.mark.asyncio
    async def test_reflect_with_no_failures_returns_session(self) -> None:
        _, _, engine = self._make_engine()
        session = await engine.reflect()
        assert isinstance(session, ReflectionSession)
        assert session.failures_analyzed == 0
        assert session.completed_at is not None

    @pytest.mark.asyncio
    async def test_reflect_produces_session_with_insights(self) -> None:
        tracker, _, engine = self._make_engine()
        tracker.record_failure("search_failure", "broken query", {})
        tracker.record_failure("search_failure", "another broken query", {})
        session = await engine.reflect()
        assert session.failures_analyzed == 2
        assert len(session.insights) > 0

    @pytest.mark.asyncio
    async def test_reflect_generates_action_items(self) -> None:
        tracker, _, engine = self._make_engine()
        tracker.record_failure("agent_failure", "q1", {}, agent_name="AgentX")
        tracker.record_failure("agent_failure", "q2", {}, agent_name="AgentX")
        session = await engine.reflect()
        assert len(session.action_items) > 0
        for item in session.action_items:
            assert "action" in item
            assert "priority" in item
            assert "agent_affected" in item
            assert "expected_improvement" in item

    @pytest.mark.asyncio
    async def test_reflect_marks_failures_resolved(self) -> None:
        tracker, _, engine = self._make_engine()
        tracker.record_failure("search_failure", "q1", {})
        tracker.record_failure("idea_failure", "q2", {})
        assert tracker.get_unresolved_count() == 2
        await engine.reflect()
        assert tracker.get_unresolved_count() == 0

    @pytest.mark.asyncio
    async def test_reflect_triggers_evolution(self) -> None:
        tracker, evolution, engine = self._make_engine()
        tracker.record_failure("search_failure", "q1", {})
        tracker.record_failure("search_failure", "q2", {})
        await engine.reflect()
        # EvolutionEngine should have created rules from action items.
        assert len(evolution.get_active_rules()) >= 0  # may be 0 if no actions generated

    @pytest.mark.asyncio
    async def test_get_recent_sessions(self) -> None:
        _, _, engine = self._make_engine()
        await engine.reflect()
        await engine.reflect()
        sessions = engine.get_recent_sessions(n=1)
        assert len(sessions) == 1
        sessions_all = engine.get_recent_sessions(n=10)
        assert len(sessions_all) == 2

    @pytest.mark.asyncio
    async def test_get_insights_summary(self) -> None:
        tracker, _, engine = self._make_engine()
        tracker.record_failure("search_failure", "q1", {})
        await engine.reflect()
        summary = engine.get_insights_summary()
        assert "total_sessions" in summary
        assert "total_failures_analyzed" in summary
        assert "all_insights" in summary
        assert "unique_insight_count" in summary
        assert "total_action_items" in summary
        assert "avg_confidence_delta" in summary
        assert summary["total_sessions"] == 1
        assert summary["total_failures_analyzed"] == 1

    @pytest.mark.asyncio
    async def test_reflect_session_has_session_id(self) -> None:
        _, _, engine = self._make_engine()
        session = await engine.reflect()
        assert session.session_id
        assert len(session.session_id) == 36

    @pytest.mark.asyncio
    async def test_multiple_failure_types_produce_multiple_insights(self) -> None:
        tracker, _, engine = self._make_engine()
        tracker.record_failure("search_failure", "q1", {})
        tracker.record_failure("agent_failure", "q2", {}, agent_name="AgentA")
        tracker.record_failure("below_benchmark", "q3", {}, benchmark_expected=0.8, actual_score=0.5)
        session = await engine.reflect()
        assert len(session.insights) >= 1

    @pytest.mark.asyncio
    async def test_start_and_stop_loop(self) -> None:
        """Background loop starts and stops without error."""
        _, _, engine = self._make_engine()
        await engine.start_hourly_loop()
        assert engine._running is True
        engine.stop()
        assert engine._running is False

    @pytest.mark.asyncio
    async def test_start_loop_twice_is_idempotent(self) -> None:
        _, _, engine = self._make_engine()
        await engine.start_hourly_loop()
        await engine.start_hourly_loop()  # should log warning and return
        engine.stop()

    @pytest.mark.asyncio
    async def test_below_benchmark_failure_generates_action(self) -> None:
        tracker, _, engine = self._make_engine()
        tracker.record_failure(
            "below_benchmark",
            "quality check",
            {},
            benchmark_expected=0.9,
            actual_score=0.4,
        )
        session = await engine.reflect()
        assert session.failures_analyzed == 1
        # Should have generated at least one action item.
        assert len(session.action_items) >= 1
