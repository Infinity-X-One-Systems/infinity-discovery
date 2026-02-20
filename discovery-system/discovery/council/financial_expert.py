"""FinancialExpertAgent — analyses financial viability, ROI, and funding requirements."""

from __future__ import annotations

from typing import Any

from discovery.council.base_council_agent import BaseCouncilAgent


class FinancialExpertAgent(BaseCouncilAgent):
    """
    Analyses financial viability, cost structures, and funding requirements.

    Output keys (in addition to standard keys):
    - ``cost_to_build`` — estimated build cost (string with currency)
    - ``time_to_roi_months`` — months until positive ROI
    - ``year1_revenue_estimate`` — Year 1 revenue estimate (string)
    - ``year3_revenue_estimate`` — Year 3 revenue estimate (string)
    - ``funding_requirement`` — total funding needed (string)
    - ``financial_risk_score`` — financial risk (0–1)
    - ``break_even_estimate`` — description of break-even point
    """

    @property
    def role(self) -> str:
        return "Financial Expert"

    @property
    def perspective(self) -> str:
        return "Analyses financial viability, ROI, cost structures, funding requirements"

    def _mock_output(self, task: dict[str, Any]) -> dict[str, Any]:
        return {
            "role": self.role,
            "perspective_summary": self.perspective,
            "cost_to_build": "$350K–$600K",
            "time_to_roi_months": 18,
            "year1_revenue_estimate": "$500K",
            "year3_revenue_estimate": "$3.2M",
            "funding_requirement": "$750K seed round",
            "financial_risk_score": 0.42,
            "break_even_estimate": "~14 months post-launch at 120 paying customers",
            "findings": [
                "Unit economics are favourable above 100 customers",
                "CAC payback period estimated at 9 months",
                "Gross margins expected at 68% at scale",
            ],
            "recommendations": [
                "Raise seed capital before hiring sales team",
                "Implement usage-based pricing to lower initial CAC barrier",
                "Target annualised contracts to improve cash-flow predictability",
            ],
            "confidence": 0.68,
            "flags": ["Revenue projections assume 15% monthly growth; validate assumptions"],
        }
