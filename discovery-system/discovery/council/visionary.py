"""VisionaryAgent — sees 10x opportunities, disruptions, and paradigm shifts."""

from __future__ import annotations

from typing import Any

from discovery.council.base_council_agent import BaseCouncilAgent


class VisionaryAgent(BaseCouncilAgent):
    """
    Identifies future trends, 10x opportunities, and paradigm shifts.

    Output keys (in addition to standard keys):
    - ``vision_statement`` — aspirational vision for the opportunity
    - ``disruption_score`` — disruption potential (0–1)
    - ``opportunity_horizon_years`` — years until the opportunity peaks
    - ``paradigm_shifts`` — list of anticipated paradigm shifts
    - ``strategic_bets`` — list of high-leverage strategic moves
    """

    @property
    def role(self) -> str:
        return "Visionary"

    @property
    def perspective(self) -> str:
        return "Sees 10x opportunities, disruptions, paradigm shifts, future state"

    def _mock_output(self, task: dict[str, Any]) -> dict[str, Any]:
        query = task.get("query", "this opportunity")
        return {
            "role": self.role,
            "perspective_summary": self.perspective,
            "vision_statement": (
                f"A transformative future where {query} redefines how people "
                "live, work, and create value at unprecedented scale."
            ),
            "disruption_score": 0.75,
            "opportunity_horizon_years": 5,
            "paradigm_shifts": [
                "Shift from product-centric to outcome-centric models",
                "AI augmentation replaces manual processes",
                "Platform economics dominate value capture",
            ],
            "strategic_bets": [
                "Own the data layer before competitors",
                "Build network effects into the core product",
                "Establish ecosystem partnerships early",
            ],
            "findings": [
                "High disruption potential identified across multiple vectors",
                "Adjacent markets present 10x amplification opportunities",
            ],
            "recommendations": [
                "Move aggressively to establish market position within 12 months",
                "Invest in platform architecture to enable future pivots",
            ],
            "confidence": 0.72,
            "flags": [],
        }
