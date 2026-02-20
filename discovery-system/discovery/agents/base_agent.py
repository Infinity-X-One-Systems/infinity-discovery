"""
Abstract base class for all Discovery agents.

Every agent:
- receives a typed *task* dict and returns a result dict
- logs every invocation to the audit log
- retries transient failures with exponential back-off (tenacity)
- exposes a simple status machine: pending → running → done | failed
"""

from __future__ import annotations

import abc
import asyncio
import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from tenacity import (
    AsyncRetrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from discovery.logger import get_logger

log = get_logger(__name__)


class AgentStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


class BaseAgent(abc.ABC):
    """
    Abstract base class for all Discovery agents.

    Sub-classes must implement :meth:`execute`.

    Parameters
    ----------
    name:
        Human-readable agent identifier (defaults to the class name).
    max_retries:
        Maximum retry attempts on transient errors.
    retry_min_wait:
        Minimum back-off in seconds between retries.
    retry_max_wait:
        Maximum back-off in seconds between retries.
    """

    #: Exceptions that trigger a retry; override in sub-classes.
    RETRYABLE_EXCEPTIONS: tuple[type[Exception], ...] = (
        asyncio.TimeoutError,
        ConnectionError,
        OSError,
    )

    def __init__(
        self,
        name: str | None = None,
        max_retries: int = 3,
        retry_min_wait: float = 1.0,
        retry_max_wait: float = 30.0,
    ) -> None:
        self.name: str = name or self.__class__.__name__
        self.max_retries = max_retries
        self.retry_min_wait = retry_min_wait
        self.retry_max_wait = retry_max_wait
        self.status: AgentStatus = AgentStatus.PENDING
        self._task_id: str = str(uuid.uuid4())

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    async def run(self, task: dict[str, Any]) -> dict[str, Any]:
        """
        Public entry point.

        Wraps :meth:`execute` with status tracking, audit logging, and
        retry logic.

        Parameters
        ----------
        task:
            Arbitrary task payload consumed by the concrete agent.

        Returns
        -------
        dict
            Agent result payload.
        """
        self._task_id = str(uuid.uuid4())
        self.status = AgentStatus.RUNNING

        await self._audit("agent_started", task)
        log.info(
            "agent.started",
            agent=self.name,
            task_id=self._task_id,
            task_keys=list(task.keys()),
        )

        try:
            result = await self._run_with_retry(task)
            self.status = AgentStatus.DONE
            await self._audit("agent_finished", result)
            log.info(
                "agent.finished",
                agent=self.name,
                task_id=self._task_id,
                result_keys=list(result.keys()),
            )
            return result

        except Exception as exc:
            self.status = AgentStatus.FAILED
            await self._audit("agent_failed", {"error": str(exc)})
            log.error(
                "agent.failed",
                agent=self.name,
                task_id=self._task_id,
                error=str(exc),
                exc_info=True,
            )
            raise

    # ------------------------------------------------------------------
    # Abstract interface — sub-classes implement this
    # ------------------------------------------------------------------

    @abc.abstractmethod
    async def execute(self, task: dict[str, Any]) -> dict[str, Any]:
        """
        Core agent logic.

        Parameters
        ----------
        task:
            Validated task payload.

        Returns
        -------
        dict
            Agent output payload.
        """

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    async def _run_with_retry(self, task: dict[str, Any]) -> dict[str, Any]:
        """Execute with exponential back-off retry on transient errors."""
        attempt_number = 0
        async for attempt in AsyncRetrying(
            retry=retry_if_exception_type(self.RETRYABLE_EXCEPTIONS),
            stop=stop_after_attempt(self.max_retries),
            wait=wait_exponential(
                multiplier=1,
                min=self.retry_min_wait,
                max=self.retry_max_wait,
            ),
            reraise=True,
        ):
            with attempt:
                attempt_number += 1
                if attempt_number > 1:
                    log.warning(
                        "agent.retry",
                        agent=self.name,
                        task_id=self._task_id,
                        attempt=attempt_number,
                    )
                return await self.execute(task)
        # Should never reach here; satisfies type checker.
        raise RuntimeError("Retry loop exited unexpectedly.")  # pragma: no cover

    async def _audit(self, action: str, payload: dict[str, Any]) -> None:
        """
        Persist an audit record.

        In production, inject a DB session and write to the AuditLog
        table.  Here we emit a structured log record so the system
        remains functional without a database connection.
        """
        log.debug(
            "audit",
            agent=self.name,
            task_id=self._task_id,
            action=action,
            payload_keys=list(payload.keys()),
            ts=datetime.now(timezone.utc).isoformat(),
        )

    @property
    def task_id(self) -> str:
        """Current task UUID."""
        return self._task_id

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__} name={self.name!r} status={self.status.value}>"
