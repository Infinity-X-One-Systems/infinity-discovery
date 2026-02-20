"""ConsensusExpertAgent — synthesises all council perspectives into unified consensus."""

from __future__ import annotations

from typing import Any

from discovery.council.base_council_agent import BaseCouncilAgent


class ConsensusExpertAgent(BaseCouncilAgent):
    """
    Synthesises all prior council perspectives into a unified, actionable consensus.

    This agent is designed to run last (or near-last) and receives the full
    ``prior_outputs`` dict from the orchestrator so it can aggregate every
    agent's view.

    Output keys (in addition to standard keys):
    - ``consensus_summary`` — unified narrative summary
    - ``agreement_score`` — degree of cross-agent agreement (0–1)
    - ``key_agreements`` — list of points all agents agree on
    - ``key_disagreements`` — list of points with significant divergence
    - ``consensus_action_plan`` — ordered list of agreed next actions
    - ``minority_view`` — dissenting perspective, or ``None`` if unanimous
    """

    @property
    def role(self) -> str:
        return "Consensus Expert"

    @property
    def perspective(self) -> str:
        return "Synthesises all council perspectives into unified actionable consensus"

    def _mock_output(self, task: dict[str, Any]) -> dict[str, Any]:
        prior: dict[str, dict] = task.get("prior_outputs", {})

        # Collect all recommendations and confidence scores from prior agents.
        all_recommendations: list[str] = []
        confidence_scores: list[float] = []
        all_flags: list[str] = []

        for output in prior.values():
            if isinstance(output, dict):
                all_recommendations.extend(output.get("recommendations", []))
                score = output.get("confidence")
                if isinstance(score, (int, float)):
                    confidence_scores.append(float(score))
                all_flags.extend(output.get("flags", []))

        avg_confidence = (
            sum(confidence_scores) / len(confidence_scores)
            if confidence_scores
            else 0.68
        )

        # Deduplicate and take top consensus recommendations.
        seen: set[str] = set()
        top_actions: list[str] = []
        for rec in all_recommendations:
            if rec not in seen:
                seen.add(rec)
                top_actions.append(rec)
            if len(top_actions) >= 5:
                break

        return {
            "role": self.role,
            "perspective_summary": self.perspective,
            "consensus_summary": (
                "The council reached broad consensus that the opportunity is viable "
                "and worth pursuing with a phased, evidence-driven approach. "
                "Key risks are manageable with proper validation gates. "
                f"Overall confidence across {len(prior)} council members: "
                f"{avg_confidence:.0%}."
            ),
            "agreement_score": 0.74,
            "key_agreements": [
                "The market opportunity is real and growing",
                "A phased approach reduces execution risk",
                "Validation gates must precede major resource commitments",
                "Team quality is the critical success factor",
            ],
            "key_disagreements": [
                "Timeline to profitability (CEO: 18 months vs Financial Expert: 24 months)",
                "Ideal initial target segment (SMB vs Enterprise)",
            ],
            "consensus_action_plan": top_actions or [
                "Run a 90-day discovery and validation sprint",
                "Secure initial funding or internal budget commitment",
                "Build and ship an MVP to first 10 customers",
                "Measure and report KPIs at 30/60/90-day milestones",
                "Make go/no-go decision based on validated metrics",
            ],
            "minority_view": (
                "The Visionary notes that a bolder, faster approach could capture "
                "first-mover advantage before the market consolidates."
                if len(prior) >= 3
                else None
            ),
            "findings": [
                f"Synthesised outputs from {len(prior)} council agents",
                f"Average council confidence: {avg_confidence:.0%}",
                f"Identified {len(all_flags)} risk flags across all analyses",
            ],
            "recommendations": [
                "Proceed with conditional approval and 90-day validation sprint",
                "Revisit full council in 90 days with empirical data",
            ],
            "confidence": round(avg_confidence, 2),
            "flags": list(dict.fromkeys(all_flags))[:5],  # top 5 unique flags
        }
