"""
Tests for integration connectors.

- MockLLMConnector chat/embed
- MultiLLMConnector falls back to mock
- GitHubConnector extract_keywords
- GoogleWorkspaceConnector degrades gracefully when no credentials
- BenchmarkScorer produces valid scorecard
"""

from __future__ import annotations

import pytest

from discovery.integrations.llm_connectors import (
    MockLLMConnector,
    MultiLLMConnector,
    OpenAIConnector,
    GeminiConnector,
    CopilotConnector,
)
from discovery.integrations.github_connector import GitHubConnector
from discovery.integrations.google_workspace import GoogleWorkspaceConnector
from discovery.scoring.benchmark_scorer import BenchmarkScorer, Scorecard


# ---------------------------------------------------------------------------
# MockLLMConnector
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_mock_llm_connector_chat():
    connector = MockLLMConnector()
    messages = [{"role": "user", "content": "Tell me about AI systems"}]
    response = await connector.chat(messages)
    assert isinstance(response, str)
    assert len(response) > 0
    assert "[MockLLM]" in response


@pytest.mark.asyncio
async def test_mock_llm_connector_embed():
    connector = MockLLMConnector()
    embedding = await connector.embed("knowledge systems")
    assert isinstance(embedding, list)
    assert len(embedding) == 384
    # Check unit vector (norm ≈ 1)
    norm = sum(v * v for v in embedding) ** 0.5
    assert abs(norm - 1.0) < 1e-6


@pytest.mark.asyncio
async def test_mock_llm_connector_deterministic():
    connector = MockLLMConnector()
    text = "test input"
    emb1 = await connector.embed(text)
    emb2 = await connector.embed(text)
    assert emb1 == emb2


# ---------------------------------------------------------------------------
# MultiLLMConnector — fallback chain
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_multi_llm_falls_back_to_mock():
    """With no API keys, all real connectors fail; mock succeeds."""
    connector = MultiLLMConnector()
    messages = [{"role": "user", "content": "Hello"}]
    response = await connector.chat(messages)
    assert isinstance(response, str)
    assert len(response) > 0


@pytest.mark.asyncio
async def test_multi_llm_uses_provided_connectors():
    mock = MockLLMConnector()
    multi = MultiLLMConnector(connectors=[mock])
    response = await multi.chat([{"role": "user", "content": "test"}])
    assert "[MockLLM]" in response


@pytest.mark.asyncio
async def test_multi_llm_embed_fallback():
    connector = MultiLLMConnector()
    embedding = await connector.embed("test text")
    assert isinstance(embedding, list)
    assert len(embedding) == 384


# ---------------------------------------------------------------------------
# GitHubConnector — extract_keywords (no network required)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_github_extract_keywords_empty():
    gh = GitHubConnector(token=None)
    keywords = await gh.extract_keywords_from_repos([])
    assert keywords == []


@pytest.mark.asyncio
async def test_github_extract_keywords_from_repos():
    gh = GitHubConnector(token=None)
    repos = [
        {
            "full_name": "openai/whisper",
            "description": "Robust speech recognition via large-scale weak supervision",
            "topics": ["speech-recognition", "machine-learning", "deep-learning"],
            "language": "Python",
        },
        {
            "full_name": "microsoft/autogen",
            "description": "Enable next-gen large language model applications",
            "topics": ["llm", "agents", "automation"],
            "language": "Python",
        },
    ]
    keywords = await gh.extract_keywords_from_repos(repos)
    assert isinstance(keywords, list)
    assert len(keywords) > 0
    # Should contain meaningful words
    all_kw = set(keywords)
    assert any(k in all_kw for k in ["speech", "recognition", "learning", "agents", "automation", "python"])


@pytest.mark.asyncio
async def test_github_extract_keywords_filters_stop_words():
    gh = GitHubConnector(token=None)
    repos = [
        {
            "full_name": "test/repo",
            "description": "the and for with from this that",
            "topics": [],
            "language": "",
        }
    ]
    keywords = await gh.extract_keywords_from_repos(repos)
    # Stop words should be filtered
    assert "the" not in keywords
    assert "and" not in keywords


# ---------------------------------------------------------------------------
# GoogleWorkspaceConnector — graceful degradation
# ---------------------------------------------------------------------------


