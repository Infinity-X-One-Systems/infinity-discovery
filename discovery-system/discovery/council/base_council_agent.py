"""
BaseCouncilAgent — foundation for all Multi-Mind Council agents.

Every council agent has a distinct *role* and *perspective*.  It analyses
a task independently and returns a structured dict containing standard keys
plus role-specific keys.  When an LLMClient is provided the agent will
attempt to generate its perspective via the LLM; otherwise it falls back
to a deterministic mock suitable for testing and offline operation.
"""

from __future__ import annotations

import abc
import json
import re
from typing import Any

from discovery.agents.base_agent import BaseAgent
from discovery.logger import get_logger

log = get_logger(__name__)


class BaseCouncilAgent(BaseAgent):
    """
    Abstract base class for all council agents.

    Sub-classes **must** implement:
    - :attr:`role` (property) — human-readable identifier
    - :attr:`perspective` (property) — one-line viewpoint description
    - :meth:`_mock_output` — deterministic fallback output

    Sub-classes **may** override:
    - :meth:`_build_prompt` — customise the LLM prompt

    Parameters
    ----------
    llm_client:
        Optional :class:`~discovery.analysis.llm_client.LLMClient` instance.
        When ``None`` the agent operates in mock/offline mode.
    """

    # ------------------------------------------------------------------
    # Abstract interface
    # ------------------------------------------------------------------

    @property
    @abc.abstractmethod
    def role(self) -> str:
        """Human-readable role identifier (e.g. ``'Visionary'``)."""

    @property
    @abc.abstractmethod
    def perspective(self) -> str:
        """One-line description of this agent's analytical lens."""

    # ------------------------------------------------------------------
    # Initialisation
    # ------------------------------------------------------------------

    def __init__(
        self,
        llm_client: Any | None = None,
        **kwargs: Any,
    ) -> None:
        kwargs.setdefault("name", self.role)
        super().__init__(**kwargs)
        self.llm_client = llm_client
        self.council_session_id: str = ""

    # ------------------------------------------------------------------
    # BaseAgent interface
    # ------------------------------------------------------------------

    async def execute(self, task: dict[str, Any]) -> dict[str, Any]:
        """
        Form a perspective on *task* and return structured output.

        Guarantees that the returned dict always contains the standard keys:
        ``role``, ``perspective_summary``, ``findings``, ``recommendations``,
        ``confidence``, and ``flags`` — in addition to any role-specific keys.
        """
        result = await self._form_perspective(task)
        result.setdefault("role", self.role)
        result.setdefault("perspective_summary", self.perspective)
        result.setdefault("findings", [])
        result.setdefault("recommendations", [])
        result.setdefault("confidence", 0.5)
        result.setdefault("flags", [])
        return result

    # ------------------------------------------------------------------
    # Perspective-forming pipeline
    # ------------------------------------------------------------------

    async def _form_perspective(self, task: dict[str, Any]) -> dict[str, Any]:
        """
        Core perspective-forming logic.

        Tries the LLM when ``self.llm_client`` is set; falls back to
        :meth:`_mock_output` on failure or when no client is configured.
        """
        if self.llm_client is not None:
            try:
                prompt = self._build_prompt(task)
                raw = await self.llm_client.generate_recommendations(prompt)
                parsed = _parse_json(raw)
                if isinstance(parsed, dict) and parsed:
                    return parsed
            except Exception as exc:
                log.warning(
                    "council_agent.llm_failed",
                    agent=self.name,
                    session=self.council_session_id,
                    error=str(exc),
                )
        return self._mock_output(task)

    def _build_prompt(self, task: dict[str, Any]) -> str:
        """
        Build the LLM prompt for this agent.

        Sub-classes may override this to add role-specific instructions or
        output-format requirements.
        """
        query = task.get("query", task.get("topic", str(task)))
        prior_summary = ""
        if task.get("prior_outputs"):
            roles = list(task["prior_outputs"].keys())
            prior_summary = f"\nPrior council analyses available from: {', '.join(roles)}."

        return (
            f"You are the {self.role} in a multi-disciplinary expert council.\n"
            f"Perspective: {self.perspective}\n"
            f"{prior_summary}\n\n"
            f"Analyse the following query and respond with a JSON object.\n"
            f"Query: {query}\n\n"
            f"Required keys: role, perspective_summary, findings (list), "
            f"recommendations (list), confidence (float 0-1), flags (list), "
            f"plus any additional role-specific analytical keys."
        )

    @abc.abstractmethod
    def _mock_output(self, task: dict[str, Any]) -> dict[str, Any]:
        """
        Return a deterministic mock output used when no LLM is available.

        The returned dict should contain all role-specific keys alongside
        the standard keys.
        """


# ---------------------------------------------------------------------------
# Module-level helper
# ---------------------------------------------------------------------------

def _parse_json(raw: str) -> Any:
    """Extract and parse a JSON object/array from *raw* LLM output."""
    match = re.search(r"```(?:json)?\s*([\s\S]+?)\s*```", raw)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass
    try:
        return json.loads(raw.strip())
    except json.JSONDecodeError:
        return {}
