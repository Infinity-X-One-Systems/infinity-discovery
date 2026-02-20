"""
SearchNavigatorAgent — Initiates search queries and expands the search graph.

Calls the internal REST API to execute searches, parses result pages,
and extracts related queries and URLs for the crawler to visit.
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urljoin, urlparse

import httpx

from discovery.agents.base_agent import BaseAgent
from discovery.config import settings
from discovery.logger import get_logger

log = get_logger(__name__)

_MAX_RELATED_QUERIES = 10
_MAX_URLS_PER_QUERY = 20


class SearchNavigatorAgent(BaseAgent):
    """
    Initiates search queries via a headless REST API and expands the
    search graph by extracting related queries from result pages.

    Expected *task* keys
    --------------------
    - ``query`` (str): The primary search query.
    - ``max_depth`` (int, optional): How many hops to expand (default 2).
    - ``max_urls`` (int, optional): URL cap per query (default 20).
    """

    RETRYABLE_EXCEPTIONS = (
        httpx.TransportError,
        httpx.TimeoutException,
        ConnectionError,
    )

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(name="SearchNavigatorAgent", **kwargs)
        self._base_url = settings.browser_api_base_url.rstrip("/")
        self._timeout = httpx.Timeout(settings.crawler_request_timeout)

    # ------------------------------------------------------------------
    # BaseAgent interface
    # ------------------------------------------------------------------

    async def execute(self, task: dict[str, Any]) -> dict[str, Any]:
        """
        Run a search and return discovered URLs plus related queries.

        Returns
        -------
        dict
            ``urls`` (list[str]), ``related_queries`` (list[str]),
            ``query`` (str).
        """
        query: str = task.get("query", "")
        max_depth: int = int(task.get("max_depth", 2))
        max_urls: int = int(task.get("max_urls", _MAX_URLS_PER_QUERY))

        if not query:
            raise ValueError("SearchNavigatorAgent: 'query' is required in task.")

        log.info(
            "search_navigator.start",
            query=query,
            max_depth=max_depth,
            max_urls=max_urls,
        )

        all_urls: list[str] = []
        all_related: list[str] = []
        visited_queries: set[str] = {query}
        pending_queries: list[str] = [query]

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            depth = 0
            while pending_queries and depth < max_depth:
                depth += 1
                next_queries: list[str] = []

                for q in pending_queries:
                    try:
                        urls, related = await self._search(client, q, max_urls)
                        all_urls.extend(urls)
                        for rq in related:
                            if rq not in visited_queries:
                                visited_queries.add(rq)
                                next_queries.append(rq)
                                all_related.append(rq)
                    except Exception as exc:
                        log.warning(
                            "search_navigator.query_failed",
                            query=q,
                            error=str(exc),
                        )

                pending_queries = next_queries[:_MAX_RELATED_QUERIES]

        # De-duplicate URLs while preserving order.
        seen: set[str] = set()
        deduped_urls: list[str] = []
        for url in all_urls:
            if url not in seen:
                seen.add(url)
                deduped_urls.append(url)

        log.info(
            "search_navigator.complete",
            query=query,
            urls_found=len(deduped_urls),
            related_queries=len(all_related),
        )

        return {
            "query": query,
            "urls": deduped_urls,
            "related_queries": all_related,
        }

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    async def _search(
        self,
        client: httpx.AsyncClient,
        query: str,
        max_urls: int,
    ) -> tuple[list[str], list[str]]:
        """
        Call the internal search REST endpoint.

        Returns
        -------
        tuple
            (list of result URLs, list of related query strings)
        """
        response = await client.get(
            f"{self._base_url}/search",
            params={"q": query, "limit": max_urls},
            headers={"User-Agent": settings.crawler_user_agent},
        )
        response.raise_for_status()
        data: dict[str, Any] = response.json()

        urls = self._extract_urls(data)
        related = self._extract_related_queries(data)
        return urls[:max_urls], related[:_MAX_RELATED_QUERIES]

    @staticmethod
    def _extract_urls(data: dict[str, Any]) -> list[str]:
        """Pull canonical result URLs from the API response."""
        results: list[dict[str, Any]] = data.get("results", [])
        urls: list[str] = []
        for item in results:
            url = item.get("url") or item.get("link") or item.get("href")
            if url and _is_valid_url(url):
                urls.append(url)
        return urls

    @staticmethod
    def _extract_related_queries(data: dict[str, Any]) -> list[str]:
        """Extract related / suggested queries from the API response."""
        related: list[str] = data.get("related_queries", [])
        suggestions: list[str] = data.get("suggestions", [])
        combined = related + suggestions
        # Keep strings only and normalise whitespace.
        return [q.strip() for q in combined if isinstance(q, str) and q.strip()]


def _is_valid_url(url: str) -> bool:
    """Return True if *url* looks like a crawlable HTTP(S) address."""
    try:
        parsed = urlparse(url)
        return parsed.scheme in {"http", "https"} and bool(parsed.netloc)
    except Exception:
        return False