def test_google_workspace_unavailable_without_credentials(monkeypatch):
    """Without credentials, available=False and methods return None/empty."""
    monkeypatch.delenv("GOOGLE_SERVICE_ACCOUNT_JSON", raising=False)
    monkeypatch.delenv("GOOGLE_OAUTH_CREDENTIALS", raising=False)
    connector = GoogleWorkspaceConnector()
    assert connector.available is False


@pytest.mark.asyncio
async def test_google_workspace_upload_returns_none_without_credentials(monkeypatch):
    monkeypatch.delenv("GOOGLE_SERVICE_ACCOUNT_JSON", raising=False)
    monkeypatch.delenv("GOOGLE_OAUTH_CREDENTIALS", raising=False)
    connector = GoogleWorkspaceConnector()
    result = await connector.upload_to_drive("/tmp/nonexistent.md")
    assert result is None


@pytest.mark.asyncio
async def test_google_workspace_create_doc_returns_none_without_credentials(monkeypatch):
    monkeypatch.delenv("GOOGLE_SERVICE_ACCOUNT_JSON", raising=False)
    monkeypatch.delenv("GOOGLE_OAUTH_CREDENTIALS", raising=False)
    connector = GoogleWorkspaceConnector()
    result = await connector.create_doc("Test", "Content")
    assert result is None


@pytest.mark.asyncio
async def test_google_workspace_calendar_returns_empty_without_credentials(monkeypatch):
    monkeypatch.delenv("GOOGLE_SERVICE_ACCOUNT_JSON", raising=False)
    monkeypatch.delenv("GOOGLE_OAUTH_CREDENTIALS", raising=False)
    connector = GoogleWorkspaceConnector()
    result = await connector.list_calendar_events("primary")
    assert result == []


@pytest.mark.asyncio
async def test_google_workspace_send_report_without_credentials(monkeypatch, tmp_path):
    monkeypatch.delenv("GOOGLE_SERVICE_ACCOUNT_JSON", raising=False)
    monkeypatch.delenv("GOOGLE_OAUTH_CREDENTIALS", raising=False)
    connector = GoogleWorkspaceConnector()
    fake_report = tmp_path / "report.md"
    fake_report.write_text("# Test Report")
    result = await connector.send_report(fake_report, "Test Report")
    assert result["available"] is False
    assert result["drive_file"] is None
    assert result["google_doc"] is None


# ---------------------------------------------------------------------------
# BenchmarkScorer
# ---------------------------------------------------------------------------


def test_benchmark_scorer_produces_valid_scorecard():
    scorer = BenchmarkScorer()
    data = {
        "user_happiness": 75.0,
        "efficiency": 80.0,
        "profitability": 65.0,
        "innovation": 55.0,
        "employee_happiness": 70.0,
        "automation_level": 60.0,
        "market_position": 72.0,
        "ai_readiness": 50.0,
    }
    sc = scorer.score("Acme Corp", data, iteration=1)
    assert isinstance(sc, Scorecard)
    assert sc.entity_name == "Acme Corp"
    assert 0 <= sc.composite_score <= 100
    assert sc.iteration == 1
    assert len(sc.dimensions) == 8
    assert len(sc.improvement_areas) == 3
    assert len(sc.top_strengths) == 3


def test_benchmark_scorer_with_missing_dimensions():
    scorer = BenchmarkScorer()
    # Only provide some dimensions; rest should default to 50
    sc = scorer.score("Partial Corp", {"user_happiness": 90, "profitability": 85})
    assert sc.composite_score > 0
    assert len(sc.dimensions) == 8


def test_benchmark_scorer_compare_to_benchmark():
    scorer = BenchmarkScorer()
    sc1 = scorer.score("Company A", {k: 70.0 for k in ["user_happiness", "efficiency", "profitability",
                                                          "innovation", "employee_happiness",
                                                          "automation_level", "market_position", "ai_readiness"]})
    sc2 = scorer.score("Benchmark", {k: 60.0 for k in ["user_happiness", "efficiency", "profitability",
                                                          "innovation", "employee_happiness",
                                                          "automation_level", "market_position", "ai_readiness"]})
    gap_analysis = scorer.compare_to_benchmark(sc1, sc2)
    assert gap_analysis["above_benchmark"] is True
    assert gap_analysis["overall_gap"] > 0


