"""
StrategySynthesizerAgent — LLM-driven strategic recommendations.

Uses the LLMClient to synthesise best-to-worst action pathways from
aggregated discovery signals.
"""

from __future__ import annotations

from typing import Any

from discovery.agents.base_agent import BaseAgent
from discovery.analysis.llm_client import LLMClient
from discovery.logger import get_logger

log = get_logger(__name__)


class StrategySynthesizerAgent(BaseAgent):
    """
    Calls the LLM to produce structured strategic recommendations ranked
    from best to worst.

    Expected *task* keys
    --------------------
    - ``query`` (str): Original discovery query / subject.
    - ``entities`` (list[dict]): Extracted entities.
    - ``topics`` (list[str]): Detected topics.
    - ``trends`` (list[dict]): Trend data from TrendDetectorAgent.
    - ``signals`` (list[dict], optional): Trend breakout signals.
    - ``context`` (str, optional): Additional free-text context.
    """

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(name="StrategySynthesizerAgent", **kwargs)
        self._llm = LLMClient()

    # ------------------------------------------------------------------
    # BaseAgent interface
    # ------------------------------------------------------------------

    async def execute(self, task: dict[str, Any]) -> dict[str, Any]:
        """
        Generate strategic recommendations.

        Returns
        -------
        dict
            ``recommendations`` (list[dict]) each with keys:
            ``rank``, ``title``, ``description``, ``pathway``,
            ``confidence``, ``risk_level``.
        """
        query: str = task.get("query", "")
        entities: list[dict[str, Any]] = task.get("entities", [])
        topics: list[str] = task.get("topics", [])
        trends: list[dict[str, Any]] = task.get("trends", [])
        signals: list[dict[str, Any]] = task.get("signals", [])
        context: str = task.get("context", "")

        prompt = _build_prompt(
            query=query,
            entities=entities,
            topics=topics,
            trends=trends,
            signals=signals,
            context=context,
        )

        log.info(
            "strategy_synthesizer.llm_call",
            query=query,
            entity_count=len(entities),
            topic_count=len(topics),
        )

        raw_output = await self._llm.generate_recommendations(prompt)
        recommendations = _parse_recommendations(raw_output)

        log.info(
            "strategy_synthesizer.complete",
            recommendations=len(recommendations),
        )

        return {
            "query": query,
            "recommendations": recommendations,
            "raw_llm_output": raw_output,
        }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _build_prompt(
    query: str,
    entities: list[dict[str, Any]],
    topics: list[str],
    trends: list[dict[str, Any]],
    signals: list[dict[str, Any]],
    context: str,
) -> str:
    entity_names = [e.get("text", "") for e in entities[:20]]
    rising_topics = [
        t["label"] for t in trends if t.get("direction") == "rising"
    ][:10]

    parts = [
        f"Discovery query: {query}",
        f"Key entities: {', '.join(entity_names) or 'None identified'}",
        f"Main topics: {', '.join(topics[:10]) or 'None identified'}",
        f"Rising trends: {', '.join(rising_topics) or 'None'}",
        f"Breakout signals: {len(signals)}",
    ]
    if context:
        parts.append(f"Additional context: {context}")

    parts.append(
        "\nGenerate 5 strategic recommendations ranked from best to worst. "
        "For each provide: rank, title, description, step-by-step pathway, "
        "confidence score (0-1), risk level (low/medium/high)."
    )
    return "\n".join(parts)


def _parse_recommendations(raw: str) -> list[dict[str, Any]]:
    """
    Parse LLM free-text output into structured recommendation dicts.

    Falls back to a single raw-text recommendation if parsing fails.
    """
    import json
    import re

    # Attempt JSON block extraction first.
    json_match = re.search(r"```json\s*([\s\S]+?)\s*```", raw)
    if json_match:
        try:
            data = json.loads(json_match.group(1))
            if isinstance(data, list):
                return data
        except json.JSONDecodeError:
            pass

    # Fall back: wrap raw text.
    return [
        {
            "rank": 1,
            "title": "AI-Generated Recommendation",
            "description": raw,
            "pathway": [],
            "confidence": 0.5,
            "risk_level": "medium",
        }
    ]
