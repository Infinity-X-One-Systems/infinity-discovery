"""
Multi-LLM connector supporting Ollama (local), Groq, OpenAI, Google Gemini,
Google Vertex AI, GitHub Copilot, and local/mock fallback.

Priority chain (highest → lowest):
  1. Ollama  — local Docker service, zero latency, zero cost
  2. Groq    — ultra-fast cloud inference
  3. OpenAI  — GPT-4o / GPT-4
  4. Gemini  — Google Gemini Pro
  5. Vertex  — Google Vertex AI (enterprise)
  6. Copilot — GitHub Copilot API
  7. Mock    — deterministic offline fallback (always succeeds)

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
# Ollama  (local Docker mesh — http://ollama:11434)
# ---------------------------------------------------------------------------


class OllamaConnector(BaseLLMConnector):
    """
    Ollama local LLM connector.

    Connects to an Ollama server running inside the Docker mesh.
    Default Docker Compose service name: ``ollama`` on port 11434.

    Env vars:
      OLLAMA_BASE_URL  — base URL  (default: http://ollama:11434)
      OLLAMA_MODEL     — model tag  (default: llama3)
      OLLAMA_EMBED_MODEL — embedding model (default: nomic-embed-text)
    """

    def __init__(self) -> None:
        self._base = (
            os.getenv("OLLAMA_BASE_URL")
            or getattr(settings, "ollama_base_url", None)
            or "http://ollama:11434"
        ).rstrip("/")
        self._model = (
            os.getenv("OLLAMA_MODEL")
            or getattr(settings, "ollama_model", None)
            or "llama3"
        )
        self._embed_model = (
            os.getenv("OLLAMA_EMBED_MODEL")
            or getattr(settings, "ollama_embed_model", None)
            or "nomic-embed-text"
        )

    async def chat(self, messages: list[dict], **kwargs: Any) -> str:
        model = kwargs.get("model", self._model)
        payload = {"model": model, "messages": messages, "stream": False}
        async with httpx.AsyncClient(timeout=120) as client:
            resp = await client.post(f"{self._base}/api/chat", json=payload)
            resp.raise_for_status()
        data = resp.json()
        return data["message"]["content"]

    async def embed(self, text: str) -> list[float]:
        model = self._embed_model
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                f"{self._base}/api/embeddings",
                json={"model": model, "prompt": text},
            )
            resp.raise_for_status()
        return resp.json()["embedding"]


# ---------------------------------------------------------------------------
# Groq  (ultra-fast cloud inference)
# ---------------------------------------------------------------------------


class GroqConnector(BaseLLMConnector):
    """
    Groq cloud inference connector (OpenAI-compatible API).

    Env vars:
      GROQ_API_KEY  — Groq API key (https://console.groq.com)
      GROQ_MODEL    — model name (default: llama3-70b-8192)
    """

    _BASE = "https://api.groq.com/openai/v1"

    def __init__(self) -> None:
        self._api_key: str | None = (
            os.getenv("GROQ_API_KEY")
            or getattr(settings, "groq_api_key", None)
        )
        self._model: str = (
            os.getenv("GROQ_MODEL")
            or getattr(settings, "groq_model", None)
            or "llama3-70b-8192"
        )

        # Try the official groq SDK first (only when key is available)
        self._use_sdk = False
        self._client = None
        if self._api_key:
            try:
                from groq import AsyncGroq  # type: ignore[import]

                self._client = AsyncGroq(api_key=self._api_key)
                self._use_sdk = True
            except ImportError:
                pass

    async def chat(self, messages: list[dict], **kwargs: Any) -> str:
        if not self._api_key:
            raise RuntimeError("GROQ_API_KEY not configured")
        model = kwargs.get("model", self._model)
        if self._use_sdk:
            resp = await self._client.chat.completions.create(
                model=model,
                messages=messages,
                **{k: v for k, v in kwargs.items() if k != "model"},
            )
            return resp.choices[0].message.content or ""
        # Raw httpx fallback (Groq is OpenAI-compatible)
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                f"{self._BASE}/chat/completions",
                headers={"Authorization": f"Bearer {self._api_key}"},
                json={"model": model, "messages": messages},
            )
            resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]

    async def embed(self, text: str) -> list[float]:
        # Groq does not expose an embeddings endpoint — fall back to mock
        return MockLLMConnector().embed_sync(text)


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
# Google Vertex AI
# ---------------------------------------------------------------------------


class VertexAIConnector(BaseLLMConnector):
    """
    Google Vertex AI connector (Generative AI on Google Cloud).

    Supports Gemini models deployed on Vertex AI via the REST API.
    Requires ``google-auth`` to be installed for credential management.

    Env vars:
      VERTEX_PROJECT   — GCP project ID (required)
      VERTEX_LOCATION  — region (default: us-central1)
      VERTEX_MODEL     — model name (default: gemini-1.5-pro)
      GOOGLE_APPLICATION_CREDENTIALS — path to service account JSON
        *or* GOOGLE_SERVICE_ACCOUNT_JSON — inline service account JSON string
    """

    def __init__(self) -> None:
        self._project: str | None = (
            os.getenv("VERTEX_PROJECT")
            or getattr(settings, "vertex_project", None)
        )
        self._location: str = (
            os.getenv("VERTEX_LOCATION")
            or getattr(settings, "vertex_location", None)
            or "us-central1"
        )
        self._model: str = (
            os.getenv("VERTEX_MODEL")
            or getattr(settings, "vertex_model", None)
            or "gemini-1.5-pro"
        )
        self._credentials = self._load_credentials()

    def _load_credentials(self) -> Any:
        """Load Google credentials from env or application default."""
        try:
            import json as _json

            import google.auth  # type: ignore[import]
            from google.oauth2 import service_account  # type: ignore[import]

            sa_json = os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON")
            if sa_json:
                try:
                    info = _json.loads(sa_json)
                except Exception:
                    info = None
                if info:
                    return service_account.Credentials.from_service_account_info(
                        info,
                        scopes=["https://www.googleapis.com/auth/cloud-platform"],
                    )
            # Fall back to application default credentials
            creds, _ = google.auth.default(
                scopes=["https://www.googleapis.com/auth/cloud-platform"]
            )
            return creds
        except Exception:
            return None

    async def chat(self, messages: list[dict], **kwargs: Any) -> str:
        if not self._project:
            raise RuntimeError("VERTEX_PROJECT not configured")
        if self._credentials is None:
            raise RuntimeError("Google credentials not available for Vertex AI")

        # Refresh credentials if needed
        try:
            import google.auth.transport.requests as _tr  # type: ignore[import]

            request = _tr.Request()
            self._credentials.refresh(request)
            token = self._credentials.token
        except Exception as exc:
            raise RuntimeError(f"Failed to refresh Vertex credentials: {exc}") from exc

        # Build Vertex AI endpoint URL
        url = (
            f"https://{self._location}-aiplatform.googleapis.com/v1/"
            f"projects/{self._project}/locations/{self._location}/"
            f"publishers/google/models/{self._model}:generateContent"
        )

        # Convert OpenAI-style messages to Vertex/Gemini contents
        contents = [
            {
                "role": m["role"] if m["role"] != "assistant" else "model",
                "parts": [{"text": m["content"]}],
            }
            for m in messages
        ]

        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                url,
                headers={"Authorization": f"Bearer {token}"},
                json={"contents": contents},
            )
            resp.raise_for_status()
        data = resp.json()
        return data["candidates"][0]["content"]["parts"][0]["text"]

    async def embed(self, text: str) -> list[float]:
        if not self._project or self._credentials is None:
            raise RuntimeError("Vertex AI not configured")
        try:
            import google.auth.transport.requests as _tr  # type: ignore[import]

            request = _tr.Request()
            self._credentials.refresh(request)
            token = self._credentials.token
        except Exception as exc:
            raise RuntimeError(f"Failed to refresh Vertex credentials: {exc}") from exc

        embed_model = "textembedding-gecko@003"
        url = (
            f"https://{self._location}-aiplatform.googleapis.com/v1/"
            f"projects/{self._project}/locations/{self._location}/"
            f"publishers/google/models/{embed_model}:predict"
        )
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                url,
                headers={"Authorization": f"Bearer {token}"},
                json={"instances": [{"content": text}]},
            )
            resp.raise_for_status()
        return resp.json()["predictions"][0]["embeddings"]["values"]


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
    Tries connectors in priority order and returns the first successful response.

    Default priority (local-first, cloud fallback):
      1. Ollama  — local Docker mesh, zero-cost
      2. Groq    — ultra-fast cloud
      3. OpenAI  — GPT-4o
      4. Gemini  — Google Gemini
      5. Vertex  — Google Vertex AI
      6. Copilot — GitHub Copilot
      7. Mock    — always succeeds (offline / testing)
    """

    def __init__(self, connectors: list[BaseLLMConnector] | None = None) -> None:
        if connectors is not None:
            self._connectors = connectors
        else:
            self._connectors = [
                OllamaConnector(),
                GroqConnector(),
                OpenAIConnector(),
                GeminiConnector(),
                VertexAIConnector(),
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