def test_benchmark_scorer_iterate_improvements():
    scorer = BenchmarkScorer()
    data = {k: 60.0 for k in ["user_happiness", "efficiency", "profitability", "innovation",
                                "employee_happiness", "automation_level", "market_position", "ai_readiness"]}
    sc1 = scorer.score("Test Corp", data, iteration=1)
    sc2 = scorer.iterate_improvements(sc1, {"user_happiness": 10.0, "efficiency": 5.0})
    assert sc2.iteration == 2
    # Scores should be higher after improvements
    dim_map1 = {d.name: d.score for d in sc1.dimensions}
    dim_map2 = {d.name: d.score for d in sc2.dimensions}
    assert dim_map2["user_happiness"] > dim_map1["user_happiness"]
    assert dim_map2["efficiency"] > dim_map1["efficiency"]


def test_benchmark_scorer_generate_improvement_targets():
    scorer = BenchmarkScorer()
    data = {k: 50.0 for k in ["user_happiness", "efficiency", "profitability", "innovation",
                                "employee_happiness", "automation_level", "market_position", "ai_readiness"]}
    sc = scorer.score("Target Corp", data)
    targets = scorer.generate_improvement_targets(sc, min_improvement_pct=10.0)
    assert isinstance(targets, list)
    for t in targets:
        assert "dimension" in t
        assert "current" in t
        assert "target" in t
        assert "improvement_pct" in t
        assert t["improvement_pct"] >= 10.0


def test_benchmark_scorer_custom_weights():
    custom = {"user_happiness": 0.5, "profitability": 0.5}
    scorer = BenchmarkScorer(weights=custom)
    # Custom weights only have 2 dimensions but all 8 are scored
    sc = scorer.score("Custom Corp", {"user_happiness": 80, "profitability": 70})
    assert 0 <= sc.composite_score <= 100


# ---------------------------------------------------------------------------
# OllamaConnector — graceful degradation when server unreachable
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_ollama_connector_chat_fails_without_server():
    """OllamaConnector should raise when Ollama server is unreachable."""
    from discovery.integrations.llm_connectors import OllamaConnector

    connector = OllamaConnector()
    # Override to a guaranteed-unreachable address
    connector._base = "http://127.0.0.1:19999"
    with pytest.raises(Exception):
        await connector.chat([{"role": "user", "content": "hello"}])


@pytest.mark.asyncio
async def test_ollama_connector_embed_fails_without_server():
    from discovery.integrations.llm_connectors import OllamaConnector

    connector = OllamaConnector()
    connector._base = "http://127.0.0.1:19999"
    with pytest.raises(Exception):
        await connector.embed("test text")


def test_ollama_connector_reads_env(monkeypatch):
    """OllamaConnector should honour OLLAMA_BASE_URL and OLLAMA_MODEL env vars."""
    from discovery.integrations.llm_connectors import OllamaConnector

    monkeypatch.setenv("OLLAMA_BASE_URL", "http://custom-host:11434")
    monkeypatch.setenv("OLLAMA_MODEL", "mistral")
    monkeypatch.setenv("OLLAMA_EMBED_MODEL", "mxbai-embed-large")
    c = OllamaConnector()
    assert c._base == "http://custom-host:11434"
    assert c._model == "mistral"
    assert c._embed_model == "mxbai-embed-large"


# ---------------------------------------------------------------------------
# GroqConnector — graceful degradation without API key
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_groq_connector_chat_fails_without_key(monkeypatch):
    """GroqConnector should raise RuntimeError when API key is absent."""
    from discovery.integrations.llm_connectors import GroqConnector

    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    connector = GroqConnector()
    connector._api_key = None
    with pytest.raises(RuntimeError, match="GROQ_API_KEY"):
        await connector.chat([{"role": "user", "content": "hello"}])


@pytest.mark.asyncio
async def test_groq_connector_embed_returns_mock_vector(monkeypatch):
    """GroqConnector.embed falls back to MockLLMConnector vector (no key needed)."""
    from discovery.integrations.llm_connectors import GroqConnector

    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    connector = GroqConnector()
    connector._api_key = None
    embedding = await connector.embed("test text")
    assert isinstance(embedding, list)
    assert len(embedding) == 384


