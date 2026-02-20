"""
CrawlerOrchestrator — asyncio-based parallel web crawler.

Manages a priority queue of URLs, a configurable worker pool,
exponential back-off retries, and audit logging.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

import httpx

from discovery.config import settings
from discovery.logger import get_logger

log = get_logger(__name__)


class OrchestratorStatus(str, Enum):
    IDLE = "idle"
    RUNNING = "running"
    STOPPED = "stopped"


@dataclass(order=True)
class _QueueItem:
    """Comparable queue entry (lower priority number = higher priority)."""

    priority: int
    url: str = field(compare=False)
    attempt: int = field(default=0, compare=False)


class CrawlerOrchestrator:
    """
    Asyncio-based parallel crawler with priority queue and retry logic.

    Parameters
    ----------
    concurrency:
        Number of concurrent worker coroutines.
    retry_count:
        Maximum retry attempts per URL.
    """

    def __init__(
        self,
        concurrency: int | None = None,
        retry_count: int | None = None,
    ) -> None:
        self._concurrency = concurrency or settings.crawler_concurrency
        self._retry_count = retry_count or settings.crawler_retry_count
        self._queue: asyncio.PriorityQueue[_QueueItem] = asyncio.PriorityQueue()
        self._seen: set[str] = set()
        self._results: list[dict[str, Any]] = []
        self._status = OrchestratorStatus.IDLE
        self._stop_event = asyncio.Event()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def enqueue(self, url: str, priority: int = 10) -> None:
        """
        Add *url* to the crawl queue with the given *priority*.

        Lower numbers are processed first.  Duplicate URLs are silently
        ignored.
        """
        if url in self._seen:
            log.debug("crawler_orchestrator.duplicate_skipped", url=url)
            return
        self._seen.add(url)
        self._queue.put_nowait(_QueueItem(priority=priority, url=url))
        log.debug("crawler_orchestrator.enqueued", url=url, priority=priority)

    async def start(self) -> list[dict[str, Any]]:
        """
        Start worker pool and process the queue until empty.

        Returns
        -------
        list[dict]
            Crawl result records.
        """
        if self._status == OrchestratorStatus.RUNNING:
            raise RuntimeError("Orchestrator is already running.")

        self._status = OrchestratorStatus.RUNNING
        self._stop_event.clear()

        log.info(
            "crawler_orchestrator.start",
            concurrency=self._concurrency,
            queue_size=self._queue.qsize(),
        )

        async with httpx.AsyncClient(
            timeout=httpx.Timeout(settings.crawler_request_timeout),
            headers={"User-Agent": settings.crawler_user_agent},
            follow_redirects=True,
        ) as client:
            workers = [
                asyncio.create_task(self._worker(client))
                for _ in range(self._concurrency)
            ]
            await self._queue.join()
            self._stop_event.set()
            await asyncio.gather(*workers, return_exceptions=True)

        self._status = OrchestratorStatus.IDLE
        log.info(
            "crawler_orchestrator.complete",
            crawled=len(self._results),
        )
        return list(self._results)

    def stop(self) -> None:
        """Signal all workers to stop after finishing their current item."""
        self._stop_event.set()
        self._status = OrchestratorStatus.STOPPED
        log.info("crawler_orchestrator.stop_requested")

    def get_status(self) -> dict[str, Any]:
        """Return current orchestrator status summary."""
        return {
            "status": self._status.value,
            "queue_size": self._queue.qsize(),
            "seen_urls": len(self._seen),
            "results": len(self._results),
        }

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    async def _worker(self, client: httpx.AsyncClient) -> None:
        """Continuously consume queue items until the queue is drained."""
        while not self._stop_event.is_set():
            try:
                item: _QueueItem = self._queue.get_nowait()
            except asyncio.QueueEmpty:
                await asyncio.sleep(0.1)
                continue

            result = await self._fetch_with_retry(client, item)
            self._results.append(result)
            self._queue.task_done()
            await self._audit(result)

    async def _fetch_with_retry(
        self,
        client: httpx.AsyncClient,
        item: _QueueItem,
    ) -> dict[str, Any]:
        """Fetch a URL with exponential back-off retries."""
        url = item.url
        for attempt in range(1, self._retry_count + 2):
            try:
                start = time.monotonic()
                response = await client.get(url)
                elapsed = time.monotonic() - start
                response.raise_for_status()

                log.debug(
                    "crawler_orchestrator.fetched",
                    url=url,
                    status=response.status_code,
                    elapsed=round(elapsed, 3),
                )
                return {
                    "url": url,
                    "status": "ok",
                    "http_status": response.status_code,
                    "content_length": len(response.content),
                    "elapsed": round(elapsed, 3),
                }

            except (httpx.HTTPStatusError, httpx.TransportError) as exc:
                if attempt > self._retry_count:
                    log.warning(
                        "crawler_orchestrator.fetch_failed",
                        url=url,
                        attempt=attempt,
                        error=str(exc),
                    )
                    return {"url": url, "status": "failed", "error": str(exc)}

                backoff = min(2 ** attempt, 60)
                log.debug(
                    "crawler_orchestrator.retry",
                    url=url,
                    attempt=attempt,
                    backoff=backoff,
                )
                await asyncio.sleep(backoff)

        # Unreachable, but satisfies type checker.
        return {"url": url, "status": "failed", "error": "exhausted retries"}  # pragma: no cover

    async def _audit(self, result: dict[str, Any]) -> None:
        """Persist crawl audit record (extend to write to DB in production)."""
        log.debug(
            "crawler_orchestrator.audit",
            url=result.get("url"),
            status=result.get("status"),
        )
