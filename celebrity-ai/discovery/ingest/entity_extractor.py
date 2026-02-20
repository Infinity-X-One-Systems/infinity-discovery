"""
EntityExtractor — spaCy-based Named Entity Recognition pipeline.

Extracts entities of interest from plain text with confidence scores
and taxonomy classification.
"""

from __future__ import annotations

import re
from typing import Any

from discovery.logger import get_logger

log = get_logger(__name__)

# Entity types to keep (spaCy label → our taxonomy label).
_ENTITY_TAXONOMY: dict[str, str] = {
    "PERSON": "person",
    "ORG": "organisation",
    "GPE": "location",
    "LOC": "location",
    "PRODUCT": "product",
    "EVENT": "event",
    "DATE": "date",
    "MONEY": "money",
    "WORK_OF_ART": "work_of_art",
    "LAW": "law",
    "NORP": "group",
    "FAC": "facility",
}

_ALLOWED_SPACY_LABELS = frozenset(_ENTITY_TAXONOMY.keys())

# Regex pattern to filter obviously bad entities.
_BAD_ENTITY_RE = re.compile(r"^[\W\d_]+$")


class EntityExtractor:
    """
    Extracts named entities from plain text using spaCy NER.

    The spaCy model is loaded lazily on first use to avoid slowing down
    import time.

    Parameters
    ----------
    model_name:
        spaCy model to load (default ``"en_core_web_sm"``).
    """

    def __init__(self, model_name: str = "en_core_web_sm") -> None:
        self._model_name = model_name
        self._nlp: Any = None  # lazy-loaded

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def extract(self, text: str) -> list[dict[str, Any]]:
        """
        Extract named entities from *text*.

        Parameters
        ----------
        text:
            Plain text to analyse.

        Returns
        -------
        list[dict]
            Each dict has keys: ``text``, ``label``, ``taxonomy``,
            ``start``, ``end``, ``confidence``.
        """
        if not text or not text.strip():
            return []

        nlp = self._get_nlp()
        if nlp is None:
            return self._fallback_extract(text)

        try:
            doc = nlp(text[:100_000])  # spaCy has a token limit per model
        except Exception as exc:
            log.warning("entity_extractor.spacy_failed", error=str(exc))
            return self._fallback_extract(text)

        entities: list[dict[str, Any]] = []
        seen: set[str] = set()

        for ent in doc.ents:
            if ent.label_ not in _ALLOWED_SPACY_LABELS:
                continue
            ent_text = ent.text.strip()
            if not ent_text or _BAD_ENTITY_RE.match(ent_text):
                continue
            key = (ent_text.lower(), ent.label_)
            if key in seen:
                continue
            seen.add(key)

            taxonomy = _ENTITY_TAXONOMY.get(ent.label_, "unknown")
            confidence = _estimate_confidence(ent)

            entities.append(
                {
                    "text": ent_text,
                    "label": ent.label_,
                    "taxonomy": taxonomy,
                    "start": ent.start_char,
                    "end": ent.end_char,
                    "confidence": round(confidence, 4),
                }
            )

        log.debug("entity_extractor.done", entity_count=len(entities))
        return entities

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _get_nlp(self) -> Any:
        """Load spaCy model lazily; return None if unavailable."""
        if self._nlp is not None:
            return self._nlp
        try:
            import spacy  # noqa: PLC0415

            self._nlp = spacy.load(self._model_name)
            log.info("entity_extractor.model_loaded", model=self._model_name)
        except (ImportError, OSError) as exc:
            log.warning(
                "entity_extractor.model_unavailable",
                model=self._model_name,
                error=str(exc),
            )
            self._nlp = None
        return self._nlp

    @staticmethod
    def _fallback_extract(text: str) -> list[dict[str, Any]]:
        """
        Simple regex-based fallback when spaCy is unavailable.

        Detects only ALL_CAPS or Title Case multi-word phrases as
        potential entities with low confidence.
        """
        pattern = re.compile(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)\b")
        entities: list[dict[str, Any]] = []
        seen: set[str] = set()
        for match in pattern.finditer(text):
            ent_text = match.group(1)
            if ent_text in seen:
                continue
            seen.add(ent_text)
            entities.append(
                {
                    "text": ent_text,
                    "label": "UNKNOWN",
                    "taxonomy": "unknown",
                    "start": match.start(),
                    "end": match.end(),
                    "confidence": 0.3,
                }
            )
        return entities


def _estimate_confidence(ent: Any) -> float:
    """
    Estimate entity confidence from spaCy token data.

    spaCy doesn't expose per-entity probabilities directly; we use a
    proxy based on token vector norms.
    """
    try:
        norms = [t.vector_norm for t in ent if t.vector_norm > 0]
        if norms:
            avg_norm = sum(norms) / len(norms)
            # Normalise to 0.5–0.99 range.
            return min(0.99, 0.5 + avg_norm / 200.0)
    except Exception:
        pass
    return 0.75  # default moderate confidence
