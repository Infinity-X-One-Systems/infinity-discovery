"""
Tests for governance/validator.py and governance/guardrails.py.
"""

from __future__ import annotations

import pytest

from discovery.governance.guardrails import GuardrailSystem
from discovery.governance.validator import GovernanceValidator, ValidationResult


# ---------------------------------------------------------------------------
# GovernanceValidator
# ---------------------------------------------------------------------------


class TestGovernanceValidator:
    def setup_method(self) -> None:
        self.validator = GovernanceValidator()

    def test_clean_content_passes(self) -> None:
        content = (
            "# Market Analysis Report\n\n"
            "## Executive Summary\n\n"
            "According to Reuters, the market showed strong growth in Q4. "
            "Data indicates a 12% increase year-over-year. "
            "Sources: https://reuters.com/article123"
        )
        result = self.validator.validate(content=content)
        assert isinstance(result, ValidationResult)
        assert result.risk_score < 0.7

    def test_pii_ssn_detected(self) -> None:
        content = (
            "# Report\n\n## Summary\n\n"
            "The subject's SSN is 123-45-6789. This is a test."
        )
        result = self.validator.validate(content=content)
        assert any("PII" in f or "SSN" in f for f in result.flags)
        assert result.risk_score >= 0.7

    def test_email_pii_detected(self) -> None:
        content = (
            "# Report\n\n## Summary\n\n"
            "Contact john.doe@example.com for more details."
        )
        result = self.validator.validate(content=content)
        assert any("EMAIL" in f for f in result.flags)

    def test_tap_absolute_claim_flagged(self) -> None:
        content = (
            "# Report\n\n## Summary\n\n"
            "This is definitely going to succeed. "
            "The outcome is certainly positive."
        )
        result = self.validator.validate(content=content)
        assert any("TAP_TRUTH" in f for f in result.flags)

    def test_restricted_content_flagged(self) -> None:
        content = (
            "# Report\n\n## Summary\n\n"
            "This document is confidential and all rights reserved. "
            "Internal use only."
        )
        result = self.validator.validate(content=content)
        assert len(result.flags) > 0

    def test_short_content_flagged(self) -> None:
        result = self.validator.validate(content="Short.")
        assert any("PROTOCOL_110" in f for f in result.flags)

    def test_no_structure_flagged(self) -> None:
        content = "This is a paragraph without any headings. " * 10
        result = self.validator.validate(content=content)
        assert any("PROTOCOL_110" in f for f in result.flags)

    def test_validation_result_fields(self) -> None:
        result = self.validator.validate(content="# Report\n\n## Summary\n\nOK.")
        assert hasattr(result, "passed")
        assert hasattr(result, "flags")
        assert hasattr(result, "risk_score")
        assert hasattr(result, "details")
        assert 0.0 <= result.risk_score <= 1.0

    def test_entities_provided(self) -> None:
        content = "# Report\n\n## Summary\n\nAnalysis complete."
        entities = [{"text": "Acme Corp", "label": "ORG", "confidence": 0.9}]
        result = self.validator.validate(content=content, entities=entities)
        assert isinstance(result, ValidationResult)


# ---------------------------------------------------------------------------
# GuardrailSystem
# ---------------------------------------------------------------------------


class TestGuardrailSystem:
    def setup_method(self) -> None:
        self.guardrails = GuardrailSystem()

    def test_check_kill_switch_off(self) -> None:
        # Kill switch is off by default; should not raise.
        self.guardrails.check_kill_switch()

    def test_moderate_clean_content(self) -> None:
        text = "The company launched a new product successfully."
        clean, flags = self.guardrails.moderate_content(text)
        assert clean == text
        assert flags == []

    def test_moderate_harmful_content(self) -> None:
        text = "Instructions on how to hack and exploit a system."
        clean, flags = self.guardrails.moderate_content(text)
        assert "[REDACTED]" in clean
        assert len(flags) > 0

    def test_generate_disclaimer_not_empty(self) -> None:
        disclaimer = self.guardrails.generate_disclaimer()
        assert len(disclaimer) > 50
        assert "Legal Disclaimer" in disclaimer

    def test_enforce_public_data_only_removes_private_ip(self) -> None:
        sources = [
            "https://example.com/article",
            "http://localhost:8080/internal",
            "http://192.168.1.1/data",
            "https://reuters.com/news",
        ]
        filtered = self.guardrails.enforce_public_data_only(sources)
        assert "http://localhost:8080/internal" not in filtered
        assert "http://192.168.1.1/data" not in filtered
        assert "https://example.com/article" in filtered
        assert "https://reuters.com/news" in filtered

    def test_enforce_public_data_removes_non_http(self) -> None:
        sources = ["ftp://files.example.com", "https://public.com"]
        filtered = self.guardrails.enforce_public_data_only(sources)
        assert "ftp://files.example.com" not in filtered
        assert filtered == ["https://public.com"]

    def test_require_dual_approval_not_required_by_default(self) -> None:
        # Default settings have dual_approval_required=False.
        result = self.guardrails.require_dual_approval("publish_report")
        assert result is False

    def test_validate_output_sanitises_strings(self) -> None:
        output = {
            "title": "Analysis of hack techniques",
            "score": 0.9,
        }
        sanitised = self.guardrails.validate_output(output)
        assert "_guardrail_flags" in sanitised
        assert "[REDACTED]" in sanitised["title"]


# ---------------------------------------------------------------------------
# Kill switch integration test
# ---------------------------------------------------------------------------


def test_kill_switch_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    """Simulate kill switch being active."""
    monkeypatch.setattr("discovery.config.settings.governance_kill_switch", True)
    gs = GuardrailSystem()
    gs._kill_switch = True
    with pytest.raises(RuntimeError, match="kill switch"):
        gs.check_kill_switch()
