"""OpportunityAgent — identifies and scores revenue opportunities and market gaps."""

from __future__ import annotations

from typing import Any

from discovery.council.base_council_agent import BaseCouncilAgent


class OpportunityAgent(BaseCouncilAgent):
    """
    Identifies revenue opportunities, market gaps, and untapped segments.

    Output keys (in addition to standard keys):
    - ``opportunities`` — list of ``{name, market_size_estimate, difficulty, roi_estimate}``
    - ``total_opportunity_score`` — aggregate opportunity score (0–1)
    - ``quick_wins`` — list of near-term, low-effort opportunities
    - ``moonshots`` — list of high-risk, high-reward opportunities
    """

    @property
    def role(self) -> str:
        return "Opportunity Analyst"

    @property
    def perspective(self) -> str:
        return "Identifies and scores revenue opportunities, market gaps, untapped segments"

    def _mock_output(self, task: dict[str, Any]) -> dict[str, Any]:
        query = task.get("query", "this market")
        return {
            "role": self.role,
            "perspective_summary": self.perspective,
            "opportunities": [
                {
                    "name": f"Core {query} platform play",
                    "market_size_estimate": "$2.5B",
                    "difficulty": "medium",
                    "roi_estimate": "3.2x in 3 years",
                },
                {
                    "name": "Adjacent vertical expansion",
                    "market_size_estimate": "$800M",
                    "difficulty": "low",
                    "roi_estimate": "2.1x in 2 years",
                },
                {
                    "name": "Enterprise licensing tier",
                    "market_size_estimate": "$1.2B",
                    "difficulty": "high",
                    "roi_estimate": "5.0x in 4 years",
                },
            ],
            "total_opportunity_score": 0.78,
            "quick_wins": [
                "Launch SMB self-serve tier within 90 days",
                "Partner with distribution channels for co-marketing",
            ],
            "moonshots": [
                "Develop AI-native vertical SaaS within the category",
                "Acquire key competitor to consolidate market share",
            ],
            "findings": [
                "Three distinct revenue streams identified with validated demand",
                "Quick-win opportunities require minimal investment",
            ],
            "recommendations": [
                "Prioritise SMB segment for initial revenue traction",
                "Build enterprise sales motion in parallel for larger deals",
            ],
            "confidence": 0.74,
            "flags": [],
        }
