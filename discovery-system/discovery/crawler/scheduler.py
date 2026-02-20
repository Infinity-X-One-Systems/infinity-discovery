"""
CrawlerScheduler — Periodic re-crawl scheduling with rate limiting.

Integrates with CrawlerOrchestrator to manage URL deduplication,
domain-level rate limiting, and scheduled crawl cycles.
"""

from __future__ import annotations

import asyncio
import hashlib
import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any

from discovery.config import settings
from discovery.crawler.orchestrator import CrawlerOrchestrator
from discovery.logger import get_logger

log = get_logger(__name__)


@dataclass
class ScheduledURL:
    """Metadata for a scheduled URL."""

    url: str
    priority: int = 10
    interval_seconds: float = 3600.0  # Re-crawl every hour by default.
    last_crawled: float = field(default=0.0)
    tags: list[str] = field(default_factory=list)

    @property
    def url_hash(self) -> str:
        return hashlib.sha256(self.url.encode()).hexdigest()[:16]

    def is_due(self) -> bool:
        return time.monotonic() - self.last_crawled >= self.interval_seconds


class CrawlerScheduler:
    """
    Manages periodic re-crawl scheduling, URL deduplication, and
    domain-level rate limiting.

    Parameters
    ----------
    orchestrator:
        The CrawlerOrchestrator instance to submit jobs to.
    domain_rate_limit:
        Minimum seconds between requests to the same domain.
    """

    def __init__(
        self,
        orchestrator: CrawlerOrchestrator | None = None,
        domain_rate_limit: float | None = None,
    ) -> None:
        self._orchestrator = orchestrator or CrawlerOrchestrator()
        self._domain_rate_limit = domain_rate_limit or settings.crawler_delay_seconds
        self._schedule: dict[str, ScheduledURL] = {}
        self._domain_last_crawl: dict[str, float] = defaultdict(float)
        self._running = False

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def add_url(
        self,
        url: str,
        priority: int = 10,
        interval_seconds: float = 3600.0,
        tags: list[str] | None = None,
    ) -> None:
        """
        Register *url* for periodic crawling.

        Duplicate URLs are updated in-place (priority / interval only).
        """
        scheduled = ScheduledURL(
            url=url,
            priority=priority,
            interval_seconds=interval_seconds,
            tags=tags or [],
        )
        key = scheduled.url_hash
        if key in self._schedule:
            # Update existing entry without resetting last_crawled.
            existing = self._schedule[key]
            existing.priority = priority
            existing.interval_seconds = interval_seconds
        else:
            self._schedule[key] = scheduled
        log.debug("scheduler.url_registered", url=url, interval=interval_seconds)

    def remove_url(self, url: str) -> None:
        """Remove a URL from the schedule."""
        key = hashlib.sha256(url.encode()).hexdigest()[:16]
        self._schedule.pop(key, None)

    async def run_once(self) -> list[dict[str, Any]]:
        """
        Enqueue all due URLs and run one orchestrator cycle.

        Returns crawl results from the orchestrator.
        """
        due_urls = self._collect_due_urls()
        if not due_urls:
            log.debug("scheduler.nothing_due")
            return []

        log.info("scheduler.run_once", due_count=len(due_urls))

        for scheduled in due_urls:
            domain = _extract_domain(scheduled.url)
            # Enforce domain-level rate limiting.
            last = self._domain_last_crawl[domain]
            elapsed = time.monotonic() - last
            if elapsed < self._domain_rate_limit:
                await asyncio.sleep(self._domain_rate_limit - elapsed)

            self._orchestrator.enqueue(scheduled.url, priority=scheduled.priority)
            self._domain_last_crawl[domain] = time.monotonic()

        results = await self._orchestrator.start()

        # Mark successfully crawled URLs.
        crawled_urls = {r["url"] for r in results if r.get("status") == "ok"}
        for scheduled in due_urls:
            if scheduled.url in crawled_urls:
                scheduled.last_crawled = time.monotonic()

        return results

    async def run_forever(self, check_interval: float = 60.0) -> None:
        """
        Continuously run the scheduler, checking for due URLs every
        *check_interval* seconds.
        """
        self._running = True
        log.info("scheduler.started", check_interval=check_interval)
        while self._running:
            await self.run_once()
            await asyncio.sleep(check_interval)

    def stop(self) -> None:
        """Stop the continuous scheduling loop."""
        self._running = False
        self._orchestrator.stop()
        log.info("scheduler.stopped")

    def get_status(self) -> dict[str, Any]:
        """Return scheduler summary."""
        return {
            "scheduled_urls": len(self._schedule),
            "running": self._running,
            "orchestrator": self._orchestrator.get_status(),
        }

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _collect_due_urls(self) -> list[ScheduledURL]:
        return [s for s in self._schedule.values() if s.is_due()]


def _extract_domain(url: str) -> str:
    """Return ``scheme://host`` for rate-limiting key."""
    from urllib.parse import urlparse

    parsed = urlparse(url)
    return f"{parsed.scheme}://{parsed.netloc}"
