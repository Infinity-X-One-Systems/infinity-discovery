"""
Mission 1: Universal Knowledge Crawler & Seed List Builder

This runbook:
1. Starts with a minimal seed list
2. Crawls sources using the Shadow Headless Browser API
3. Extracts keywords and URLs from each page
4. Uses those keywords to find new pages (recursive expansion)
5. Queries external LLMs for additional seed ideas
6. Searches GitHub for relevant public repos
7. Continuously identifies intelligence hidden in plain sight
8. Self-identifies new keywords from crawled content
9. Updates the seed store via admin API
10. Logs all results for reflection system

Industries/systems to auto-discover:
- All industries, all businesses, financial systems, AI systems
- Businesses catering to wealthy, social media financial growth accounts
- Intelligence systems, library systems, knowledge systems
- Philosophical systems, government consensus systems
"""

from __future__ import annotations

import asyncio
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

import httpx

from discovery.logger import get_logger

log = get_logger(__name__)

_STOP_WORDS = frozenset(
    {
        "the", "and", "for", "with", "from", "this", "that", "are", "was",
        "has", "have", "been", "will", "can", "not", "but", "its", "into",
        "also", "using", "based", "a", "an", "in", "of", "to", "is", "by",
        "on", "at", "or", "as", "be", "it", "do", "if", "we", "you",
        "http", "https", "www", "com", "org", "net", "io",
    }
)

_DEFAULT_SEEDS = [
    "artificial intelligence",
    "machine learning",
    "knowledge management",
    "financial systems",
    "government data",
    "industry analysis",
    "business intelligence",
    "innovation",
    "automation",
    "digital transformation",
]


# ---------------------------------------------------------------------------
# Config & Result dataclasses
# ---------------------------------------------------------------------------


@dataclass
class Mission1Config:
    """Configuration for Mission 1 seed crawler."""

    max_seeds_per_run: int = 500
    max_depth: int = 3
    expansion_rounds: int = 5
    query_external_llms: bool = True
    use_github: bool = True
    keyword_expansion: bool = True
    interval_minutes: int = 60


@dataclass
class Mission1Result:
    """Result from a single Mission 1 run."""

    started_at: datetime
    completed_at: datetime
    seeds_added: int
    keywords_discovered: list[str]
    urls_discovered: list[str]
    external_llm_suggestions: list[str]
    github_repos: list[str]
    expansion_rounds_completed: int
    failures: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "started_at": self.started_at.isoformat(),
            "completed_at": self.completed_at.isoformat(),
            "seeds_added": self.seeds_added,
            "keywords_discovered": self.keywords_discovered[:100],
            "urls_discovered": self.urls_discovered[:100],
            "external_llm_suggestions": self.external_llm_suggestions[:100],
            "github_repos": self.github_repos[:50],
            "expansion_rounds_completed": self.expansion_rounds_completed,
            "failures": self.failures[:20],
        }


# ---------------------------------------------------------------------------
# Mission1SeedCrawler
# ---------------------------------------------------------------------------


