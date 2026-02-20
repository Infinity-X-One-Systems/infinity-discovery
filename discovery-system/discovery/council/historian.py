"""HistorianAgent — identifies historical parallels, patterns, and lessons."""

from __future__ import annotations

from typing import Any

from discovery.council.base_council_agent import BaseCouncilAgent


class HistorianAgent(BaseCouncilAgent):
    """
    Identifies historical parallels, lessons from past successes and failures.

    Output keys (in addition to standard keys):
    - ``historical_parallels`` — list of ``{situation, outcome, lesson}``
    - ``pattern_matches`` — list of recurring patterns across history
    - ``cautionary_tales`` — list of relevant failures to learn from
    - ``success_patterns`` — list of patterns common to successful analogues
    - ``historical_confidence_score`` — confidence based on historical data quality (0–1)
    """

    @property
    def role(self) -> str:
        return "Historian & Pattern Recognizer"

    @property
    def perspective(self) -> str:
        return "Identifies historical parallels, lessons from past successes and failures"

    def _mock_output(self, task: dict[str, Any]) -> dict[str, Any]:
        return {
            "role": self.role,
            "perspective_summary": self.perspective,
            "historical_parallels": [
                {
                    "situation": "Salesforce entering CRM market (2000)",
                    "outcome": "Dominated market by disrupting on-premise model with SaaS",
                    "lesson": "Cloud delivery and subscription pricing can unseat entrenched incumbents",
                },
                {
                    "situation": "Airbnb growth during 2009 recession",
                    "outcome": "Thrived by offering cost-effective alternatives during economic stress",
                    "lesson": "Platform businesses can accelerate during downturns if they serve affordability",
                },
                {
                    "situation": "Webvan grocery delivery collapse (2001)",
                    "outcome": "Failed due to over-investment in infrastructure before market readiness",
                    "lesson": "Prove demand before building expensive infrastructure",
                },
            ],
            "pattern_matches": [
                "Category creation followed by rapid consolidation (2–4 years)",
                "First-mover advantage eroded by better-capitalised followers without moat",
                "Network effects create winner-take-most dynamics in platform markets",
            ],
            "cautionary_tales": [
                "Pets.com: scaled before proving unit economics — burned through capital",
                "Quibi: ignored platform distribution realities of mobile-first consumption",
            ],
            "success_patterns": [
                "Start with an underserved niche and expand adjacently",
                "Build switching costs and network effects early",
                "Obsess over onboarding — retention is the real moat",
                "Raise enough capital for two learning cycles, not just one",
            ],
            "historical_confidence_score": 0.78,
            "findings": [
                "Strong historical analogues exist for this market structure",
                "Cautionary tales highlight the importance of unit economics discipline",
            ],
            "recommendations": [
                "Apply Salesforce playbook: land-and-expand with product-led growth",
                "Avoid Webvan mistake: validate demand before committing to infrastructure",
            ],
            "confidence": 0.78,
            "flags": [],
        }
