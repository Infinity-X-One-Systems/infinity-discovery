"""
SemanticKnowledgeGraph — In-memory knowledge graph with JSON persistence.

Nodes represent entities (person, company, topic, event, product, …).
Edges carry weight, timestamp, and confidence attributes.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from discovery.logger import get_logger

log = get_logger(__name__)


class SemanticKnowledgeGraph:
    """
    Lightweight in-memory knowledge graph backed by a nested dict
    structure.  Supports persistence to / restoration from JSON.

    Parameters
    ----------
    persist_path:
        Optional file path for JSON persistence.  If provided, the graph
        is loaded from the file on construction (if it exists) and
        auto-saved on every mutation.
    """

    def __init__(self, persist_path: str | Path | None = None) -> None:
        self._nodes: dict[str, dict[str, Any]] = {}
        self._edges: dict[str, list[dict[str, Any]]] = {}
        self._persist_path = Path(persist_path) if persist_path else None

        if self._persist_path and self._persist_path.exists():
            self._load()

    # ------------------------------------------------------------------
    # Node operations
    # ------------------------------------------------------------------

    def add_node(
        self,
        node_id: str,
        node_type: str = "entity",
        attributes: dict[str, Any] | None = None,
    ) -> None:
        """
        Add or update a node.

        Parameters
        ----------
        node_id:
            Unique identifier (typically the entity text).
        node_type:
            Semantic type: entity | person | company | topic | event | product.
        attributes:
            Arbitrary metadata merged into the node record.
        """
        if not node_id:
            return
        if node_id not in self._nodes:
            self._nodes[node_id] = {
                "id": node_id,
                "type": node_type,
                "created_at": time.time(),
                "updated_at": time.time(),
            }
        else:
            self._nodes[node_id]["updated_at"] = time.time()

        if attributes:
            self._nodes[node_id].update(attributes)

        self._maybe_persist()

    def get_node(self, node_id: str) -> dict[str, Any] | None:
        """Return the node record for *node_id*, or None."""
        return self._nodes.get(node_id)

    def query_nodes(
        self,
        node_type: str | None = None,
        min_confidence: float = 0.0,
    ) -> list[dict[str, Any]]:
        """
        Return nodes matching optional filters.

        Parameters
        ----------
        node_type:
            Filter by node type if provided.
        min_confidence:
            Minimum confidence attribute value (default 0.0 = all).
        """
        results = []
        for node in self._nodes.values():
            if node_type and node.get("type") != node_type:
                continue
            if node.get("confidence", 1.0) < min_confidence:
                continue
            results.append(node)
        return results

    # ------------------------------------------------------------------
    # Edge operations
    # ------------------------------------------------------------------

    def add_edge(
        self,
        source: str,
        target: str,
        edge_type: str = "related",
        weight: float = 1.0,
        attributes: dict[str, Any] | None = None,
    ) -> None:
        """
        Add a directed edge from *source* to *target*.

        Nodes are auto-created if they do not exist.
        """
        if not source or not target:
            return
        # Auto-create nodes.
        self.add_node(source)
        self.add_node(target)

        edge: dict[str, Any] = {
            "target": target,
            "type": edge_type,
            "weight": round(weight, 6),
            "timestamp": time.time(),
            "confidence": 1.0,
        }
        if attributes:
            edge.update(attributes)

        self._edges.setdefault(source, []).append(edge)
        self._maybe_persist()

    def get_neighbors(
        self,
        node_id: str,
        edge_type: str | None = None,
    ) -> list[dict[str, Any]]:
        """
        Return outgoing edges from *node_id*.

        Parameters
        ----------
        edge_type:
            Filter by edge type if provided.
        """
        edges = self._edges.get(node_id, [])
        if edge_type:
            edges = [e for e in edges if e.get("type") == edge_type]
        return edges

    # ------------------------------------------------------------------
    # Export / persistence
    # ------------------------------------------------------------------

    def export_json(self) -> str:
        """Serialise the full graph to a JSON string."""
        return json.dumps(
            {"nodes": self._nodes, "edges": self._edges},
            ensure_ascii=False,
            indent=2,
        )

    def summary(self) -> dict[str, int]:
        """Return a lightweight summary dict."""
        return {
            "node_count": len(self._nodes),
            "edge_count": sum(len(v) for v in self._edges.values()),
        }

    def _maybe_persist(self) -> None:
        if self._persist_path is None:
            return
        try:
            self._persist_path.parent.mkdir(parents=True, exist_ok=True)
            self._persist_path.write_text(self.export_json(), encoding="utf-8")
        except OSError as exc:
            log.warning("knowledge_graph.persist_failed", error=str(exc))

    def _load(self) -> None:
        try:
            data = json.loads(self._persist_path.read_text(encoding="utf-8"))  # type: ignore[union-attr]
            self._nodes = data.get("nodes", {})
            self._edges = data.get("edges", {})
            log.info(
                "knowledge_graph.loaded",
                path=str(self._persist_path),
                nodes=len(self._nodes),
            )
        except (OSError, json.JSONDecodeError) as exc:
            log.warning("knowledge_graph.load_failed", error=str(exc))
