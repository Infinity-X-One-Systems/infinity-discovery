"""
Configuration module for the Universal Discovery System.

All settings are configurable via environment variables and use
pydantic-settings for validation and type coercion.
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

from pydantic import AnyUrl, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration for the discovery system."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ------------------------------------------------------------------ #
    # Database
    # ------------------------------------------------------------------ #
    database_url: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/discovery",
        description="Async SQLAlchemy database URL.",
    )

    # ------------------------------------------------------------------ #
    # Redis / Celery
    # ------------------------------------------------------------------ #
    redis_url: str = Field(
        default="redis://localhost:6379/0",
        description="Redis connection URL used as Celery broker and cache.",
    )

    # ------------------------------------------------------------------ #
    # Qdrant vector store
    # ------------------------------------------------------------------ #
    qdrant_url: str = Field(
        default="http://localhost:6333",
        description="Qdrant vector-store base URL.",
    )
    qdrant_api_key: str | None = Field(default=None, description="Optional Qdrant API key.")
    qdrant_collection: str = Field(
        default="discovery_vectors",
        description="Default Qdrant collection name.",
    )

    # ------------------------------------------------------------------ #
    # LLM API keys
    # ------------------------------------------------------------------ #
    openai_api_key: str | None = Field(default=None, description="OpenAI API key.")
    openai_model: str = Field(default="gpt-4o", description="Default OpenAI chat model.")
    anthropic_api_key: str | None = Field(default=None, description="Anthropic API key.")
    anthropic_model: str = Field(
        default="claude-3-opus-20240229",
        description="Default Anthropic model.",
    )

    # Ollama (local Docker mesh)
    ollama_base_url: str = Field(
        default="http://ollama:11434",
        description="Base URL for the local Ollama service in the Docker mesh.",
    )
    ollama_model: str = Field(
        default="llama3",
        description="Default Ollama model tag (e.g. llama3, mistral, gemma2).",
    )
    ollama_embed_model: str = Field(
        default="nomic-embed-text",
        description="Ollama embedding model (nomic-embed-text, mxbai-embed-large, etc.).",
    )

    # Groq (ultra-fast cloud inference)
    groq_api_key: str | None = Field(default=None, description="Groq API key.")
    groq_model: str = Field(
        default="llama3-70b-8192",
        description="Default Groq model (llama3-70b-8192, mixtral-8x7b-32768, etc.).",
    )

    # Google Vertex AI
    vertex_project: str | None = Field(
        default=None, description="Google Cloud project ID for Vertex AI."
    )
    vertex_location: str = Field(
        default="us-central1", description="Vertex AI region."
    )
    vertex_model: str = Field(
        default="gemini-1.5-pro",
        description="Vertex AI model name.",
    )

    # ------------------------------------------------------------------ #
    # Crawler settings
    # ------------------------------------------------------------------ #
    crawler_concurrency: Annotated[int, Field(ge=1, le=64)] = Field(
        default=8,
        description="Number of concurrent crawler workers.",
    )
    crawler_delay_seconds: Annotated[float, Field(ge=0.0)] = Field(
        default=1.0,
        description="Delay in seconds between requests to the same domain.",
    )
    crawler_retry_count: Annotated[int, Field(ge=0, le=10)] = Field(
        default=3,
        description="Maximum retry attempts per URL.",
    )
    crawler_request_timeout: Annotated[int, Field(ge=1)] = Field(
        default=30,
        description="HTTP request timeout in seconds.",
    )
    crawler_respect_robots: bool = Field(
        default=True,
        description="Whether to honour robots.txt rules.",
    )
    crawler_user_agent: str = Field(
        default="InfinityDiscoveryBot/1.0 (+https://infinity-discovery.ai/bot)",
        description="User-Agent header sent by the crawler.",
    )

    # ------------------------------------------------------------------ #
    # Internal REST API endpoints (headless browser service, etc.)
    # ------------------------------------------------------------------ #
    browser_api_base_url: str = Field(
        default="http://localhost:8080",
        description="Base URL for the headless browser / search REST API.",
    )

    # ------------------------------------------------------------------ #
    # Report output paths
    # ------------------------------------------------------------------ #
    report_output_root: str = Field(
        default="/discovery",
        description="Root directory for all discovery output.",
    )

    @property
    def report_output_path_template(self) -> str:
        """Return a strftime-compatible path template under the root."""
        return str(Path(self.report_output_root) / "{year}" / "{month}" / "{day}")

    def report_dir(self, year: int, month: int, day: int) -> Path:
        """Return the concrete report directory Path for a given date."""
        return Path(
            self.report_output_path_template.format(
                year=f"{year:04d}",
                month=f"{month:02d}",
                day=f"{day:02d}",
            )
        )

    # ------------------------------------------------------------------ #
    # Governance flags
    # ------------------------------------------------------------------ #
    governance_enabled: bool = Field(
        default=True,
        description="Master switch for governance / guardrail enforcement.",
    )
    governance_kill_switch: bool = Field(
        default=False,
        description="Emergency kill switch — halts all agent execution when True.",
    )
    governance_dual_approval_required: bool = Field(
        default=False,
        description="Require dual-approval for sensitive operations.",
    )
    governance_only_public_data: bool = Field(
        default=True,
        description="Restrict ingestion to publicly accessible data only.",
    )
    governance_legal_risk_threshold: Annotated[float, Field(ge=0.0, le=1.0)] = Field(
        default=0.7,
        description="Legal-risk score above which content is auto-flagged.",
    )

    # ------------------------------------------------------------------ #
    # Monte-Carlo / prediction
    # ------------------------------------------------------------------ #
    monte_carlo_iterations: Annotated[int, Field(ge=100)] = Field(
        default=1000,
        description="Number of Monte Carlo simulation iterations.",
    )

    # ------------------------------------------------------------------ #
    # Logging / monitoring
    # ------------------------------------------------------------------ #
    log_level: str = Field(default="INFO", description="Root log level.")
    sentry_dsn: str | None = Field(default=None, description="Optional Sentry DSN.")
    prometheus_port: Annotated[int, Field(ge=1024, le=65535)] = Field(
        default=9090,
        description="Port on which the Prometheus metrics server listens.",
    )

    @field_validator("log_level")
    @classmethod
    def _validate_log_level(cls, v: str) -> str:
        allowed = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        upper = v.upper()
        if upper not in allowed:
            raise ValueError(f"log_level must be one of {allowed}, got {v!r}")
        return upper


# Module-level singleton — import this everywhere.
settings = Settings()
