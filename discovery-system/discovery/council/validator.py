"""ValidatorAgent — validates assumptions, facts, and logical consistency."""

from __future__ import annotations

from typing import Any

from discovery.council.base_council_agent import BaseCouncilAgent


class ValidatorAgent(BaseCouncilAgent):
    """
    Validates assumptions, facts, data sources, and logical consistency.

    Output keys (in addition to standard keys):
    - ``validation_results`` — list of ``{claim, valid, confidence, source}``
    - ``overall_validity_score`` — aggregate validity score (0–1)
    - ``red_flags`` — list of high-risk unvalidated claims
    - ``recommended_verifications`` — list of additional checks needed
    """

    @property
    def role(self) -> str:
        return "Validator"

    @property
    def perspective(self) -> str:
        return "Validates assumptions, facts, data sources, logical consistency"

    def _mock_output(self, task: dict[str, Any]) -> dict[str, Any]:
        return {
            "role": self.role,
            "perspective_summary": self.perspective,
            "validation_results": [
                {
                    "claim": "Market is growing at 22% CAGR",
                    "valid": True,
                    "confidence": 0.80,
                    "source": "Gartner 2023 Market Report (estimated)",
                },
                {
                    "claim": "CAC payback period is 9 months",
                    "valid": None,
                    "confidence": 0.50,
                    "source": "Internal assumption — requires validation",
                },
                {
                    "claim": "Enterprise deals have 3x longer sales cycles",
                    "valid": True,
                    "confidence": 0.85,
                    "source": "Industry benchmark data",
                },
                {
                    "claim": "Gross margins will reach 68% at scale",
                    "valid": None,
                    "confidence": 0.60,
                    "source": "Financial model assumption — sensitivity test needed",
                },
            ],
            "overall_validity_score": 0.68,
            "red_flags": [
                "Revenue growth rate assumes no new competitor entries",
                "CAC estimates have not been tested in market",
            ],
            "recommended_verifications": [
                "Conduct 10 customer discovery interviews to validate pain points",
                "Run a 30-day paid acquisition experiment to measure real CAC",
                "Obtain independent market size validation from analyst report",
            ],
            "findings": [
                "Core market assumptions are plausible but require empirical validation",
                "Financial projections contain sensitive assumptions that could break the model",
            ],
            "recommendations": [
                "Run a validation sprint before committing full resources",
                "Establish clear go/no-go criteria tied to validation outcomes",
            ],
            "confidence": 0.65,
            "flags": [
                "Two critical assumptions remain unvalidated",
                "Revenue model sensitivity not yet stress-tested",
            ],
        }
