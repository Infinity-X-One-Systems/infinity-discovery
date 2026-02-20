"""
CouncilOrchestrator — coordinates the twelve Multi-Mind Council agents.

Execution order
---------------
1.  Analyst           — data-first foundation
2.  Historian         — historical context
3.  Government Expert — regulatory constraints
4.  Validator         — validates incoming data / assumptions
5.  Financial Expert  — financial viability
6.  Predictor         — outcome forecasts
7.  Visionary         — long-range vision
8.  Opportunity       — revenue opportunities
9.  CEO               — executive synthesis
10. Consensus Expert  — unified consensus
11. Documentation Expert — documentation structure
12. Expert Organizer  — execution plan
"""

from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from discovery.council.analyst import AnalystAgent
from discovery.council.base_council_agent import BaseCouncilAgent
from discovery.council.ceo import CEOAgent
from discovery.council.consensus_expert import ConsensusExpertAgent
from discovery.council.documentation_expert import DocumentationExpertAgent
from discovery.council.expert_organizer import ExpertOrganizerAgent
from discovery.council.financial_expert import FinancialExpertAgent
from discovery.council.government_expert import GovernmentKnowledgeExpertAgent
from discovery.council.historian import HistorianAgent
from discovery.council.opportunity import OpportunityAgent
from discovery.council.predictor import PredictorAgent
from discovery.council.validator import ValidatorAgent
from discovery.council.visionary import VisionaryAgent
from discovery.logger import get_logger

log = get_logger(__name__)


# ---------------------------------------------------------------------------
# CouncilReport dataclass
# ---------------------------------------------------------------------------


