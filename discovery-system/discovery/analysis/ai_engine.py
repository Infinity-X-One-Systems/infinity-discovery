"""
AIAnalysisEngine — Topic clustering, sentiment, credibility, and trend detection.

Combines scikit-learn LDA, lightweight sentiment heuristics, source
credibility scoring, and LangChain-powered summarisation.
"""

from __future__ import annotations

import re
from typing import Any

from discovery.logger import get_logger

log = get_logger(__name__)

_POSITIVE_WORDS = frozenset(
    [
        "growth", "innovation", "success", "strong", "positive", "leading",
        "award", "record", "launch", "partnership", "profit", "milestone",
    ]
)
_NEGATIVE_WORDS = frozenset(
    [
        "decline", "loss", "risk", "failure", "lawsuit", "scandal",
        "warning", "drop", "shutdown", "controversy", "layoff", "breach",
    ]
)

# High-credibility TLDs / domain patterns.
_CREDIBLE_DOMAINS = re.compile(
    r"\.(gov|edu|ac\.[a-z]{2}|mil)$|"
    r"(reuters|apnews|bbc|nytimes|wsj|ft\.com|bloomberg|theguardian)",
    re.IGNORECASE,
)


class AIAnalysisEngine:
    """
    Multi-faceted analysis engine for discovery content.

    Methods
    -------
    analyse(text, source_url):
        Run full analysis pipeline on *text*.
    """

    def __init__(self) -> None:
        self._vectorizer: Any = None  # lazy-loaded sklearn TfidfVectorizer
        self._lda: Any = None  # lazy-loaded LatentDirichletAllocation
        self._llm_client: Any = None  # lazy-loaded LLMClient

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def analyse(
        self,
        text: str,
        source_url: str = "",
    ) -> dict[str, Any]:
        """
        Run the full analysis pipeline.

        Parameters
        ----------
        text:
            Plain text to analyse.
        source_url:
            Originating URL for credibility scoring.

        Returns
        -------
        dict
            Keys: ``entities``, ``relationships``, ``topics``,
            ``sentiment``, ``credibility_score``, ``summary``,
            ``competitive_signals``, ``historical_relevance``.
        """
        if not text:
            return _empty_result()

        log.debug("ai_engine.analysing", text_length=len(text))

        topics = self._extract_topics(text)
        sentiment = _analyse_sentiment(text)
        credibility = _score_credibility(source_url)
        competitive = _detect_competitive_signals(text)
        historical = _historical_relevance_score(text)

        # Entity extraction via lightweight regex (spaCy used in EntityExtractor).
        entities = _simple_entity_heuristic(text)

        # Derive simple co-occurrence relationships from entities.
        relationships = _derive_relationships(entities)

        # LLM summary (optional — falls back gracefully).
        summary = await self._llm_summary(text)

        return {
            "entities": entities,
            "relationships": relationships,
            "topics": topics,
            "sentiment": sentiment,
            "credibility_score": credibility,
            "competitive_signals": competitive,
            "historical_relevance": historical,
            "summary": summary,
        }

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _extract_topics(self, text: str, n_topics: int = 5) -> list[str]:
        """
        Run LDA topic modelling and return the top topic keywords.
        Falls back to TF-IDF keyword extraction if sklearn is unavailable.
        """
        try:
            from sklearn.decomposition import LatentDirichletAllocation  # noqa: PLC0415
            from sklearn.feature_extraction.text import TfidfVectorizer  # noqa: PLC0415

            sentences = _split_sentences(text)
            if len(sentences) < 3:
                return _tfidf_keywords(text)

            vectorizer = TfidfVectorizer(
                max_features=200,
                stop_words="english",
                min_df=1,
            )
            dtm = vectorizer.fit_transform(sentences)
            lda = LatentDirichletAllocation(
                n_components=min(n_topics, len(sentences)),
                max_iter=10,
                random_state=42,
            )
            lda.fit(dtm)

            feature_names = vectorizer.get_feature_names_out()
            topics: list[str] = []
            for topic_idx, topic in enumerate(lda.components_):
                top_words = [
                    feature_names[i] for i in topic.argsort()[:-6:-1]
                ]
                topics.append(" + ".join(top_words))
            return topics

        except Exception as exc:
            log.debug("ai_engine.lda_failed", error=str(exc))
            return _tfidf_keywords(text)

    async def _llm_summary(self, text: str) -> str:
        """Generate a short summary via LLM (graceful fallback)."""
        try:
            from discovery.analysis.llm_client import LLMClient  # noqa: PLC0415

            if self._llm_client is None:
                self._llm_client = LLMClient()
            return await self._llm_client.generate_summary(text[:4000])
        except Exception as exc:
            log.debug("ai_engine.llm_summary_failed", error=str(exc))
            # Return first 300 chars as a naive summary.
            return text[:300].strip()


