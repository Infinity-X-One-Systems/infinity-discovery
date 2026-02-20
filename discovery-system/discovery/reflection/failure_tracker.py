"""
FailureTracker — tracks failed searches, ideas, negative results, and
anything that does not meet benchmark.

Records are stored in-memory for the lifetime of the process.  Optional
JSON persistence to a file can be enabled by passing a *persistence_path*
to the constructor.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from discovery.logger import get_logger

log = get_logger(__name__)

# Allowed failure-type literals.
_FAILURE_TYPES = frozenset(
    {
        "search_failure",
        "idea_failure",
        "negative_result",
        "below_benchmark",
        "agent_failure",
    }
)


@dataclass
class FailureRecord:
    """
    Represents a single failure event.

    Attributes
    ----------
    id:
        Unique UUID for this failure record.
    timestamp:
        UTC timestamp when the failure was recorded.
    failure_type:
        Category: ``'search_failure'`` | ``'idea_failure'`` |
        ``'negative_result'`` | ``'below_benchmark'`` | ``'agent_failure'``.
    query:
        The query or description associated with the failure.
    context:
        Arbitrary contextual metadata.
    error_message:
        Optional error message from an exception.
    agent_name:
        Name of the agent that produced the failure, if applicable.
    benchmark_expected:
        Expected score (for ``'below_benchmark'`` failures).
    actual_score:
        Achieved score.
    resolved:
        Whether this failure has been addressed.
    resolution_note:
        Free-text note added when resolving the failure.
    """

    id: str
    timestamp: datetime
    failure_type: str
    query: str
    context: dict
    error_message: str | None = None
    agent_name: str | None = None
    benchmark_expected: float | None = None
    actual_score: float | None = None
    resolved: bool = False
    resolution_note: str | None = None


class FailureTracker:
    """
    Tracks failure events across the discovery system.

    Parameters
    ----------
    persistence_path:
        Optional path to a JSON file for persistent storage.  When provided,
        all mutations are written to disk immediately.
    """

    def __init__(self, persistence_path: str | Path | None = None) -> None:
        self._failures: dict[str, FailureRecord] = {}
        self._persistence_path: Path | None = (
            Path(persistence_path) if persistence_path else None
        )
        if self._persistence_path and self._persistence_path.exists():
            self._load()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def record_failure(
        self,
        failure_type: str,
        query: str,
        context: dict[str, Any],
        error_message: str | None = None,
        agent_name: str | None = None,
        benchmark_expected: float | None = None,
        actual_score: float | None = None,
    ) -> FailureRecord:
        """
        Record a new failure event.

        Parameters
        ----------
        failure_type:
            One of ``'search_failure'``, ``'idea_failure'``,
            ``'negative_result'``, ``'below_benchmark'``, ``'agent_failure'``.
        query:
            Query string or description that failed.
        context:
            Arbitrary metadata dict.
        error_message:
            Optional exception / error detail.
        agent_name:
            Agent responsible for the failure.
        benchmark_expected:
            Expected score for ``'below_benchmark'`` failures.
        actual_score:
            Score actually achieved.

        Returns
        -------
        FailureRecord
        """
        if failure_type not in _FAILURE_TYPES:
            log.warning(
                "failure_tracker.unknown_type",
                failure_type=failure_type,
                allowed=sorted(_FAILURE_TYPES),
            )

        record = FailureRecord(
            id=str(uuid.uuid4()),
            timestamp=datetime.now(timezone.utc),
            failure_type=failure_type,
            query=query,
            context=context,
            error_message=error_message,
            agent_name=agent_name,
            benchmark_expected=benchmark_expected,
            actual_score=actual_score,
        )
        self._failures[record.id] = record
        log.debug(
            "failure_tracker.recorded",
            failure_id=record.id,
            failure_type=failure_type,
            agent=agent_name,
        )
        self._persist()
        return record

    def get_failures(
        self,
        failure_type: str | None = None,
        resolved: bool | None = None,
        since: datetime | None = None,
    ) -> list[FailureRecord]:
        """
        Retrieve failure records, optionally filtered.

        Parameters
        ----------
        failure_type:
            Filter by failure type.
        resolved:
            Filter by resolution status.
        since:
            Only return records at or after this UTC datetime.

        Returns
        -------
        list[FailureRecord]
            Matching records ordered by timestamp (oldest first).
        """
        records = list(self._failures.values())
        if failure_type is not None:
            records = [r for r in records if r.failure_type == failure_type]
        if resolved is not None:
            records = [r for r in records if r.resolved == resolved]
        if since is not None:
            records = [r for r in records if r.timestamp >= since]
        return sorted(records, key=lambda r: r.timestamp)

    def resolve_failure(self, failure_id: str, resolution_note: str) -> bool:
        """
        Mark a failure as resolved.

        Parameters
        ----------
        failure_id:
            UUID of the failure record.
        resolution_note:
            Description of how the failure was addressed.

        Returns
        -------
        bool
            ``True`` if the record was found and updated, ``False`` otherwise.
        """
        record = self._failures.get(failure_id)
        if record is None:
            return False
        record.resolved = True
        record.resolution_note = resolution_note
        self._persist()
        log.debug("failure_tracker.resolved", failure_id=failure_id)
        return True

    def get_failure_patterns(self) -> dict[str, Any]:
        """
        Aggregate failures by type, agent, and query to surface patterns.

        Returns
        -------
        dict
            Keys: ``by_type``, ``by_agent``, ``by_query``, ``total``,
            ``unresolved``.
        """
        patterns: dict[str, Any] = {
            "by_type": {},
            "by_agent": {},
            "by_query": {},
            "total": len(self._failures),
            "unresolved": self.get_unresolved_count(),
        }
        for record in self._failures.values():
            # by_type
            patterns["by_type"][record.failure_type] = (
                patterns["by_type"].get(record.failure_type, 0) + 1
            )
            # by_agent
            if record.agent_name:
                patterns["by_agent"][record.agent_name] = (
                    patterns["by_agent"].get(record.agent_name, 0) + 1
                )
            # by_query — use first 60 chars as key
            qkey = (record.query[:60] if record.query else "unknown").strip()
            patterns["by_query"][qkey] = patterns["by_query"].get(qkey, 0) + 1

        return patterns

    def get_unresolved_count(self) -> int:
        """Return the number of unresolved failure records."""
        return sum(1 for r in self._failures.values() if not r.resolved)

    # ------------------------------------------------------------------
    # Persistence helpers
    # ------------------------------------------------------------------

    def _persist(self) -> None:
        """Write current state to disk if a persistence path is configured."""
        if self._persistence_path is None:
            return
        try:
            self._persistence_path.parent.mkdir(parents=True, exist_ok=True)
            data = {
                fid: {
                    **asdict(rec),
                    "timestamp": rec.timestamp.isoformat(),
                }
                for fid, rec in self._failures.items()
            }
            self._persistence_path.write_text(json.dumps(data, indent=2))
        except Exception as exc:
            log.warning("failure_tracker.persist_failed", error=str(exc))

    def _load(self) -> None:
        """Load persisted records from disk."""
        try:
            raw = json.loads(self._persistence_path.read_text())  # type: ignore[union-attr]
            for fid, data in raw.items():
                data["timestamp"] = datetime.fromisoformat(data["timestamp"])
                self._failures[fid] = FailureRecord(**data)
            log.info("failure_tracker.loaded", count=len(self._failures))
        except Exception as exc:
            log.warning("failure_tracker.load_failed", error=str(exc))
