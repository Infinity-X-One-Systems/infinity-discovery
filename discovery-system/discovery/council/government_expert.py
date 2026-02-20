"""GovernmentKnowledgeExpertAgent — regulatory landscape, compliance, and policy trends."""

from __future__ import annotations

from typing import Any

from discovery.council.base_council_agent import BaseCouncilAgent


class GovernmentKnowledgeExpertAgent(BaseCouncilAgent):
    """
    Analyses the regulatory landscape, compliance requirements, and policy trends.

    Output keys (in addition to standard keys):
    - ``regulatory_risks`` — list of regulatory risks
    - ``compliance_requirements`` — list of required compliance frameworks
    - ``government_programs`` — list of relevant government programmes/incentives
    - ``policy_trajectory`` — direction policy is heading
    - ``regulatory_risk_score`` — overall regulatory risk (0–1)
    """

    @property
    def role(self) -> str:
        return "Government & Regulatory Expert"

    @property
    def perspective(self) -> str:
        return (
            "Analyses regulatory landscape, compliance requirements, "
            "government data, policy trends"
        )

    def _mock_output(self, task: dict[str, Any]) -> dict[str, Any]:
        return {
            "role": self.role,
            "perspective_summary": self.perspective,
            "regulatory_risks": [
                "Data privacy regulations (GDPR/CCPA) impose strict data-handling requirements",
                "AI-specific legislation emerging in EU and US — monitor actively",
                "Consumer protection laws require transparent pricing and terms",
            ],
            "compliance_requirements": [
                "SOC 2 Type II certification for enterprise customers",
                "GDPR compliance for EU data subjects",
                "CCPA compliance for California users",
                "Accessibility standards (WCAG 2.1 AA) for public-facing interfaces",
            ],
            "government_programs": [
                "SBIR/STTR grants available for qualifying technology development",
                "R&D tax credits applicable to qualifying engineering activities",
                "Export promotion programmes for international expansion",
            ],
            "policy_trajectory": (
                "Regulatory pressure on tech companies is increasing globally. "
                "AI governance frameworks are actively being developed. "
                "Data localisation requirements may impact architecture decisions "
                "for international expansion."
            ),
            "regulatory_risk_score": 0.38,
            "findings": [
                "No blocking regulatory issues identified for initial market entry",
                "Compliance investment estimated at $50K–$100K in Year 1",
            ],
            "recommendations": [
                "Engage a compliance advisor before handling sensitive data at scale",
                "Build compliance controls into architecture from day one",
                "Monitor EU AI Act developments — likely to affect roadmap",
            ],
            "confidence": 0.71,
            "flags": ["International expansion will trigger additional compliance requirements"],
        }