# ---------------------------------------------------------------------------
# Module-level helpers
# ---------------------------------------------------------------------------

def _empty_result() -> dict[str, Any]:
    return {
        "entities": [],
        "relationships": [],
        "topics": [],
        "sentiment": {"label": "neutral", "score": 0.0},
        "credibility_score": 0.5,
        "competitive_signals": [],
        "historical_relevance": 0.5,
        "summary": "",
    }


def _analyse_sentiment(text: str) -> dict[str, Any]:
    """Lightweight lexicon-based sentiment (no ML dependency)."""
    words = set(re.findall(r"\b\w+\b", text.lower()))
    pos = len(words & _POSITIVE_WORDS)
    neg = len(words & _NEGATIVE_WORDS)
    total = pos + neg
    if total == 0:
        return {"label": "neutral", "score": 0.0}
    score = (pos - neg) / total
    label = "positive" if score > 0.1 else ("negative" if score < -0.1 else "neutral")
    return {"label": label, "score": round(score, 4)}


def _score_credibility(source_url: str) -> float:
    """Return a 0–1 credibility score based on the source domain."""
    if not source_url:
        return 0.5
    if _CREDIBLE_DOMAINS.search(source_url):
        return 0.9
    if source_url.startswith("https://"):
        return 0.65
    return 0.4


def _detect_competitive_signals(text: str) -> list[str]:
    """Identify competitive indicator phrases in text."""
    patterns = [
        r"\bmarket\s+leader\b",
        r"\bcompetitor\b",
        r"\bmarket\s+share\b",
        r"\bindustry\s+disrupt",
        r"\bIPO\b",
        r"\bacquisition\b",
        r"\bmerger\b",
        r"\blaunch(?:ed|ing)?\b.{0,20}product",
    ]
    signals: list[str] = []
    for pattern in patterns:
        if re.search(pattern, text, re.IGNORECASE):
            signals.append(pattern.replace(r"\b", "").replace("\\", ""))
    return signals


def _historical_relevance_score(text: str) -> float:
    """
    Estimate how historically significant / evergreen the content is.

    Proxy: presence of year references and proper nouns.
    """
    years = re.findall(r"\b(19|20)\d{2}\b", text)
    proper_nouns = re.findall(r"\b[A-Z][a-z]{2,}\b", text)
    score = min(1.0, 0.3 + len(years) * 0.05 + len(proper_nouns) * 0.01)
    return round(score, 4)


def _simple_entity_heuristic(text: str) -> list[dict[str, Any]]:
    """Very lightweight Title-Case entity detection (used inside the engine)."""
    pattern = re.compile(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)\b")
    seen: set[str] = set()
    entities: list[dict[str, Any]] = []
    for match in pattern.finditer(text):
        ent_text = match.group(1)
        if ent_text not in seen:
            seen.add(ent_text)
            entities.append(
                {
                    "text": ent_text,
                    "label": "UNKNOWN",
                    "confidence": 0.5,
                }
            )
    return entities[:50]


def _derive_relationships(
    entities: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Create simple co-occurrence relationships from adjacent entities."""
    relationships: list[dict[str, Any]] = []
    for i in range(len(entities) - 1):
        src = entities[i].get("text", "")
        tgt = entities[i + 1].get("text", "")
        if src and tgt:
            relationships.append(
                {"source": src, "target": tgt, "type": "co_occurs", "weight": 1.0}
            )
    return relationships


def _split_sentences(text: str) -> list[str]:
    sentences = re.split(r"(?<=[.!?])\s+", text)
    return [s.strip() for s in sentences if len(s.strip()) > 20]


def _tfidf_keywords(text: str, top_n: int = 10) -> list[str]:
    """Return top TF-IDF keywords as a fallback for topic extraction."""
    words = re.findall(r"\b[a-zA-Z]{4,}\b", text.lower())
    stopwords = {
        "this", "that", "with", "have", "from", "they", "were", "been",
        "will", "would", "could", "should", "their", "about", "which",
    }
    freq: dict[str, int] = {}
    for w in words:
        if w not in stopwords:
            freq[w] = freq.get(w, 0) + 1
    return sorted(freq, key=freq.get, reverse=True)[:top_n]  # type: ignore[arg-type]