@dataclass
class CouncilReport:
    """
    Unified report produced by a full council session.

    Attributes
    ----------
    session_id:
        Unique identifier for this council session.
    query:
        The original query/task submitted to the council.
    started_at:
        UTC timestamp when the session began.
    completed_at:
        UTC timestamp when the session finished.
    agent_outputs:
        Mapping of agent role name → raw agent output dict.
    consensus:
        Output from the :class:`~discovery.council.consensus_expert.ConsensusExpertAgent`.
    execution_plan:
        Output from the :class:`~discovery.council.expert_organizer.ExpertOrganizerAgent`.
    documentation:
        Output from the :class:`~discovery.council.documentation_expert.DocumentationExpertAgent`.
    overall_confidence:
        Mean confidence score across all twelve agents.
    overall_risk_score:
        Aggregate risk score derived from risk-bearing agents.
    recommendations:
        Deduplicated list of recommendations from all agents.
    """

    session_id: str
    query: str
    started_at: datetime
    completed_at: datetime
    agent_outputs: dict[str, dict]
    consensus: dict
    execution_plan: dict
    documentation: dict
    overall_confidence: float
    overall_risk_score: float
    recommendations: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Serialise the report to a plain Python dict (JSON-safe)."""
        return {
            "session_id": self.session_id,
            "query": self.query,
            "started_at": self.started_at.isoformat(),
            "completed_at": self.completed_at.isoformat(),
            "agent_outputs": self.agent_outputs,
            "consensus": self.consensus,
            "execution_plan": self.execution_plan,
            "documentation": self.documentation,
            "overall_confidence": self.overall_confidence,
            "overall_risk_score": self.overall_risk_score,
            "recommendations": self.recommendations,
        }


# ---------------------------------------------------------------------------
# CouncilOrchestrator
# ---------------------------------------------------------------------------


class CouncilOrchestrator:
    """
    Orchestrates all twelve council agents and produces a :class:`CouncilReport`.

    Parameters
    ----------
    llm_client:
        Optional shared :class:`~discovery.analysis.llm_client.LLMClient`.
        Passed to every agent; when ``None`` all agents operate in mock mode.
    """

    def __init__(self, llm_client: Any | None = None) -> None:
        self._llm_client = llm_client

        # Instantiate all agents in execution order.
        self._agents: list[BaseCouncilAgent] = [
            AnalystAgent(llm_client=llm_client),
            HistorianAgent(llm_client=llm_client),
            GovernmentKnowledgeExpertAgent(llm_client=llm_client),
            ValidatorAgent(llm_client=llm_client),
            FinancialExpertAgent(llm_client=llm_client),
            PredictorAgent(llm_client=llm_client),
            VisionaryAgent(llm_client=llm_client),
            OpportunityAgent(llm_client=llm_client),
            CEOAgent(llm_client=llm_client),
            ConsensusExpertAgent(llm_client=llm_client),
            DocumentationExpertAgent(llm_client=llm_client),
            ExpertOrganizerAgent(llm_client=llm_client),
        ]

        self._agent_map: dict[str, BaseCouncilAgent] = {
            agent.role: agent for agent in self._agents
        }

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def run_session(self, task: dict[str, Any]) -> CouncilReport:
        """
        Run all twelve agents in the defined execution order and return a
        :class:`CouncilReport`.

        Each agent receives the original *task* dict augmented with a
        ``prior_outputs`` key containing all previously completed outputs.

        Parameters
        ----------
        task:
            Task payload.  Should contain at least ``query``.

        Returns
        -------
        CouncilReport
        """
        session_id = str(uuid.uuid4())
        query = task.get("query", str(task))
        started_at = datetime.now(timezone.utc)

        log.info(
            "council.session_started",
            session_id=session_id,
            query=query,
            agent_count=len(self._agents),
        )

        agent_outputs: dict[str, dict] = {}

        for agent in self._agents:
            agent.council_session_id = session_id
            agent_task = {**task, "prior_outputs": dict(agent_outputs)}
            try:
                output = await agent.run(agent_task)
            except Exception as exc:
                log.error(
                    "council.agent_error",
                    session_id=session_id,
                    agent=agent.role,
                    error=str(exc),
                )
                output = {
                    "role": agent.role,
                    "error": str(exc),
                    "confidence": 0.0,
                    "findings": [],
                    "recommendations": [],
                    "flags": [f"Agent failed: {exc}"],
                }
            agent_outputs[agent.role] = output
            log.info(
                "council.agent_complete",
                session_id=session_id,
                agent=agent.role,
            )

        completed_at = datetime.now(timezone.utc)

        report = self._build_report(
            session_id=session_id,
            query=query,
            started_at=started_at,
            completed_at=completed_at,
            agent_outputs=agent_outputs,
        )

        log.info(
            "council.session_complete",
            session_id=session_id,
            duration_seconds=(completed_at - started_at).total_seconds(),
            overall_confidence=report.overall_confidence,
        )
        return report

    async def run_parallel_phase(
        self,
        agents: list[BaseCouncilAgent],
        task: dict[str, Any],
    ) -> dict[str, dict]:
        """
        Run a set of agents concurrently via :func:`asyncio.gather`.

        Parameters
        ----------
        agents:
            Subset of council agents to run in parallel.
        task:
            Shared task payload passed to every agent.

        Returns
        -------
        dict
            Mapping of agent role → output dict.
        """
        results = await asyncio.gather(
            *[agent.run(task) for agent in agents],
            return_exceptions=True,
        )
        outputs: dict[str, dict] = {}
        for agent, result in zip(agents, results):
            if isinstance(result, Exception):
                log.error(
                    "council.parallel_agent_error",
                    agent=agent.role,
                    error=str(result),
                )
                outputs[agent.role] = {
                    "role": agent.role,
                    "error": str(result),
                    "confidence": 0.0,
                    "findings": [],
                    "recommendations": [],
                    "flags": [f"Agent failed: {result}"],
                }
            else:
                outputs[agent.role] = result  # type: ignore[assignment]
        return outputs

    def get_agent(self, role_name: str) -> BaseCouncilAgent | None:
        """
        Return the agent with the given *role_name*, or ``None`` if not found.

        Parameters
        ----------
        role_name:
            Exact role string (e.g. ``'Visionary'``, ``'CEO / Executive Director'``).
        """
        return self._agent_map.get(role_name)

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _build_report(
        self,
        session_id: str,
        query: str,
        started_at: datetime,
        completed_at: datetime,
        agent_outputs: dict[str, dict],
    ) -> CouncilReport:
        """Assemble a :class:`CouncilReport` from raw agent outputs."""
        # Collect confidence scores.
        confidence_scores: list[float] = []
        risk_scores: list[float] = []
        all_recommendations: list[str] = []

        _risk_keys = ("financial_risk_score", "regulatory_risk_score", "overall_risk_score")

        for output in agent_outputs.values():
            if not isinstance(output, dict):
                continue
            score = output.get("confidence")
            if isinstance(score, (int, float)):
                confidence_scores.append(float(score))
            for rk in _risk_keys:
                rv = output.get(rk)
                if isinstance(rv, (int, float)):
                    risk_scores.append(float(rv))
            all_recommendations.extend(output.get("recommendations", []))

        overall_confidence = (
            sum(confidence_scores) / len(confidence_scores)
            if confidence_scores
            else 0.0
        )
        overall_risk = (
            sum(risk_scores) / len(risk_scores) if risk_scores else 0.5
        )

        # Deduplicate recommendations preserving order.
        seen: set[str] = set()
        unique_recs: list[str] = []
        for rec in all_recommendations:
            if rec not in seen:
                seen.add(rec)
                unique_recs.append(rec)

        consensus_output = agent_outputs.get("Consensus Expert", {})
        execution_output = agent_outputs.get("Expert Organizer", {})
        documentation_output = agent_outputs.get("Documentation Expert", {})

        return CouncilReport(
            session_id=session_id,
            query=query,
            started_at=started_at,
            completed_at=completed_at,
            agent_outputs=agent_outputs,
            consensus=consensus_output,
            execution_plan=execution_output,
            documentation=documentation_output,
            overall_confidence=round(overall_confidence, 4),
            overall_risk_score=round(overall_risk, 4),
            recommendations=unique_recs,
        )
