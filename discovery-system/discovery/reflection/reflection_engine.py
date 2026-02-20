"""
ReflectionEngine — self-reflection system that analyses failures and drives evolution.

Runs on a configurable schedule (default: hourly) to analyse accumulated
failures, extract patterns, generate insights, and trigger the
:class:`~discovery.reflection.evolution_engine.EvolutionEngine` to improve
system behaviour.
"""

from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from discovery.logger import get_logger
from discovery.reflection.failure_tracker import FailureRecord, FailureTracker

log = get_logger(__name__)


# ---------------------------------------------------------------------------
# ReflectionSession dataclass
# ---------------------------------------------------------------------------


@dataclass
class ReflectionSession:
    """
    Represents one complete reflection cycle.

    Attributes
    ----------
    session_id:
        Unique identifier for this reflection session.
    started_at:
        UTC timestamp when this cycle started.
    completed_at:
        UTC timestamp when this cycle finished; ``None`` if still running.
    failures_analyzed:
        Number of unresolved failure records analysed.
    patterns_found:
        List of identified failure patterns (each a dict).
    evolution_triggers:
        List of trigger strings sent to the EvolutionEngine.
    insights:
        Human-readable insight strings generated during reflection.
    action_items:
        List of ``{action, priority, agent_affected, expected_improvement}``
        dicts submitted to the EvolutionEngine.
    confidence_delta:
        Change in overall system confidence since the last session.
    """

    session_id: str
    started_at: datetime
    completed_at: datetime | None = None
    failures_analyzed: int = 0
    patterns_found: list[dict] = field(default_factory=list)
    evolution_triggers: list[str] = field(default_factory=list)
    insights: list[str] = field(default_factory=list)
    action_items: list[dict] = field(default_factory=list)
    confidence_delta: float = 0.0


# ---------------------------------------------------------------------------
# ReflectionEngine
# ---------------------------------------------------------------------------


