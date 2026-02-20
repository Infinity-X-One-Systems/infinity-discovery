"""
DataIngestorAgent — HTML normalisation, text extraction, and DB persistence.

Calls the ingest engine (HtmlParser + EntityExtractor) and stores
results in the database.
"""

from __future__ import annotations

from typing import Any

from discovery.agents.base_agent import BaseAgent
from discovery.ingest.parser import HtmlParser
from discovery.ingest.entity_extractor import EntityExtractor
from discovery.logger import get_logger

log = get_logger(__name__)


class DataIngestorAgent(BaseAgent):
    """
    Ingests raw HTML, normalises it, extracts text and entities, and
    persists structured records to the database.

    Expected *task* keys
    --------------------
    - ``crawled`` (list[dict]): Output from CrawlerScoutAgent — each item
      has ``url``, ``path`` (local file path to raw HTML), ``status``.
    - ``date`` (str, optional): ISO date for partitioning (YYYY-MM-DD).
    """

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(name="DataIngestorAgent", **kwargs)
        self._parser = HtmlParser()
        self._extractor = EntityExtractor()

    # ------------------------------------------------------------------
    # BaseAgent interface
    # ------------------------------------------------------------------

    async def execute(self, task: dict[str, Any]) -> dict[str, Any]:
        """
        Normalise, extract, and persist all crawled pages.

        Returns
        -------
        dict
            ``ingested`` (list of per-page result dicts),
            ``entity_count`` (int).
        """
        crawled: list[dict[str, Any]] = task.get("crawled", [])
        if not crawled:
            log.warning("data_ingestor.no_input")
            return {"ingested": [], "entity_count": 0}

        ingested: list[dict[str, Any]] = []
        total_entities = 0

        for item in crawled:
            if item.get("status") != "ok":
                continue

            url: str = item.get("url", "")
            path: str = item.get("path", "")

            try:
                html = _read_file(path)
                parsed = self._parser.parse(html, source_url=url)
                entities = self._extractor.extract(parsed["text"])

                # Persist to database (stub — replace with async DB call).
                await self._persist(url=url, parsed=parsed, entities=entities)

                total_entities += len(entities)
                ingested.append(
                    {
                        "url": url,
                        "status": "ingested",
                        "entity_count": len(entities),
                        "language": parsed.get("language"),
                        "title": parsed.get("title"),
                    }
                )
                log.debug(
                    "data_ingestor.page_ingested",
                    url=url,
                    entities=len(entities),
                )

            except Exception as exc:
                log.warning(
                    "data_ingestor.page_failed",
                    url=url,
                    path=path,
                    error=str(exc),
                )
                ingested.append({"url": url, "status": "failed", "error": str(exc)})

        log.info(
            "data_ingestor.complete",
            pages=len(ingested),
            total_entities=total_entities,
        )
        return {"ingested": ingested, "entity_count": total_entities}

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    async def _persist(
        self,
        url: str,
        parsed: dict[str, Any],
        entities: list[dict[str, Any]],
    ) -> None:
        """
        Persist parsed page and entities to the database.

        Production implementation should use an injected async DB session
        and the SQLAlchemy models in ``discovery.db.models``.
        """
        log.debug(
            "data_ingestor.persist",
            url=url,
            entity_count=len(entities),
        )


def _read_file(path: str) -> str:
    """Read raw HTML from *path*, returning an empty string on error."""
    from pathlib import Path

    try:
        return Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise OSError(f"Cannot read HTML file {path!r}: {exc}") from exc