class Mission1SeedCrawler:
    """
    Universal Seed List Self-Identification crawler.

    Parameters
    ----------
    config:
        :class:`Mission1Config` controlling crawl behaviour.
    headless_api_url:
        Base URL for the Shadow Headless Browser REST API.
    seed_store_url:
        Base URL for the seed store admin API.
    llm_connectors:
        A :class:`~discovery.integrations.llm_connectors.MultiLLMConnector`
        (or any connector implementing ``async chat()``).
    github_connector:
        Optional :class:`~discovery.integrations.github_connector.GitHubConnector`.
    failure_tracker:
        Optional :class:`~discovery.reflection.failure_tracker.FailureTracker`.
    """

    def __init__(
        self,
        config: Mission1Config,
        headless_api_url: str,
        seed_store_url: str,
        llm_connectors: Any,
        github_connector: Any | None = None,
        failure_tracker: Any | None = None,
    ) -> None:
        self._config = config
        self._headless_api_url = headless_api_url.rstrip("/")
        self._seed_store_url = seed_store_url.rstrip("/")
        self._llm = llm_connectors
        self._github = github_connector
        self._failure_tracker = failure_tracker

    # ------------------------------------------------------------------
    # Main entry point
    # ------------------------------------------------------------------

    async def run(self, initial_seeds: list[str] | None = None) -> Mission1Result:
        """Execute a full Mission 1 crawl run."""
        started_at = datetime.now(timezone.utc)
        log.info("mission1.started", config=self._config.__dict__)

        current_keywords: list[str] = list(initial_seeds or _DEFAULT_SEEDS)
        all_keywords: set[str] = set(current_keywords)
        all_urls: list[str] = []
        llm_suggestions: list[str] = []
        github_repos: list[str] = []
        failures: list[dict] = []
        rounds_completed = 0

        for round_num in range(self._config.expansion_rounds):
            log.info("mission1.round_start", round=round_num + 1)

            # 1. Expand keywords via LLM
            if self._config.keyword_expansion and self._llm:
                try:
                    new_kw = await self._expand_keywords(current_keywords[:10])
                    all_keywords.update(new_kw)
                    current_keywords.extend(new_kw)
                    log.info("mission1.keywords_expanded", count=len(new_kw))
                except Exception as exc:
                    failures.append({"stage": "keyword_expansion", "error": str(exc)})

            # 2. Crawl URLs derived from seed keywords
            crawl_batch = current_keywords[: min(20, self._config.max_seeds_per_run)]
            for kw in crawl_batch:
                search_url = f"{self._headless_api_url}/search?q={kw}"
                try:
                    extracted = await self._crawl_and_extract(search_url)
                    all_urls.extend(extracted.get("urls", []))
                    for k in extracted.get("keywords", []):
                        all_keywords.add(k)
                except Exception as exc:
                    failures.append({"url": search_url, "error": str(exc)})
                    if self._failure_tracker:
                        try:
                            await asyncio.get_event_loop().run_in_executor(
                                None,
                                lambda: self._failure_tracker.record(  # noqa: B023
                                    failure_type="search_failure",
                                    query=kw,
                                    details={"error": str(exc)},
                                ),
                            )
                        except Exception:
                            pass

            # 3. Query external LLMs for ideas
            if self._config.query_external_llms and self._llm:
                try:
                    suggestions = await self._query_external_llms(
                        topic=", ".join(current_keywords[:5])
                    )
                    llm_suggestions.extend(suggestions)
                    all_keywords.update(suggestions)
                except Exception as exc:
                    failures.append({"stage": "llm_query", "error": str(exc)})

            # 4. GitHub search
            if self._config.use_github and self._github:
                try:
                    gh_kw = await self._search_github(list(all_keywords)[:5])
                    github_repos.extend(gh_kw)
                    all_keywords.update(gh_kw)
                except Exception as exc:
                    failures.append({"stage": "github_search", "error": str(exc)})

            current_keywords = list(all_keywords)[:self._config.max_seeds_per_run]
            rounds_completed = round_num + 1

            if len(all_keywords) >= self._config.max_seeds_per_run:
                log.info("mission1.seed_cap_reached", count=len(all_keywords))
                break

        # 5. Update seed store
        unique_keywords = list(all_keywords)
        seeds_added = await self._update_seed_store(
            [{"keyword": kw, "source": "mission1"} for kw in unique_keywords]
        )

        completed_at = datetime.now(timezone.utc)
        result = Mission1Result(
            started_at=started_at,
            completed_at=completed_at,
            seeds_added=seeds_added,
            keywords_discovered=unique_keywords,
            urls_discovered=list(set(all_urls)),
            external_llm_suggestions=list(set(llm_suggestions)),
            github_repos=list(set(github_repos)),
            expansion_rounds_completed=rounds_completed,
            failures=failures,
        )
        log.info(
            "mission1.completed",
            seeds_added=seeds_added,
            keywords=len(unique_keywords),
            urls=len(all_urls),
        )
        return result

    # ------------------------------------------------------------------
    # Internal methods
    # ------------------------------------------------------------------

    async def _expand_keywords(self, keywords: list[str]) -> list[str]:
        """Use LLM to suggest related keywords for the given list."""
        prompt = (
            "You are a universal knowledge discovery system. "
            "Given these seed topics, suggest 20 related keywords/topics that would help "
            "discover more intelligence, industries, businesses, systems, and knowledge. "
            "Return a JSON array of strings only.\n\n"
            f"Seeds: {', '.join(keywords)}"
        )
        messages = [{"role": "user", "content": prompt}]
        response = await self._llm.chat(messages)
        return self._parse_list_response(response)

    async def _crawl_and_extract(self, url: str) -> dict:
        """
        Call the headless browser API to crawl *url* and extract keywords + URLs.
        """
        try:
            async with httpx.AsyncClient(timeout=20) as client:
                resp = await client.post(
                    f"{self._headless_api_url}/crawl",
                    json={"url": url, "extract_keywords": True, "extract_links": True},
                )
                resp.raise_for_status()
                data = resp.json()
                text = data.get("text", "") or data.get("content", "")
                return {
                    "keywords": (
                        data.get("keywords")
                        or self._extract_keywords_from_text(text)
                    ),
                    "urls": data.get("links", []),
                    "text": text,
                }
        except Exception as exc:
            log.debug("mission1.crawl_failed", url=url, error=str(exc))
            return {"keywords": [], "urls": [], "text": ""}

    async def _query_external_llms(self, topic: str) -> list[str]:
        """Ask the LLM to suggest related topics/keywords for *topic*."""
        prompt = (
            "You discover intelligence hidden in plain sight across all industries. "
            f"For the topic: '{topic}', list 15 related topics, industries, systems, "
            "or organisations worth discovering. Return a JSON array of strings."
        )
        messages = [{"role": "user", "content": prompt}]
        response = await self._llm.chat(messages)
        return self._parse_list_response(response)

    async def _search_github(self, keywords: list[str]) -> list[str]:
        """Find relevant GitHub repo names for the given keywords."""
        query = " ".join(keywords[:3])
        try:
            repos = await self._github.search_repos(query, sort="stars", limit=20)
            extracted = await self._github.extract_keywords_from_repos(repos)
            return [r["full_name"] for r in repos] + extracted[:30]
        except Exception as exc:
            log.warning("mission1.github_search_failed", error=str(exc))
            return []

    async def _update_seed_store(self, new_seeds: list[dict]) -> int:
        """POST new seeds to the seed store API. Returns count added."""
        if not new_seeds:
            return 0
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                resp = await client.post(
                    f"{self._seed_store_url}/api/v1/seeds/bulk",
                    json={"seeds": new_seeds},
                )
                resp.raise_for_status()
                data = resp.json()
                return data.get("added", len(new_seeds))
        except Exception as exc:
            log.warning("mission1.seed_store_update_failed", error=str(exc))
            return 0

    def _extract_keywords_from_text(self, text: str) -> list[str]:
        """NLP-lite keyword extraction from raw text."""
        tokens = re.split(r"[\s,.:;()\[\]{}\"\'/\\|<>!?@#$%^&*+=~`]+", text.lower())
        freq: dict[str, int] = {}
        for token in tokens:
            token = token.strip("-_")
            if len(token) < 4 or token in _STOP_WORDS or not re.match(r"^[a-z][a-z0-9-]*$", token):
                continue
            freq[token] = freq.get(token, 0) + 1
        return sorted(freq, key=lambda k: freq[k], reverse=True)[:50]

    @staticmethod
    def _parse_list_response(response: str) -> list[str]:
        """Parse a JSON array or newline-separated list from an LLM response."""
        import json

        # Try JSON array extraction
        match = re.search(r"\[([^\[\]]+)\]", response, re.DOTALL)
        if match:
            try:
                items = json.loads(f"[{match.group(1)}]")
                return [str(i).strip() for i in items if i]
            except json.JSONDecodeError:
                pass
        # Fallback: newline split
        lines = [l.strip().lstrip("-•*123456789. ") for l in response.splitlines()]
        return [l for l in lines if 3 < len(l) < 100]