class ReflectionEngine:
    """
    Periodically reflects on accumulated failures and drives system evolution.

    Parameters
    ----------
    failure_tracker:
        :class:`~discovery.reflection.failure_tracker.FailureTracker` instance
        to source failures from.
    evolution_engine:
        :class:`~discovery.reflection.evolution_engine.EvolutionEngine` instance
        that applies learned rules.
    llm_client:
        Optional LLM client for AI-powered insight generation.  Falls back to
        rule-based analysis when ``None``.
    reflection_interval_seconds:
        How often (in seconds) the background loop triggers a reflection.
        Defaults to 3600 (one hour).
    """

    def __init__(
        self,
        failure_tracker: FailureTracker,
        evolution_engine: Any,
        llm_client: Any | None = None,
        reflection_interval_seconds: int = 3600,
    ) -> None:
        self._failure_tracker = failure_tracker
        self._evolution_engine = evolution_engine
        self._llm_client = llm_client
        self._interval = reflection_interval_seconds
        self._sessions: list[ReflectionSession] = []
        self._running = False
        self._task: asyncio.Task | None = None  # type: ignore[type-arg]

    # ------------------------------------------------------------------
    # Background loop
    # ------------------------------------------------------------------

    async def start_hourly_loop(self) -> None:
        """
        Start the background reflection loop as an asyncio task.

        The loop calls :meth:`reflect` every *reflection_interval_seconds*
        seconds.  Call :meth:`stop` to halt the loop gracefully.
        """
        if self._running:
            log.warning("reflection.loop_already_running")
            return
        self._running = True
        self._task = asyncio.create_task(self._loop(), name="reflection_loop")
        log.info(
            "reflection.loop_started",
            interval_seconds=self._interval,
        )

    def stop(self) -> None:
        """Signal the reflection loop to stop after the current cycle."""
        self._running = False
        if self._task and not self._task.done():
            self._task.cancel()
        log.info("reflection.loop_stopped")

    async def _loop(self) -> None:
        """Internal background loop body."""
        while self._running:
            try:
                await self.reflect()
            except asyncio.CancelledError:
                break
            except Exception as exc:
                log.error("reflection.loop_error", error=str(exc))
            try:
                await asyncio.sleep(self._interval)
            except asyncio.CancelledError:
                break

    # ------------------------------------------------------------------
    # Core reflection logic
    # ------------------------------------------------------------------

    async def reflect(self) -> ReflectionSession:
        """
        Run a full reflection cycle.

        Steps
        -----
        1. Gather all unresolved failures.
        2. Identify patterns (group by type, agent, query).
        3. Generate insights via LLM or rule-based analysis.
        4. Build action items from patterns.
        5. Call ``evolution_engine.evolve(action_items)``.
        6. Mark analysed failures as resolved.
        7. Store and return the :class:`ReflectionSession`.

        Returns
        -------
        ReflectionSession
        """
        session = ReflectionSession(
            session_id=str(uuid.uuid4()),
            started_at=datetime.now(timezone.utc),
        )

        log.info("reflection.cycle_started", session_id=session.session_id)

        # 1. Gather unresolved failures.
        failures = self._failure_tracker.get_failures(resolved=False)
        session.failures_analyzed = len(failures)

        if not failures:
            session.completed_at = datetime.now(timezone.utc)
            session.insights = ["No unresolved failures found — system is healthy."]
            self._sessions.append(session)
            log.info("reflection.cycle_complete_no_failures", session_id=session.session_id)
            return session

        # 2. Identify patterns.
        patterns = self._identify_patterns(failures)
        session.patterns_found = patterns

        # 3. Generate insights.
        if self._llm_client is not None:
            insights = await self._llm_insights(patterns)
        else:
            insights = self._rule_based_insights(patterns)
        session.insights = insights

        # 4. Build action items.
        action_items = self._build_action_items(patterns, insights)
        session.action_items = action_items
        session.evolution_triggers = [item["action"] for item in action_items]

        # 5. Trigger evolution.
        if action_items:
            await self._evolution_engine.evolve(action_items)

        # 6. Resolve the analysed failures.
        for failure in failures:
            self._failure_tracker.resolve_failure(
                failure.id,
                f"Resolved by reflection session {session.session_id}",
            )

        # 7. Compute confidence delta (placeholder — production would compare metrics).
        session.confidence_delta = round(min(0.05, len(action_items) * 0.01), 4)

        session.completed_at = datetime.now(timezone.utc)
        self._sessions.append(session)

        log.info(
            "reflection.cycle_complete",
            session_id=session.session_id,
            failures_analyzed=session.failures_analyzed,
            patterns=len(patterns),
            action_items=len(action_items),
        )
        return session

    # ------------------------------------------------------------------
    # Query interface
    # ------------------------------------------------------------------

    def get_recent_sessions(self, n: int = 10) -> list[ReflectionSession]:
        """
        Return the last *n* reflection sessions.

        Parameters
        ----------
        n:
            Maximum number of sessions to return.

        Returns
        -------
        list[ReflectionSession]
        """
        return self._sessions[-n:]

    def get_insights_summary(self) -> dict[str, Any]:
        """
        Return aggregated insights across all reflection sessions.

        Returns
        -------
        dict
            Keys: ``total_sessions``, ``total_failures_analyzed``,
            ``all_insights``, ``unique_insight_count``,
            ``total_action_items``, ``avg_confidence_delta``.
        """
        all_insights: list[str] = []
        total_failures = 0
        total_actions = 0
        deltas: list[float] = []

        for session in self._sessions:
            all_insights.extend(session.insights)
            total_failures += session.failures_analyzed
            total_actions += len(session.action_items)
            deltas.append(session.confidence_delta)

        return {
            "total_sessions": len(self._sessions),
            "total_failures_analyzed": total_failures,
            "all_insights": all_insights,
            "unique_insight_count": len(set(all_insights)),
            "total_action_items": total_actions,
            "avg_confidence_delta": round(sum(deltas) / len(deltas), 4) if deltas else 0.0,
        }

    # ------------------------------------------------------------------
    # Pattern identification
    # ------------------------------------------------------------------

    @staticmethod
    def _identify_patterns(failures: list[FailureRecord]) -> list[dict[str, Any]]:
        """Group failures into patterns by type and agent."""
        by_type: dict[str, list[FailureRecord]] = {}
        by_agent: dict[str, list[FailureRecord]] = {}

        for f in failures:
            by_type.setdefault(f.failure_type, []).append(f)
            if f.agent_name:
                by_agent.setdefault(f.agent_name, []).append(f)

        patterns: list[dict[str, Any]] = []

        for ftype, records in by_type.items():
            if len(records) >= 1:
                patterns.append(
                    {
                        "pattern_type": "type_cluster",
                        "failure_type": ftype,
                        "count": len(records),
                        "agents_affected": list(
                            {r.agent_name for r in records if r.agent_name}
                        ),
                        "sample_queries": [r.query[:80] for r in records[:3]],
                    }
                )

        for agent, records in by_agent.items():
            if len(records) >= 2:
                patterns.append(
                    {
                        "pattern_type": "agent_cluster",
                        "agent_name": agent,
                        "count": len(records),
                        "failure_types": list({r.failure_type for r in records}),
                    }
                )

        return patterns

    # ------------------------------------------------------------------
    # Insight generation
    # ------------------------------------------------------------------

    @staticmethod
    def _rule_based_insights(patterns: list[dict[str, Any]]) -> list[str]:
        """Generate deterministic insights without an LLM."""
        insights: list[str] = []
        for pattern in patterns:
            if pattern.get("pattern_type") == "type_cluster":
                ftype = pattern["failure_type"]
                count = pattern["count"]
                if ftype == "search_failure":
                    insights.append(
                        f"{count} search failures detected — "
                        "consider broadening query terms or switching data sources."
                    )
                elif ftype == "idea_failure":
                    insights.append(
                        f"{count} idea failures detected — "
                        "review scoring thresholds and creativity parameters."
                    )
                elif ftype == "below_benchmark":
                    insights.append(
                        f"{count} below-benchmark results — "
                        "benchmark targets may need recalibration or agent parameters tuned."
                    )
                elif ftype == "agent_failure":
                    agents = ", ".join(pattern.get("agents_affected", []))
                    insights.append(
                        f"{count} agent failures (agents: {agents or 'unknown'}) — "
                        "check agent dependencies and retry configuration."
                    )
                else:
                    insights.append(
                        f"{count} '{ftype}' failures detected — review affected components."
                    )
            elif pattern.get("pattern_type") == "agent_cluster":
                agent = pattern["agent_name"]
                count = pattern["count"]
                insights.append(
                    f"Agent '{agent}' has {count} failures — "
                    "consider adjusting its parameters or reducing its weight."
                )
        return insights or ["Failures recorded but no dominant pattern identified."]

    async def _llm_insights(self, patterns: list[dict[str, Any]]) -> list[str]:
        """Use the LLM to generate insights from patterns."""
        try:
            prompt = (
                "You are an AI system improvement analyst.\n"
                "Analyse the following failure patterns and generate 3–5 concise "
                "actionable insights as a JSON array of strings.\n\n"
                f"Patterns: {patterns}"
            )
            raw = await self._llm_client.generate_recommendations(prompt)
            import json
            import re
            match = re.search(r"\[[\s\S]+\]", raw)
            if match:
                parsed = json.loads(match.group(0))
                if isinstance(parsed, list):
                    return [str(i) for i in parsed]
        except Exception as exc:
            log.warning("reflection.llm_insights_failed", error=str(exc))
        return self._rule_based_insights(patterns)

    # ------------------------------------------------------------------
    # Action item generation
    # ------------------------------------------------------------------

    @staticmethod
    def _build_action_items(
        patterns: list[dict[str, Any]],
        insights: list[str],
    ) -> list[dict[str, Any]]:
        """Convert patterns and insights into action items for the EvolutionEngine."""
        items: list[dict[str, Any]] = []

        for pattern in patterns:
            ftype = pattern.get("failure_type", "")
            agent = (
                pattern.get("agent_name")
                or (pattern.get("agents_affected") or ["all"])[0]
            )
            count = pattern.get("count", 1)
            priority = "high" if count >= 5 else ("medium" if count >= 2 else "low")

            if ftype == "search_failure":
                items.append(
                    {
                        "action": "Expand query terms to reduce search failures",
                        "priority": priority,
                        "agent_affected": agent,
                        "expected_improvement": "Reduce search failure rate by 30%",
                    }
                )
            elif ftype == "agent_failure":
                items.append(
                    {
                        "action": f"Reduce weight for agent {agent} due to repeated failures",
                        "priority": priority,
                        "agent_affected": agent,
                        "expected_improvement": "Reduce overall failure rate",
                    }
                )
            elif ftype == "below_benchmark":
                items.append(
                    {
                        "action": "Adjust parameter thresholds to improve benchmark scores",
                        "priority": priority,
                        "agent_affected": agent,
                        "expected_improvement": "Bring scores above benchmark threshold",
                    }
                )
            elif ftype in ("idea_failure", "negative_result"):
                items.append(
                    {
                        "action": f"Boost priority for agents with {ftype} patterns",
                        "priority": priority,
                        "agent_affected": agent,
                        "expected_improvement": "Improve result quality",
                    }
                )

        return items
