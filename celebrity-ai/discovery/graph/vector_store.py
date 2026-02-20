"""
VectorStoreClient — Interface to the Qdrant vector store.

Handles document upsert, similarity search, and collection management.
Supports both sentence-transformers and OpenAI embeddings.
"""

from __future__ import annotations

from typing import Any

from discovery.config import settings
from discovery.logger import get_logger

log = get_logger(__name__)

_DEFAULT_VECTOR_DIM = 384  # sentence-transformers/all-MiniLM-L6-v2


class VectorStoreClient:
    """
    Thin abstraction over Qdrant for document embedding storage and
    nearest-neighbour retrieval.

    Parameters
    ----------
    collection_name:
        Qdrant collection to use (default from settings).
    embedding_backend:
        ``"sentence_transformers"`` (default) or ``"openai"``.
    """

    def __init__(
        self,
        collection_name: str | None = None,
        embedding_backend: str = "sentence_transformers",
    ) -> None:
        self._collection = collection_name or settings.qdrant_collection
        self._backend = embedding_backend
        self._client: Any = None  # lazy-loaded
        self._encoder: Any = None  # lazy-loaded

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def upsert_document(
        self,
        doc_id: str,
        text: str,
        metadata: dict[str, Any] | None = None,
    ) -> bool:
        """
        Embed *text* and upsert it into the Qdrant collection.

        Parameters
        ----------
        doc_id:
            Unique document identifier.
        text:
            Text to embed.
        metadata:
            Optional payload stored alongside the vector.

        Returns
        -------
        bool
            True on success.
        """
        try:
            client = self._get_client()
            vector = self._embed(text)
            self._ensure_collection(client, len(vector))

            from qdrant_client.models import PointStruct  # noqa: PLC0415

            point = PointStruct(
                id=_str_to_int_id(doc_id),
                vector=vector,
                payload={"doc_id": doc_id, "text": text[:1000], **(metadata or {})},
            )
            client.upsert(collection_name=self._collection, points=[point])
            log.debug("vector_store.upserted", doc_id=doc_id)
            return True
        except Exception as exc:
            log.error("vector_store.upsert_failed", doc_id=doc_id, error=str(exc))
            return False

    def search_similar(
        self,
        query_text: str,
        top_k: int = 10,
        score_threshold: float = 0.5,
    ) -> list[dict[str, Any]]:
        """
        Find the *top_k* most similar documents to *query_text*.

        Returns
        -------
        list[dict]
            Each dict has ``doc_id``, ``score``, ``payload``.
        """
        try:
            client = self._get_client()
            vector = self._embed(query_text)
            hits = client.search(
                collection_name=self._collection,
                query_vector=vector,
                limit=top_k,
                score_threshold=score_threshold,
            )
            return [
                {
                    "doc_id": hit.payload.get("doc_id", str(hit.id)),
                    "score": hit.score,
                    "payload": hit.payload,
                }
                for hit in hits
            ]
        except Exception as exc:
            log.error("vector_store.search_failed", error=str(exc))
            return []

    def delete_collection(self) -> bool:
        """Delete the entire Qdrant collection."""
        try:
            client = self._get_client()
            client.delete_collection(collection_name=self._collection)
            log.info("vector_store.collection_deleted", collection=self._collection)
            return True
        except Exception as exc:
            log.error("vector_store.delete_failed", error=str(exc))
            return False

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client
        from qdrant_client import QdrantClient  # noqa: PLC0415

        self._client = QdrantClient(
            url=settings.qdrant_url,
            api_key=settings.qdrant_api_key,
        )
        return self._client

    def _embed(self, text: str) -> list[float]:
        """Return an embedding vector for *text*."""
        if self._backend == "openai":
            return self._embed_openai(text)
        return self._embed_sentence_transformers(text)

    def _embed_sentence_transformers(self, text: str) -> list[float]:
        if self._encoder is None:
            from sentence_transformers import SentenceTransformer  # noqa: PLC0415

            self._encoder = SentenceTransformer("all-MiniLM-L6-v2")
        vector: list[float] = self._encoder.encode(text).tolist()
        return vector

    def _embed_openai(self, text: str) -> list[float]:
        import openai  # noqa: PLC0415

        client = openai.OpenAI(api_key=settings.openai_api_key)
        response = client.embeddings.create(
            input=text,
            model="text-embedding-3-small",
        )
        return response.data[0].embedding

    def _ensure_collection(self, client: Any, vector_size: int) -> None:
        """Create the Qdrant collection if it does not exist."""
        from qdrant_client.models import Distance, VectorParams  # noqa: PLC0415

        existing = [c.name for c in client.get_collections().collections]
        if self._collection not in existing:
            client.create_collection(
                collection_name=self._collection,
                vectors_config=VectorParams(
                    size=vector_size,
                    distance=Distance.COSINE,
                ),
            )
            log.info(
                "vector_store.collection_created",
                collection=self._collection,
                size=vector_size,
            )


def _str_to_int_id(doc_id: str) -> int:
    """Convert a string ID to a stable integer for Qdrant."""
    import hashlib

    return int(hashlib.sha256(doc_id.encode()).hexdigest()[:15], 16)
