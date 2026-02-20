"""
LLMClient — Unified async client for OpenAI and Anthropic.

Provides high-level methods for text analysis, entity extraction,
summarisation, and recommendation generation with automatic fallback
and token-usage tracking.
"""

from __future__ import annotations

import json
from typing import Any

from discovery.config import settings
from discovery.logger import get_logger

log = get_logger(__name__)


class LLMClient:
    """
    Unified LLM client with fallback chain: OpenAI → Anthropic → mock.

    Token usage is tracked across the session in ``self.token_usage``.
    """

    def __init__(self) -> None:
        self.token_usage: dict[str, int] = {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
        }
        self._openai_client: Any = None
        self._anthropic_client: Any = None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def analyse_text(self, text: str) -> dict[str, Any]:
        """
        Analyse *text* and return structured insights.

        Returns
        -------
        dict
            Keys: ``sentiment``, ``key_themes``, ``named_entities``,
            ``summary``.
        """
        prompt = (
            "Analyse the following text and respond with a JSON object containing:\n"
            "- sentiment (positive/negative/neutral)\n"
            "- key_themes (list of up to 5 theme strings)\n"
            "- named_entities (list of {text, type} objects)\n"
            "- summary (2-sentence summary)\n\n"
            f"Text:\n{text[:3000]}"
        )
        raw = await self._call(prompt, max_tokens=600)
        return _parse_json_response(raw, default={"summary": raw})

    async def extract_entities(self, text: str) -> list[dict[str, Any]]:
        """
        Extract named entities from *text* via LLM.

        Returns
        -------
        list[dict]
            Each dict has ``text``, ``type``, ``confidence``.
        """
        prompt = (
            "Extract all named entities (person, org, location, product, event) "
            "from the text below. Respond with a JSON array, each item having "
            "keys: text, type, confidence (0-1).\n\n"
            f"Text:\n{text[:3000]}"
        )
        raw = await self._call(prompt, max_tokens=800)
        parsed = _parse_json_response(raw, default=[])
        return parsed if isinstance(parsed, list) else []

    async def generate_summary(self, text: str) -> str:
        """
        Generate a concise 3-sentence summary of *text*.

        Returns
        -------
        str
            Summary string.
        """
        prompt = (
            "Write a concise 3-sentence summary of the following text.\n\n"
            f"Text:\n{text[:4000]}"
        )
        return await self._call(prompt, max_tokens=300)

    async def generate_recommendations(self, prompt: str) -> str:
        """
        Generate free-form recommendations for the given *prompt*.

        Returns
        -------
        str
            Raw LLM output (may contain JSON code blocks).
        """
        return await self._call(prompt, max_tokens=1200)

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    async def _call(self, prompt: str, max_tokens: int = 500) -> str:
        """Attempt OpenAI, fall back to Anthropic, then mock."""
        if settings.openai_api_key:
            try:
                return await self._call_openai(prompt, max_tokens)
            except Exception as exc:
                log.warning("llm_client.openai_failed", error=str(exc))

        if settings.anthropic_api_key:
            try:
                return await self._call_anthropic(prompt, max_tokens)
            except Exception as exc:
                log.warning("llm_client.anthropic_failed", error=str(exc))

        log.warning("llm_client.using_mock")
        return self._mock_response(prompt)

    async def _call_openai(self, prompt: str, max_tokens: int) -> str:
        import openai  # noqa: PLC0415

        if self._openai_client is None:
            self._openai_client = openai.AsyncOpenAI(api_key=settings.openai_api_key)

        response = await self._openai_client.chat.completions.create(
            model=settings.openai_model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=max_tokens,
        )
        usage = response.usage
        if usage:
            self._track_usage(
                prompt_tokens=usage.prompt_tokens,
                completion_tokens=usage.completion_tokens,
            )
        return response.choices[0].message.content or ""

    async def _call_anthropic(self, prompt: str, max_tokens: int) -> str:
        import anthropic  # noqa: PLC0415

        if self._anthropic_client is None:
            self._anthropic_client = anthropic.AsyncAnthropic(
                api_key=settings.anthropic_api_key
            )

        message = await self._anthropic_client.messages.create(
            model=settings.anthropic_model,
            max_tokens=max_tokens,
            messages=[{"role": "user", "content": prompt}],
        )
        usage = message.usage
        if usage:
            self._track_usage(
                prompt_tokens=usage.input_tokens,
                completion_tokens=usage.output_tokens,
            )
        content = message.content
        if content and hasattr(content[0], "text"):
            return content[0].text
        return ""

    def _mock_response(self, prompt: str) -> str:
        """Return a deterministic mock response (testing / offline mode)."""
        return json.dumps(
            {
                "note": "mock_response",
                "prompt_preview": prompt[:100],
                "sentiment": "neutral",
                "key_themes": ["discovery", "analysis"],
                "summary": "Mock summary — no LLM API key configured.",
            }
        )

    def _track_usage(self, prompt_tokens: int, completion_tokens: int) -> None:
        self.token_usage["prompt_tokens"] += prompt_tokens
        self.token_usage["completion_tokens"] += completion_tokens
        self.token_usage["total_tokens"] += prompt_tokens + completion_tokens
        log.debug(
            "llm_client.token_usage",
            **self.token_usage,
        )


# ---------------------------------------------------------------------------
# Module-level helpers
# ---------------------------------------------------------------------------

def _parse_json_response(raw: str, default: Any) -> Any:
    """
    Attempt to extract and parse a JSON object/array from *raw*.

    Tries code-fenced blocks first, then bare JSON, finally returns
    *default*.
    """
    import re

    # Try fenced block.
    match = re.search(r"```(?:json)?\s*([\s\S]+?)\s*```", raw)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass

    # Try raw JSON.
    try:
        return json.loads(raw.strip())
    except json.JSONDecodeError:
        pass

    return default
