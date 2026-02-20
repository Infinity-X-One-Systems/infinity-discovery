"""
GitHub connector for discovering and crawling public repositories.

Uses GitHub REST API v3 (no auth needed for public repos, but
GITHUB_TOKEN increases rate limits).
"""

from __future__ import annotations

import base64
import os
import re
from typing import Any

import httpx

from discovery.logger import get_logger

log = get_logger(__name__)

_GITHUB_API = "https://api.github.com"
_STOP_WORDS = frozenset(
    {
        "the", "and", "for", "with", "from", "this", "that", "are", "was",
        "has", "have", "been", "will", "can", "not", "but", "its", "into",
        "also", "using", "based", "a", "an", "in", "of", "to", "is", "by",
        "on", "at", "or", "as", "be", "it", "do", "if", "we", "you", "your",
        "our", "all", "any", "more", "new", "use", "used", "one", "two",
        "via", "per", "set", "get", "run", "add", "api", "app", "lib",
    }
)


class GitHubConnector:
    """
    GitHub connector for public repository discovery.

    Parameters
    ----------
    token:
        Optional GitHub personal access token.  Falls back to the
        ``GITHUB_TOKEN`` environment variable.  Without a token the
        unauthenticated rate limit applies (60 req/hr).
    """

    def __init__(self, token: str | None = None) -> None:
        self._token: str | None = token or os.getenv("GITHUB_TOKEN")
        self._headers: dict[str, str] = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if self._token:
            self._headers["Authorization"] = f"Bearer {self._token}"

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def search_repos(
        self,
        query: str,
        sort: str = "stars",
        limit: int = 30,
    ) -> list[dict]:
        """
        Search public GitHub repositories.

        Returns a list of dicts with keys: ``full_name``, ``description``,
        ``html_url``, ``stargazers_count``, ``topics``, ``language``.
        """
        params: dict[str, Any] = {"q": query, "sort": sort, "per_page": min(limit, 100)}
        data = await self._get("/search/repositories", params=params)
        items = data.get("items", [])[:limit]
        return [
            {
                "full_name": r.get("full_name", ""),
                "description": r.get("description") or "",
                "html_url": r.get("html_url", ""),
                "stargazers_count": r.get("stargazers_count", 0),
                "topics": r.get("topics", []),
                "language": r.get("language") or "",
            }
            for r in items
        ]

    async def get_repo_readme(self, owner: str, repo: str) -> str | None:
        """
        Fetch the README content for *owner/repo*.

        Returns decoded plain text or ``None`` if not found.
        """
        try:
            data = await self._get(f"/repos/{owner}/{repo}/readme")
            encoded = data.get("content", "")
            return base64.b64decode(encoded).decode("utf-8", errors="replace")
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 404:
                return None
            raise

    async def search_code(
        self,
        query: str,
        language: str | None = None,
        limit: int = 20,
    ) -> list[dict]:
        """
        Search code across public repositories.

        Returns a list of dicts with keys: ``name``, ``path``,
        ``repository``, ``html_url``.
        """
        q = query
        if language:
            q = f"{q} language:{language}"
        params: dict[str, Any] = {"q": q, "per_page": min(limit, 100)}
        data = await self._get("/search/code", params=params)
        items = data.get("items", [])[:limit]
        return [
            {
                "name": item.get("name", ""),
                "path": item.get("path", ""),
                "repository": item.get("repository", {}).get("full_name", ""),
                "html_url": item.get("html_url", ""),
            }
            for item in items
        ]

    async def get_trending_repos(
        self,
        language: str | None = None,
        since: str = "daily",
    ) -> list[dict]:
        """
        Approximate trending repos by searching recently created, highly-starred repos.

        The official GitHub trending page has no public API; this provides a
        reasonable approximation.
        """
        days = {"daily": 1, "weekly": 7, "monthly": 30}.get(since, 1)
        from datetime import datetime, timedelta, timezone

        cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")
        q = f"created:>={cutoff} stars:>10"
        if language:
            q = f"{q} language:{language}"
        return await self.search_repos(q, sort="stars", limit=30)

    async def extract_keywords_from_repos(self, repos: list[dict]) -> list[str]:
        """
        Extract meaningful keywords from repo names, descriptions, and topics.

        Returns a deduplicated, lower-cased list of relevant tokens.
        """
        keyword_freq: dict[str, int] = {}

        for repo in repos:
            tokens: list[str] = []
            # From full_name (e.g. "openai/whisper")
            name_part = repo.get("full_name", "").split("/")[-1]
            tokens.extend(re.split(r"[-_./\s]+", name_part.lower()))
            # From description
            desc = repo.get("description", "") or ""
            tokens.extend(re.split(r"[\s,.:;()\[\]]+", desc.lower()))
            # From topics
            tokens.extend(t.lower() for t in repo.get("topics", []))
            # From language
            lang = repo.get("language", "") or ""
            if lang:
                tokens.append(lang.lower())

            for token in tokens:
                token = token.strip("\"'")
                if len(token) < 3 or token in _STOP_WORDS or not token.isalpha():
                    continue
                keyword_freq[token] = keyword_freq.get(token, 0) + 1

        # Return keywords sorted by frequency (most common first)
        sorted_kw = sorted(keyword_freq, key=lambda k: keyword_freq[k], reverse=True)
        return sorted_kw[:200]

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    async def _get(self, path: str, params: dict | None = None) -> dict:
        url = f"{_GITHUB_API}{path}"
        async with httpx.AsyncClient(timeout=30, headers=self._headers) as client:
            resp = await client.get(url, params=params)
            resp.raise_for_status()
            return resp.json()