def test_groq_connector_reads_env(monkeypatch):
    """GroqConnector should honour GROQ_API_KEY and GROQ_MODEL env vars."""
    from discovery.integrations.llm_connectors import GroqConnector

    monkeypatch.setenv("GROQ_API_KEY", "gsk_test123")
    monkeypatch.setenv("GROQ_MODEL", "mixtral-8x7b-32768")
    c = GroqConnector()
    assert c._api_key == "gsk_test123"
    assert c._model == "mixtral-8x7b-32768"


# ---------------------------------------------------------------------------
# VertexAIConnector — graceful degradation without project / credentials
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_vertex_connector_chat_fails_without_project(monkeypatch):
    """VertexAIConnector should raise RuntimeError when VERTEX_PROJECT not set."""
    from discovery.integrations.llm_connectors import VertexAIConnector

    monkeypatch.delenv("VERTEX_PROJECT", raising=False)
    monkeypatch.delenv("GOOGLE_SERVICE_ACCOUNT_JSON", raising=False)
    monkeypatch.delenv("GOOGLE_APPLICATION_CREDENTIALS", raising=False)
    connector = VertexAIConnector()
    connector._project = None
    with pytest.raises(RuntimeError, match="VERTEX_PROJECT"):
        await connector.chat([{"role": "user", "content": "hello"}])


@pytest.mark.asyncio
async def test_vertex_connector_chat_fails_without_credentials(monkeypatch):
    """VertexAIConnector should raise RuntimeError when credentials are absent."""
    from discovery.integrations.llm_connectors import VertexAIConnector

    monkeypatch.delenv("GOOGLE_SERVICE_ACCOUNT_JSON", raising=False)
    monkeypatch.delenv("GOOGLE_APPLICATION_CREDENTIALS", raising=False)
    connector = VertexAIConnector()
    connector._project = "my-gcp-project"
    connector._credentials = None
    with pytest.raises(RuntimeError, match="credentials"):
        await connector.chat([{"role": "user", "content": "hello"}])


def test_vertex_connector_reads_env(monkeypatch):
    """VertexAIConnector should honour VERTEX_PROJECT, VERTEX_LOCATION, VERTEX_MODEL."""
    from discovery.integrations.llm_connectors import VertexAIConnector

    monkeypatch.setenv("VERTEX_PROJECT", "my-project-123")
    monkeypatch.setenv("VERTEX_LOCATION", "europe-west1")
    monkeypatch.setenv("VERTEX_MODEL", "gemini-1.0-pro")
    monkeypatch.delenv("GOOGLE_SERVICE_ACCOUNT_JSON", raising=False)
    monkeypatch.delenv("GOOGLE_APPLICATION_CREDENTIALS", raising=False)
    c = VertexAIConnector()
    assert c._project == "my-project-123"
    assert c._location == "europe-west1"
    assert c._model == "gemini-1.0-pro"


# ---------------------------------------------------------------------------
# MultiLLMConnector — updated priority chain includes new connectors
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_multi_llm_chain_includes_ollama_groq_vertex():
    """MultiLLMConnector default chain now includes Ollama, Groq, and Vertex AI."""
    from discovery.integrations.llm_connectors import (
        MultiLLMConnector, OllamaConnector, GroqConnector, VertexAIConnector,
    )

    multi = MultiLLMConnector()
    names = [c.__class__.__name__ for c in multi._connectors]
    assert "OllamaConnector" in names
    assert "GroqConnector" in names
    assert "VertexAIConnector" in names
    # Ollama must be first (local-first priority)
    assert names[0] == "OllamaConnector"
    # Mock must be last (always-succeed fallback)
    assert names[-1] == "MockLLMConnector"


@pytest.mark.asyncio
async def test_multi_llm_falls_back_through_new_chain():
    """With all real connectors failing, MockLLMConnector still returns a result."""
    from discovery.integrations.llm_connectors import MultiLLMConnector

    multi = MultiLLMConnector()
    response = await multi.chat([{"role": "user", "content": "test with new chain"}])
    assert isinstance(response, str)
    assert len(response) > 0
