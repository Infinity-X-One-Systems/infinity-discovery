"""
Tests for reports/generator.py.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from discovery.reports.generator import ReportGenerator, _fallback_markdown


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def sample_data(tmp_path: Path) -> dict:
    """Minimal combined agent-output dict for testing."""
    return {
        "query": "test_subject",
        "report_date": "2024-01-15",
        "search_result": {"urls": ["https://example.com"], "related_queries": []},
        "crawl_result": {"crawled": []},
        "ingest_result": {"ingested": [], "entity_count": 5},
        "analysis_result": {
            "entities": [
                {"text": "Acme Corp", "taxonomy": "organisation", "confidence": 0.9},
                {"text": "John Doe", "taxonomy": "person", "confidence": 0.85},
            ],
            "topics": ["AI", "technology", "innovation"],
            "sentiment": {"label": "positive", "score": 0.6},
            "credibility_score": 0.75,
            "historical_relevance": 0.65,
            "competitive_signals": ["market leader"],
            "summary": "This is a test summary.",
        },
        "trend_result": {
            "trends": [
                {"label": "AI adoption", "direction": "rising", "velocity": 0.05, "data_points": 10}
            ],
            "breakouts": [],
            "signals": [],
        },
        "strategy_result": {
            "recommendations": [
                {
                    "rank": 1,
                    "title": "Invest in AI",
                    "description": "Prioritise AI integration.",
                    "pathway": ["Step 1", "Step 2"],
                    "confidence": 0.8,
                    "risk_level": "low",
                }
            ]
        },
        "simulation_result": {
            "scenario_results": [
                {
                    "name": "base",
                    "mc_result": {
                        "p5": 0.3,
                        "p50": 0.6,
                        "p95": 0.9,
                        "risk_score": 0.25,
                        "iterations": 1000,
                    },
                }
            ],
            "forecast": {
                "scenarios": [
                    {"name": "optimistic", "projection": 1.2},
                    {"name": "base", "projection": 1.0},
                    {"name": "pessimistic", "projection": 0.7},
                ],
                "confidence_bands": {"p5": 0.7, "p50": 1.0, "p95": 1.2},
                "risk_score": 0.25,
                "adoption_likelihood": 0.75,
                "impact_projection": 1.0,
                "backend": "linear",
            },
            "confidence_bands": {"p5": 0.3, "p50": 0.6, "p95": 0.9},
            "risk_score": 0.25,
        },
        "validation_result": {
            "status": "validated",
            "flags": [],
            "risk_score": 0.1,
            "passed": True,
            "details": {
                "tap": {"passed": True, "flags": []},
                "21_laws": {"passed": True, "flags": []},
                "110_protocol": {"passed": True, "flags": []},
                "legal_risk": {"passed": True, "risk_score": 0.0, "flags": []},
            },
        },
        "recommendations": {
            "actions": [
                {
                    "priority": 1,
                    "action": "Monitor AI trends",
                    "rationale": "Rising trend detected.",
                    "confidence": 0.75,
                    "risk_flags": [],
                }
            ]
        },
    }


# ---------------------------------------------------------------------------
# ReportGenerator tests
# ---------------------------------------------------------------------------


class TestReportGenerator:
    def setup_method(self) -> None:
        self.generator = ReportGenerator()

    def test_generate_creates_markdown_file(
        self, sample_data: dict, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            "discovery.reports.generator.settings",
            type("S", (), {"report_output_root": str(tmp_path)})(),
        )
        # Re-instantiate after monkeypatching settings.
        gen = ReportGenerator()
        result = gen.generate(sample_data)
        assert result["report_path"] is not None
        assert Path(result["report_path"]).exists()
        assert Path(result["report_path"]).suffix == ".md"

    def test_generate_markdown_contains_query(
        self, sample_data: dict, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            "discovery.reports.generator.settings",
            type("S", (), {"report_output_root": str(tmp_path)})(),
        )
        gen = ReportGenerator()
        result = gen.generate(sample_data)
        content = Path(result["report_path"]).read_text(encoding="utf-8")
        assert "test_subject" in content

    def test_generate_creates_subdirectories(
        self, sample_data: dict, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            "discovery.reports.generator.settings",
            type("S", (), {"report_output_root": str(tmp_path)})(),
        )
        gen = ReportGenerator()
        gen.generate(sample_data)
        year_dir = tmp_path / "2024" / "01" / "15"
        assert (year_dir / "reports").exists()
        assert (year_dir / "raw").exists()
        assert (year_dir / "processed").exists()
        assert (year_dir / "models").exists()

    def test_generate_markdown_has_sections(
        self, sample_data: dict, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            "discovery.reports.generator.settings",
            type("S", (), {"report_output_root": str(tmp_path)})(),
        )
        gen = ReportGenerator()
        result = gen.generate(sample_data)
        content = Path(result["report_path"]).read_text(encoding="utf-8")

        expected_sections = [
            "Executive Summary",
            "Entity Profile",
            "Risk Analysis",
            "Strategy Recommendations",
        ]
        for section in expected_sections:
            assert section in content, f"Missing section: {section}"

    def test_report_path_is_string(
        self, sample_data: dict, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            "discovery.reports.generator.settings",
            type("S", (), {"report_output_root": str(tmp_path)})(),
        )
        gen = ReportGenerator()
        result = gen.generate(sample_data)
        assert isinstance(result["report_path"], str)


# ---------------------------------------------------------------------------
# Fallback markdown
# ---------------------------------------------------------------------------


class TestFallbackMarkdown:
    def test_fallback_contains_query(self) -> None:
        data = {
            "query": "MyQuery",
            "validation_result": {"status": "validated", "risk_score": 0.1, "flags": []},
            "simulation_result": {"risk_score": 0.2},
            "strategy_result": {"recommendations": []},
        }
        md = _fallback_markdown(data, "2024-01-15")
        assert "MyQuery" in md

    def test_fallback_contains_date(self) -> None:
        data = {
            "query": "Q",
            "validation_result": {"status": "validated", "risk_score": 0.0, "flags": []},
            "simulation_result": {"risk_score": 0.0},
            "strategy_result": {"recommendations": []},
        }
        md = _fallback_markdown(data, "2024-01-15")
        assert "2024-01-15" in md

    def test_fallback_has_headers(self) -> None:
        data = {
            "query": "Q",
            "validation_result": {"status": "validated", "risk_score": 0.0, "flags": []},
            "simulation_result": {"risk_score": 0.0},
            "strategy_result": {"recommendations": []},
        }
        md = _fallback_markdown(data, "2024-01-15")
        assert "##" in md or "#" in md
