"""ExpertOrganizerAgent — structures council outputs into an optimal execution plan."""

from __future__ import annotations

from typing import Any

from discovery.council.base_council_agent import BaseCouncilAgent


class ExpertOrganizerAgent(BaseCouncilAgent):
    """
    Structures all council outputs into an optimal execution plan with clear sequencing.

    This agent is designed to run last and uses ``prior_outputs`` from the orchestrator
    to assemble a concrete, sequenced execution plan.

    Output keys (in addition to standard keys):
    - ``execution_plan`` — list of ``{phase, tasks, duration, dependencies}``
    - ``critical_path`` — description of the critical path
    - ``resource_requirements`` — dict of required resource types and quantities
    - ``organizational_structure`` — recommended team structure
    - ``kpis`` — list of key performance indicators
    """

    @property
    def role(self) -> str:
        return "Expert Organizer"

    @property
    def perspective(self) -> str:
        return (
            "Structures all council outputs into an optimal execution plan "
            "with clear sequencing"
        )

    def _mock_output(self, task: dict[str, Any]) -> dict[str, Any]:
        prior: dict[str, dict] = task.get("prior_outputs", {})
        agent_count = len(prior)

        return {
            "role": self.role,
            "perspective_summary": self.perspective,
            "execution_plan": [
                {
                    "phase": "Phase 1: Validate",
                    "tasks": [
                        "Conduct 10 customer discovery interviews",
                        "Build and test landing page for demand signal",
                        "Define and document product requirements",
                        "Establish go/no-go criteria",
                    ],
                    "duration": "30 days",
                    "dependencies": [],
                },
                {
                    "phase": "Phase 2: Build",
                    "tasks": [
                        "Develop MVP with core features only",
                        "Stand up infrastructure and CI/CD pipeline",
                        "Complete compliance and security baseline",
                        "Onboard first 5 design-partner customers",
                    ],
                    "duration": "60 days",
                    "dependencies": ["Phase 1: Validate"],
                },
                {
                    "phase": "Phase 3: Launch",
                    "tasks": [
                        "Public launch with GTM campaign",
                        "Activate sales and marketing channels",
                        "Begin customer success programme",
                        "Report KPIs to stakeholders at Day 90",
                    ],
                    "duration": "30 days",
                    "dependencies": ["Phase 2: Build"],
                },
            ],
            "critical_path": (
                "Customer validation → MVP development → first 5 paying customers. "
                "Any delay in customer validation cascades to all downstream phases."
            ),
            "resource_requirements": {
                "engineers": 3,
                "product_managers": 1,
                "designer": 1,
                "sales_reps": 1,
                "marketing": 0.5,
                "compliance_advisor": 0.25,
            },
            "organizational_structure": (
                "Flat team structure reporting to founder/CEO. "
                "Engineering and product co-located for rapid iteration. "
                "Weekly all-hands for alignment across functions."
            ),
            "kpis": [
                "10 customer interviews completed by Day 30",
                "MVP shipped by Day 90",
                "5 design-partner customers by Day 90",
                "MRR target: $10K by Month 6",
                "NPS ≥ 40 after first 30 days of customer use",
                f"Council insights from {agent_count} agents fully actioned",
            ],
            "findings": [
                "Execution plan synthesised from all council perspectives",
                "Three-phase approach balances speed with risk management",
            ],
            "recommendations": [
                "Run phases in strict sequence; do not skip validation",
                "Review KPIs at each phase gate before proceeding",
            ],
            "confidence": 0.76,
            "flags": [],
        }
