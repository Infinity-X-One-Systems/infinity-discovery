"""
Multi-LLM connector supporting OpenAI, Google Gemini, GitHub Copilot,
and local/mock fallback.

All connectors implement the same interface:
  async def chat(messages: list[dict], **kwargs) -> str
  async def embed(text: str) -> list[float]
"""

from __future__ import annotations

import hashlib
import os
from abc import ABC, abstractmethod
from typing import Any

import httpx

from discovery.config import settings
from discovery.logger import get_logger

log = get_logger(__name__)


# ---------------------------------------------------------------------------
# Base
# ---------------------------------------------------------------------------


class BaseLLMConnector(ABC):
    """Abstract base for all LLM connectors."""

    @abstractmethod
    async def chat(self, messages: list[dict], **kwargs: Any) -> str:
        """Send a chat completion request and return the assistant reply."""

    @abstractmethod
    async def embed(self, text: str) -> list[float]:
        """Return an embedding vector for *text*."""

    @property
    def name(self) -> str:
        return self.__class__.__name__


# ---------------------------------------------------------------------------
# OpenAI
# ---------------------------------------------------------------------------


class OpenAIConnector(BaseLLMConnector):
    """
    OpenAI chat connector.

    Attempts to use the ``openai`` package if installed; falls back to a raw
    ``httpx`` POST to ``https://api.openai.com/v1/chat/completions``.
    """

    _BASE = "https://api.openai.com/v1"

    def __init__(self) -> None:
        self._api_key: str | None = settings.openai_api_key or os.getenv("OPENAI_API_KEY")
        self._model: str = settings.openai_model

        # Try to import the official SDK
        try:
            from openai import AsyncOpenAI  # type: ignore[import]

            self._client = AsyncOpenAI(api_key=self._api_key)
            self._use_sdk = True
        except ImportError:
            self._client = None
            self._use_sdk = False

    async def chat(self, messages: list[dict], **kwargs: Any) -> str:
        if not self._api_key:
            raise RuntimeError("OpenAI API key not configured")
        model = kwargs.get("model", self._model)
        if self._use_sdk:
            resp = await self._client.chat.completions.create(
                model=model,
                messages=messages,
                **{k: v for k, v in kwargs.items() if k != "model"},
            )
            return resp.choices[0].message.content or ""
        # Raw httpx fallback
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                f"{self._BASE}/chat/completions",
                headers={"Authorization": f"Bearer {self._api_key}"},
                json={"model": model, "messages": messages, **kwargs},
            )
            resp.raise_for_status()
            return resp.json()["choices"][0]["message"]["content"]

    async def embed(self, text: str) -> list[float]:
        if not self._api_key:
            raise RuntimeError("OpenAI API key not configured")
        model = "text-embedding-3-small"
        if self._use_sdk:
            resp = await self._client.embeddings.create(input=text, model=model)
            return resp.data[0].embedding
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                f"{self._BASE}/embeddings",
                headers={"Authorization": f"Bearer {self._api_key}"},
                json={"model": model, "input": text},
            )
            resp.raise_for_status()
            return resp.json()["data"][0]["embedding"]


# ---------------------------------------------------------------------------
# Gemini
# ---------------------------------------------------------------------------


class GeminiConnector(BaseLLMConnector):
    """
    Google Gemini connector via the Generative Language REST API.

    Reads ``GEMINI_API_KEY`` from the environment.
    """

    _BASE = "https://generativelanguage.googleapis.com/v1beta/models"

    def __init__(self, model: str = "gemini-pro") -> None:
        self._api_key: str | None = os.getenv("GEMINI_API_KEY")
        self._model = model

    async def chat(self, messages: list[dict], **kwargs: Any) -> str:
        if not self._api_key:
            raise RuntimeError("GEMINI_API_KEY not set")
        # Convert OpenAI-style messages to Gemini contents
        contents = [
            {"role": m["role"] if m["role"] != "assistant" else "model", "parts": [{"text": m["content"]}]}
            for m in messages
        ]
        url = f"{self._BASE}/{self._model}:generateContent?key={self._api_key}"
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(url, json={"contents": contents})
            resp.raise_for_status()
            data = resp.json()
        return data["candidates"][0]["content"]["parts"][0]["text"]

    async def embed(self, text: str) -> list[float]:
        if not self._api_key:
            raise RuntimeError("GEMINI_API_KEY not set")
        embed_model = "embedding-001"
        url = f"{self._BASE}/{embed_model}:embedContent?key={self._api_key}"
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                url,
                json={"model": f"models/{embed_model}", "content": {"parts": [{"text": text}]}},
            )
            resp.raise_for_status()
        return resp.json()["embedding"]["values"]


