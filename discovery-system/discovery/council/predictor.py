"""PredictorAgent — forecasts outcomes with confidence intervals using data patterns."""

from __future__ import annotations

from typing import Any

from discovery.council.base_council_agent import BaseCouncilAgent


class PredictorAgent(BaseCouncilAgent):
    """
    Uses data patterns and trends to forecast outcomes with probability bands.

    Output keys (in addition to standard keys):
    - ``predictions`` — list of ``{scenario, probability, timeline, impact}``
    - ``best_case`` — best-case scenario description
    - ``worst_case`` — worst-case scenario description
    - ``most_likely`` — most probable scenario description
    - ``confidence_band`` — dict with ``low``, ``mid``, ``high`` confidence values
    """

    @property
    def role(self) -> str:
        return "Predictor / Futurist"

    @property
    def perspective(self) -> str:
        return "Uses data patterns and trends to forecast outcomes with confidence intervals"

    def _mock_output(self, task: dict[str, Any]) -> dict[str, Any]:
        query = task.get("query", "this initiative")
        return {
            "role": self.role,
            "perspective_summary": self.perspective,
            "predictions": [
                {
                    "scenario": "Strong market adoption",
                    "probability": 0.35,
                    "timeline": "12–18 months",
                    "impact": "High — captures 8–12% market share",
                },
                {
                    "scenario": "Moderate growth with niche dominance",
                    "probability": 0.45,
                    "timeline": "18–30 months",
                    "impact": "Medium — establishes profitable niche at 3–5% share",
                },
                {
                    "scenario": "Market timing misalignment",
                    "probability": 0.20,
                    "timeline": "24–36 months",
                    "impact": "Low — requires pivot or extended runway",
                },
            ],
            "best_case": (
                f"{query} achieves category leadership with 10%+ market share "
                "within 24 months and $5M ARR by Year 2."
            ),
            "worst_case": (
                "Market adoption is slower than expected; the initiative requires "
                "a pivot or additional 12 months of runway."
            ),
            "most_likely": (
                "Steady growth with a profitable niche; $2–3M ARR by Year 3 "
                "with clear path to profitability."
            ),
            "confidence_band": {"low": 0.55, "mid": 0.70, "high": 0.85},
            "findings": [
                "Historical analogues suggest 18-month adoption curve is realistic",
                "Market timing indicators are positive for the next 6–12 months",
            ],
            "recommendations": [
                "Plan for most-likely scenario; stress-test against worst case",
                "Build 18-month runway to survive timing variance",
            ],
            "confidence": 0.66,
            "flags": ["Prediction accuracy limited without proprietary market data"],
        }
