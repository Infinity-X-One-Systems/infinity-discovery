"""
RelationshipGraphBuilder — Builds an entity co-occurrence relationship graph.

Derives edges between entities based on co-occurrence within a text
window, weighting them by frequency and proximity.
"""

from __future__ import annotations

import json
from collections import defaultdict
from typing import Any

from discovery.logger import get_logger

log = get_logger(__name__)

_DEFAULT_WINDOW = 5  # entities within this span are considered co-occurring


class RelationshipGraphBuilder:
    """
    Constructs a weighted, undirected entity relationship graph from
    lists of extracted entities.

    Usage::

        builder = RelationshipGraphBuilder()
        builder.add_entities(entities, source_url="https://example.com")
        graph_json = builder.export_json()

    Parameters
    ----------
    window_size:
        Number of entities on each side of an entity to consider
        as co-occurring.
    """

    def __init__(self, window_size: int = _DEFAULT_WINDOW) -> None:
        self._window_size = window_size
        # nodes: {entity_text: {"count": int, "taxonomy": str, ...}}
        self._nodes: dict[str, dict[str, Any]] = {}
        # edges: {(src, tgt): {"weight": float, "count": int}}
        self._edges: dict[tuple[str, str], dict[str, Any]] = defaultdict(
            lambda: {"weight": 0.0, "count": 0, "sources": []}
        )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def add_entities(
        self,
        entities: list[dict[str, Any]],
        source_url: str = "",
    ) -> None:
        """
        Process a list of entity dicts (from EntityExtractor) and update
        the graph.

        Parameters
        ----------
        entities:
            List of entity dicts with at least ``text`` and ``taxonomy``.
        source_url:
            Originating URL for provenance tracking.
        """
        if not entities:
            return

        texts = [e.get("text", "") for e in entities]

        for i, entity in enumerate(entities):
            ent_text = entity.get("text", "")
            if not ent_text:
                continue

            # Upsert node.
            if ent_text not in self._nodes:
                self._nodes[ent_text] = {
                    "taxonomy": entity.get("taxonomy", "unknown"),
                    "label": entity.get("label", "UNKNOWN"),
                    "count": 0,
                    "sources": [],
                }
            self._nodes[ent_text]["count"] += 1
            if source_url and source_url not in self._nodes[ent_text]["sources"]:
                self._nodes[ent_text]["sources"].append(source_url)

            # Build co-occurrence edges.
            window_start = max(0, i - self._window_size)
            window_end = min(len(texts), i + self._window_size + 1)
            for j in range(window_start, window_end):
                if j == i:
                    continue
                neighbour = texts[j]
                if not neighbour or neighbour == ent_text:
                    continue
                edge_key = _canonical_edge(ent_text, neighbour)
                proximity_weight = 1.0 / (abs(i - j) + 1)
                self._edges[edge_key]["weight"] = round(
                    self._edges[edge_key]["weight"] + proximity_weight, 6
                )
                self._edges[edge_key]["count"] += 1
                if (
                    source_url
                    and source_url not in self._edges[edge_key]["sources"]
                ):
                    self._edges[edge_key]["sources"].append(source_url)

        log.debug(
            "relationship_graph.updated",
            nodes=len(self._nodes),
            edges=len(self._edges),
        )

    def export_json(self) -> str:
        """
        Export the graph as a JSON string in node-link format.

        Returns
        -------
        str
            JSON representation with ``nodes`` and ``edges`` arrays.
        """
        nodes_list = [
            {"id": text, **attrs} for text, attrs in self._nodes.items()
        ]
        edges_list = [
            {
                "source": src,
                "target": tgt,
                "weight": attrs["weight"],
                "count": attrs["count"],
                "sources": attrs["sources"],
            }
            for (src, tgt), attrs in self._edges.items()
        ]
        graph = {"nodes": nodes_list, "edges": edges_list}
        return json.dumps(graph, ensure_ascii=False, indent=2)

    def to_dict(self) -> dict[str, Any]:
        """Return the graph as a Python dict (nodes + edges)."""
        return json.loads(self.export_json())

    def node_count(self) -> int:
        return len(self._nodes)

    def edge_count(self) -> int:
        return len(self._edges)

    def clear(self) -> None:
        """Reset the graph."""
        self._nodes.clear()
        self._edges.clear()


# ---------------------------------------------------------------------------
# Module-level helpers
# ---------------------------------------------------------------------------

def _canonical_edge(a: str, b: str) -> tuple[str, str]:
    """Return a canonical (sorted) edge key to avoid duplicates."""
    return (a, b) if a < b else (b, a)
