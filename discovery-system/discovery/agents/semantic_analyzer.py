"""
SemanticAnalyzerAgent — Entity extraction and knowledge-graph population.

Calls the AIAnalysisEngine to derive entities and relationships from
ingested text, then stores results in the SemanticKnowledgeGraph.
"""

from __future__ import annotations

from typing import Any

from discovery.agents.base_agent import BaseAgent
from discovery.analysis.ai_engine import AIAnalysisEngine
from discovery.graph.knowledge_graph import SemanticKnowledgeGraph
from discovery.logger import get_logger

log = get_logger(__name__)


class SemanticAnalyzerAgent(BaseAgent):
    """
    Performs semantic analysis on ingested content.

    Extracts named entities and relationships, derives topics and
    sentiment, then populates the shared knowledge graph.

    Expected *task* keys
    --------------------
    - ``ingested`` (list[dict]): Output from DataIngestorAgent — each
      item has ``url``, ``text`` (optional), ``entity_count``.
    - ``texts`` (list[str], optional): Raw text snippets to analyse
      directly (alternative to file-based ``ingested``).
    """

    def __init__(
        self,
        knowledge_graph: SemanticKnowledgeGraph | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(name="SemanticAnalyzerAgent", **kwargs)
        self._engine = AIAnalysisEngine()
        self._graph = knowledge_graph or SemanticKnowledgeGraph()

    # ------------------------------------------------------------------
    # BaseAgent interface
    # ------------------------------------------------------------------

    async def execute(self, task: dict[str, Any]) -> dict[str, Any]:
        """
        Analyse text sources and update the knowledge graph.

        Returns
        -------
        dict
            ``entities`` (list), ``relationships`` (list),
            ``topics`` (list), ``graph_summary`` (dict).
        """
        texts: list[str] = task.get("texts", [])
        ingested: list[dict[str, Any]] = task.get("ingested", [])

        # Collect texts from both sources.
        all_texts: list[tuple[str, str]] = []  # (source_url, text)
        for t in texts:
            all_texts.append(("", t))
        for item in ingested:
            text = item.get("text") or item.get("title") or ""
            if text:
                all_texts.append((item.get("url", ""), text))

        if not all_texts:
            log.warning("semantic_analyzer.no_text")
            return {
                "entities": [],
                "relationships": [],
                "topics": [],
                "graph_summary": self._graph.summary(),
            }

        all_entities: list[dict[str, Any]] = []
        all_relationships: list[dict[str, Any]] = []
        all_topics: list[str] = []

        for source_url, text in all_texts:
            try:
                analysis = await self._engine.analyse(text)

                entities: list[dict[str, Any]] = analysis.get("entities", [])
                relationships: list[dict[str, Any]] = analysis.get("relationships", [])
                topics: list[str] = analysis.get("topics", [])

                # Populate knowledge graph.
                for ent in entities:
                    self._graph.add_node(
                        node_id=ent.get("text", ""),
                        node_type=ent.get("label", "entity"),
                        attributes={
                            "confidence": ent.get("confidence", 0.0),
                            "source_url": source_url,
                        },
                    )
                for rel in relationships:
                    self._graph.add_edge(
                        source=rel.get("source", ""),
                        target=rel.get("target", ""),
                        edge_type=rel.get("type", "related"),
                        weight=rel.get("weight", 1.0),
                        attributes={"source_url": source_url},
                    )

                all_entities.extend(entities)
                all_relationships.extend(relationships)
                all_topics.extend(topics)

            except Exception as exc:
                log.warning(
                    "semantic_analyzer.text_failed",
                    source_url=source_url,
                    error=str(exc),
                )

        unique_topics = list(dict.fromkeys(all_topics))  # preserve order, deduplicate

        log.info(
            "semantic_analyzer.complete",
            entities=len(all_entities),
            relationships=len(all_relationships),
            topics=len(unique_topics),
        )

        return {
            "entities": all_entities,
            "relationships": all_relationships,
            "topics": unique_topics,
            "graph_summary": self._graph.summary(),
        }