# ---------------------------------------------------------------------------
# Copilot (OpenAI-compatible)
# ---------------------------------------------------------------------------


class CopilotConnector(BaseLLMConnector):
    """
    GitHub Copilot connector — uses the OpenAI-compatible endpoint
    ``https://api.githubcopilot.com/chat/completions`` authenticated with
    a ``GITHUB_TOKEN`` bearer token.
    """

    _BASE = "https://api.githubcopilot.com"

    def __init__(self, model: str = "gpt-4o") -> None:
        self._token: str | None = os.getenv("GITHUB_TOKEN")
        self._model = model

    async def chat(self, messages: list[dict], **kwargs: Any) -> str:
        if not self._token:
            raise RuntimeError("GITHUB_TOKEN not set")
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                f"{self._BASE}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self._token}",
                    "Copilot-Integration-Id": "vscode-chat",
                },
                json={"model": kwargs.get("model", self._model), "messages": messages},
            )
            resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]

    async def embed(self, text: str) -> list[float]:
        # Copilot does not expose an embeddings endpoint; use a deterministic fallback
        return MockLLMConnector().embed_sync(text)


# ---------------------------------------------------------------------------
# Mock (offline / testing)
# ---------------------------------------------------------------------------


class MockLLMConnector(BaseLLMConnector):
    """
    Deterministic mock connector for testing and offline usage.

    Returns a reproducible fake response derived from the input hash so
    tests are stable.
    """

    async def chat(self, messages: list[dict], **kwargs: Any) -> str:
        content = " ".join(m.get("content", "") for m in messages)
        digest = hashlib.sha256(content.encode()).hexdigest()[:8]
        last_user = next(
            (m["content"] for m in reversed(messages) if m.get("role") == "user"), "query"
        )
        return (
            f"[MockLLM] Response for: {last_user[:60]!r} "
            f"(hash={digest}). "
            "Discovered: knowledge systems, AI frameworks, industry patterns, "
            "financial models, automation opportunities."
        )

    async def embed(self, text: str) -> list[float]:
        return self.embed_sync(text)

    def embed_sync(self, text: str) -> list[float]:
        """Return a deterministic 384-dim unit vector derived from *text*."""
        import math

        seed = int(hashlib.md5(text.encode()).hexdigest(), 16)
        dims = 384
        vals = [math.sin(seed * (i + 1) * 0.001) for i in range(dims)]
        norm = math.sqrt(sum(v * v for v in vals)) or 1.0
        return [v / norm for v in vals]


# ---------------------------------------------------------------------------
# Multi-LLM (priority chain)
# ---------------------------------------------------------------------------


class MultiLLMConnector(BaseLLMConnector):
    """
    Tries connectors in priority order (OpenAI → Gemini → Copilot → Mock)
    and returns the first successful response.
    """

    def __init__(self, connectors: list[BaseLLMConnector] | None = None) -> None:
        if connectors is not None:
            self._connectors = connectors
        else:
            self._connectors = [
                OpenAIConnector(),
                GeminiConnector(),
                CopilotConnector(),
                MockLLMConnector(),
            ]

    async def chat(self, messages: list[dict], **kwargs: Any) -> str:
        last_exc: Exception | None = None
        for connector in self._connectors:
            try:
                result = await connector.chat(messages, **kwargs)
                log.debug("multi_llm.chat_success", provider=connector.name)
                return result
            except Exception as exc:
                log.warning("multi_llm.chat_fallback", provider=connector.name, error=str(exc))
                last_exc = exc
        raise RuntimeError(f"All LLM connectors failed. Last error: {last_exc}")

    async def embed(self, text: str) -> list[float]:
        last_exc: Exception | None = None
        for connector in self._connectors:
            try:
                result = await connector.embed(text)
                log.debug("multi_llm.embed_success", provider=connector.name)
                return result
            except Exception as exc:
                log.warning("multi_llm.embed_fallback", provider=connector.name, error=str(exc))
                last_exc = exc
        raise RuntimeError(f"All LLM embed connectors failed. Last error: {last_exc}")
