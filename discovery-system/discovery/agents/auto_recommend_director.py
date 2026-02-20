"""
AutoRecommendDirectorAgent — Next-step suggestion generation.

Analyses all discovery outputs to produce a prioritised, confidence-scored
action list with risk flags.
"""

from __future__ import annotations

from typing import Any

from discovery.agents.base_agent import BaseAgent
from discovery.analysis.llm_client import LLMClient
from discovery.logger import get_logger

log = get_logger(__name__)


class AutoRecommendDirectorAgent(BaseAgent):
    """
    Generates the final prioritised next-step action list.

    Synthesises signals from strategy, simulation, trends, and validation
    outputs into a ranked set of recommendations with confidence scores
    and risk flags.

    Expected *task* keys
    --------------------
    - ``query`` (str): Discovery subject.
    - ``strategy_result`` (dict): Output from StrategySynthesizerAgent.
    - ``simulation_result`` (dict): Output from SimulationOrchestratorAgent.
    - ``trend_result`` (dict): Output from TrendDetectorAgent.
    - ``validation_result`` (dict): Output from ValidationGatekeeperAgent.
    """

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(name="AutoRecommendDirectorAgent", **kwargs)
        self._llm = LLMClient()

    # ------------------------------------------------------------------
    # BaseAgent interface
    # ------------------------------------------------------------------

    async def execute(self, task: dict[str, Any]) -> dict[str, Any]:
        """
        Generate final next-step recommendations.

        Returns
        -------
        dict
            ``actions`` (list[dict]) — each with ``priority``, ``action``,
            ``rationale``, ``confidence``, ``risk_flags``.
        """
        query: str = task.get("query", "")
        strategy: dict[str, Any] = task.get("strategy_result", {})
        simulation: dict[str, Any] = task.get("simulation_result", {})
        trends: dict[str, Any] = task.get("trend_result", {})
        validation: dict[str, Any] = task.get("validation_result", {})

        prompt = _build_prompt(
            query=query,
            strategy=strategy,
            simulation=simulation,
            trends=trends,
            validation=validation,
        )

        log.info("auto_recommend_director.llm_call", query=query)

        raw = await self._llm.generate_recommendations(prompt)
        actions = _parse_actions(
            raw=raw,
            validation_flags=validation.get("flags", []),
            risk_score=float(simulation.get("risk_score", 0.5)),
        )

        log.info("auto_recommend_director.complete", actions=len(actions))

        return {"query": query, "actions": actions, "raw_llm_output": raw}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _build_prompt(
    query: str,
    strategy: dict[str, Any],
    simulation: dict[str, Any],
    trends: dict[str, Any],
    validation: dict[str, Any],
) -> str:
    recs = strategy.get("recommendations", [])
    top_recs = "\n".join(
        f"  {r.get('rank', i+1)}. {r.get('title', '')}: {r.get('description', '')}"
        for i, r in enumerate(recs[:5])
    )
    risk_score = simulation.get("risk_score", 0.5)
    validation_status = validation.get("status", "unknown")
    flags = ", ".join(validation.get("flags", [])) or "None"
    rising = [t["label"] for t in trends.get("trends", []) if t.get("direction") == "rising"]

    return (
        f"Subject: {query}\n"
        f"Validation status: {validation_status} | Risk score: {risk_score}\n"
        f"Governance flags: {flags}\n"
        f"Rising trends: {', '.join(rising[:5]) or 'None'}\n"
        f"Top strategy recommendations:\n{top_recs}\n\n"
        "Based on the above, provide a prioritised list of 5 next-step actions. "
        "Each action must include: priority (1=highest), action (short title), "
        "rationale, confidence (0-1), risk_flags (list of strings)."
    )


def _parse_actions(
    raw: str,
    validation_flags: list[str],
    risk_score: float,
) -> list[dict[str, Any]]:
    """Parse LLM output into action dicts, falling back to a single raw entry."""
    import json
    import re

    json_match = re.search(r"```json\s*([\s\S]+?)\s*```", raw)
    if json_match:
        try:
            data = json.loads(json_match.group(1))
            if isinstance(data, list):
                return data
        except json.JSONDecodeError:
            pass

    # Fallback.
    return [
        {
            "priority": 1,
            "action": "Review discovery report",
            "rationale": raw,
            "confidence": max(0.0, 1.0 - risk_score),
            "risk_flags": validation_flags,
        }
    ]
