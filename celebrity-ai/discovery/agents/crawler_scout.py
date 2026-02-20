"""
CrawlerScoutAgent — Executes headless-browser page captures.

Calls the internal REST API's /crawl and /snapshot endpoints,
respects robots.txt, and stores raw HTML to the output directory.
"""

from __future__ import annotations

import asyncio
import hashlib
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx

from discovery.agents.base_agent import BaseAgent
from discovery.config import settings
from discovery.logger import get_logger

log = get_logger(__name__)

_ROBOTS_CACHE: dict[str, RobotFileParser] = {}
_ROBOTS_LOCK = asyncio.Lock()


class CrawlerScoutAgent(BaseAgent):
    """
    Headless browser executor agent.

    Calls ``/crawl`` (full render) and ``/snapshot`` (lightweight HTML
    capture) on the internal browser service, respects robots.txt, and
    persists raw HTML to the configured output directory.

    Expected *task* keys
    --------------------
    - ``urls`` (list[str]): URLs to crawl.
    - ``date`` (str, optional): ISO date string for output path (YYYY-MM-DD).
    - ``use_snapshot`` (bool, optional): Use lightweight /snapshot instead of
      full /crawl (default False).
    """

    RETRYABLE_EXCEPTIONS = (
        httpx.TransportError,
        httpx.TimeoutException,
        ConnectionError,
        asyncio.TimeoutError,
    )

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(name="CrawlerScoutAgent", **kwargs)
        self._base_url = settings.browser_api_base_url.rstrip("/")
        self._timeout = httpx.Timeout(settings.crawler_request_timeout)
        self._semaphore = asyncio.Semaphore(settings.crawler_concurrency)

    # ------------------------------------------------------------------
    # BaseAgent interface
    # ------------------------------------------------------------------

    async def execute(self, task: dict[str, Any]) -> dict[str, Any]:
        """
        Crawl a list of URLs and save raw HTML snapshots.

        Returns
        -------
        dict
            ``crawled`` (list of result dicts with url, path, status).
        """
        urls: list[str] = task.get("urls", [])
        use_snapshot: bool = bool(task.get("use_snapshot", False))
        date_str: str = task.get("date", _today_str())

        if not urls:
            raise ValueError("CrawlerScoutAgent: 'urls' list is required in task.")

        output_dir = _raw_dir(date_str)
        output_dir.mkdir(parents=True, exist_ok=True)

        log.info(
            "crawler_scout.start",
            url_count=len(urls),
            output_dir=str(output_dir),
        )

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            tasks = [
                self._crawl_one(client, url, output_dir, use_snapshot)
                for url in urls
            ]
            results = await asyncio.gather(*tasks, return_exceptions=True)

        crawled: list[dict[str, Any]] = []
        for url, result in zip(urls, results):
            if isinstance(result, Exception):
                log.warning(
                    "crawler_scout.url_failed",
                    url=url,
                    error=str(result),
                )
                crawled.append({"url": url, "status": "failed", "error": str(result)})
            else:
                crawled.append(result)

        success_count = sum(1 for r in crawled if r.get("status") == "ok")
        log.info(
            "crawler_scout.complete",
            total=len(urls),
            success=success_count,
            failed=len(urls) - success_count,
        )

        return {"crawled": crawled}

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    async def _crawl_one(
        self,
        client: httpx.AsyncClient,
        url: str,
        output_dir: Path,
        use_snapshot: bool,
    ) -> dict[str, Any]:
        """Fetch a single URL (rate-limited by domain semaphore)."""
        async with self._semaphore:
            if settings.crawler_respect_robots and not await self._allowed_by_robots(
                client, url
            ):
                log.info("crawler_scout.robots_blocked", url=url)
                return {"url": url, "status": "robots_blocked"}

            endpoint = "/snapshot" if use_snapshot else "/crawl"
            response = await client.post(
                f"{self._base_url}{endpoint}",
                json={"url": url},
                headers={"User-Agent": settings.crawler_user_agent},
            )
            response.raise_for_status()
            data: dict[str, Any] = response.json()

            html: str = data.get("html") or data.get("content") or ""
            path = _save_html(output_dir, url, html)

            await asyncio.sleep(settings.crawler_delay_seconds)

            return {"url": url, "status": "ok", "path": str(path), "size": len(html)}

    async def _allowed_by_robots(
        self,
        client: httpx.AsyncClient,
        url: str,
    ) -> bool:
        """Return True if the user-agent is allowed to fetch *url*."""
        parsed = urlparse(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        async with _ROBOTS_LOCK:
            if origin not in _ROBOTS_CACHE:
                rp = RobotFileParser()
                rp.set_url(f"{origin}/robots.txt")
                try:
                    robots_resp = await client.get(
                        f"{origin}/robots.txt",
                        headers={"User-Agent": settings.crawler_user_agent},
                    )
                    rp.parse(robots_resp.text.splitlines())
                except Exception:
                    # If we can't fetch robots.txt, assume allowed.
                    rp.parse([])
                _ROBOTS_CACHE[origin] = rp
        return _ROBOTS_CACHE[origin].can_fetch(settings.crawler_user_agent, url)


# ---------------------------------------------------------------------------
# Module-level helpers
# ---------------------------------------------------------------------------

def _today_str() -> str:
    from datetime import date

    d = date.today()
    return d.isoformat()


def _raw_dir(date_str: str) -> Path:
    """Return the raw HTML output directory for *date_str* (YYYY-MM-DD)."""
    year, month, day = date_str.split("-")
    base = Path(settings.report_output_root) / year / month / day / "raw"
    return base


def _save_html(output_dir: Path, url: str, html: str) -> Path:
    """Persist *html* to a deterministic filename under *output_dir*."""
    url_hash = hashlib.sha256(url.encode()).hexdigest()[:16]
    filename = f"{url_hash}.html"
    path = output_dir / filename
    path.write_text(html, encoding="utf-8", errors="replace")
    return path
