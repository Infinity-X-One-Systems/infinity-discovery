"""DocumentationExpertAgent — ensures findings are properly structured and deliverable."""

from __future__ import annotations

from typing import Any

from discovery.council.base_council_agent import BaseCouncilAgent


class DocumentationExpertAgent(BaseCouncilAgent):
    """
    Ensures all findings are properly documented, structured, and deliverable.

    Output keys (in addition to standard keys):
    - ``document_outline`` — ordered list of document sections
    - ``recommended_deliverables`` — list of recommended output artefacts
    - ``documentation_quality_score`` — quality of current documentation (0–1)
    - ``missing_documentation`` — list of undocumented areas
    - ``dev_handoff_checklist`` — ordered checklist for engineering handoff
    """

    @property
    def role(self) -> str:
        return "Documentation Expert"

    @property
    def perspective(self) -> str:
        return "Ensures all findings are properly documented, structured, and deliverable"

    def _mock_output(self, task: dict[str, Any]) -> dict[str, Any]:
        return {
            "role": self.role,
            "perspective_summary": self.perspective,
            "document_outline": [
                "1. Executive Summary",
                "2. Market Opportunity Analysis",
                "3. Financial Projections and Funding Plan",
                "4. Regulatory and Compliance Assessment",
                "5. Technical Architecture Overview",
                "6. Go-to-Market Strategy",
                "7. Risk Register",
                "8. 90-Day Execution Roadmap",
                "9. KPIs and Success Metrics",
                "10. Appendices (Data Sources, Assumptions)",
            ],
            "recommended_deliverables": [
                "Council Report (this document)",
                "One-page Executive Brief for stakeholders",
                "Financial Model (spreadsheet)",
                "Technical Architecture Decision Records (ADRs)",
                "Go-to-Market Playbook",
                "Risk Register and Mitigation Plan",
                "90-Day Sprint Backlog",
            ],
            "documentation_quality_score": 0.65,
            "missing_documentation": [
                "Technical architecture has not been documented",
                "Competitive landscape analysis lacks primary research citations",
                "Customer personas not yet created",
                "Data dictionary for key metrics is absent",
            ],
            "dev_handoff_checklist": [
                "Architecture Decision Records (ADRs) written for all major decisions",
                "API contracts defined and reviewed",
                "Data models documented with field descriptions",
                "Deployment and infrastructure runbook created",
                "Security threat model completed",
                "Monitoring and alerting strategy documented",
                "Onboarding guide for new engineers written",
            ],
            "findings": [
                "Documentation coverage is adequate for discovery phase",
                "Several artefacts needed before engineering handoff",
            ],
            "recommendations": [
                "Complete missing documentation before dev handoff",
                "Assign a documentation owner for each workstream",
            ],
            "confidence": 0.73,
            "flags": ["Dev handoff blocked until technical architecture is documented"],
        }
