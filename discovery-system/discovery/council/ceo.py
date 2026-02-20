"""CEOAgent — balances vision with execution and sets strategic priorities."""

from __future__ import annotations

from typing import Any

from discovery.council.base_council_agent import BaseCouncilAgent


class CEOAgent(BaseCouncilAgent):
    """
    Synthesises vision and execution reality into an executive view.

    Output keys (in addition to standard keys):
    - ``executive_summary`` — concise executive summary
    - ``top_priorities`` — ordered list of top strategic priorities
    - ``resource_allocation`` — dict mapping initiative to resource percentage
    - ``go_no_go_decision`` — ``'go'`` | ``'no-go'`` | ``'conditional'``
    - ``confidence_level`` — executive confidence (0–1)
    """

    @property
    def role(self) -> str:
        return "CEO / Executive Director"

    @property
    def perspective(self) -> str:
        return "Balances vision with execution, sets priorities, manages resources"

    def _mock_output(self, task: dict[str, Any]) -> dict[str, Any]:
        query = task.get("query", "this initiative")
        return {
            "role": self.role,
            "perspective_summary": self.perspective,
            "executive_summary": (
                f"The {query} initiative presents a compelling opportunity with "
                "manageable risk. We recommend a phased go-to-market with clear "
                "milestones and resource commitments tied to validated outcomes."
            ),
            "top_priorities": [
                "Validate product-market fit with 10 design-partner customers",
                "Secure seed funding or internal budget allocation",
                "Hire founding team across engineering and go-to-market",
                "Launch MVP within 6 months",
            ],
            "resource_allocation": {
                "product_and_engineering": 0.45,
                "sales_and_marketing": 0.30,
                "operations": 0.15,
                "research_and_development": 0.10,
            },
            "go_no_go_decision": "conditional",
            "confidence_level": 0.70,
            "findings": [
                "Opportunity size justifies resource commitment",
                "Execution risk is manageable with experienced team",
            ],
            "recommendations": [
                "Proceed with a 90-day discovery sprint before full commitment",
                "Establish measurable KPIs before scaling spend",
            ],
            "confidence": 0.70,
            "flags": ["Requires validated demand signal before full greenlight"],
        }
