"""
ValidationGatekeeperAgent — TAP Protocol, 21 Laws, and legal risk validation.

Acts as the final compliance gate before reports are published.
"""

from __future__ import annotations

from typing import Any

from discovery.agents.base_agent import BaseAgent
from discovery.governance.validator import GovernanceValidator, ValidationResult
from discovery.logger import get_logger

log = get_logger(__name__)


class ValidationGatekeeperAgent(BaseAgent):
    """
    Validates all discovery outputs against the TAP Protocol, 21 Laws,
    110% Protocol, and legal risk thresholds.

    Expected *task* keys
    --------------------
    - ``report_content`` (str): Rendered Markdown report to validate.
    - ``entities`` (list[dict], optional): Extracted entities.
    - ``query`` (str, optional): Original query for context.
    - ``metadata`` (dict, optional): Arbitrary metadata to include.
    """

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(name="ValidationGatekeeperAgent", **kwargs)
        self._validator = GovernanceValidator()

    # ------------------------------------------------------------------
    # BaseAgent interface
    # ------------------------------------------------------------------

    async def execute(self, task: dict[str, Any]) -> dict[str, Any]:
        """
        Run full governance validation on discovery outputs.

        Returns
        -------
        dict
            ``status`` ("validated" | "flagged"),
            ``flags`` (list[str]),
            ``risk_score`` (float 0–1),
            ``details`` (dict).
        """
        report_content: str = task.get("report_content", "")
        entities: list[dict[str, Any]] = task.get("entities", [])
        query: str = task.get("query", "")
        metadata: dict[str, Any] = task.get("metadata", {})

        log.info(
            "validation_gatekeeper.start",
            query=query,
            content_length=len(report_content),
            entity_count=len(entities),
        )

        result: ValidationResult = self._validator.validate(
            content=report_content,
            entities=entities,
            metadata={**metadata, "query": query},
        )

        status = "validated" if result.passed else "flagged"

        log.info(
            "validation_gatekeeper.complete",
            status=status,
            risk_score=result.risk_score,
            flags=result.flags,
        )

        return {
            "status": status,
            "flags": result.flags,
            "risk_score": result.risk_score,
            "passed": result.passed,
            "details": result.details,
        }
