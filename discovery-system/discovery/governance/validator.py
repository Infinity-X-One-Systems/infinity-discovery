"""
GovernanceValidator — TAP Protocol, 21 Laws, and legal risk validation.

Implements multi-layer compliance checking before content is published
or acted upon.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from discovery.config import settings
from discovery.logger import get_logger

log = get_logger(__name__)

# ---------------------------------------------------------------------------
# PII / restricted-content patterns
# ---------------------------------------------------------------------------
_PII_PATTERNS: dict[str, re.Pattern[str]] = {
    "email": re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"),
    "phone_us": re.compile(r"\b(\+1[-.\s]?)?(\(?\d{3}\)?[-.\s]?)?\d{3}[-.\s]?\d{4}\b"),
    "ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "credit_card": re.compile(r"\b(?:\d[ -]?){13,16}\b"),
    "ip_address": re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"),
}

# Phrases that suggest copyrighted / restricted material.
_RESTRICTED_PHRASES = re.compile(
    r"(all rights reserved|©|\bcopyrighted\b|\bproprietary\b|"
    r"confidential|internal use only|trade secret)",
    re.IGNORECASE,
)


@dataclass
class ValidationResult:
    """Structured result from GovernanceValidator."""

    passed: bool
    flags: list[str] = field(default_factory=list)
    risk_score: float = 0.0
    details: dict[str, Any] = field(default_factory=dict)


class GovernanceValidator:
    """
    Multi-layer governance validator.

    Layers
    ------
    1. TAP Protocol (Policy > Authority > Truth)
    2. 21 Laws compliance
    3. 110% Protocol (excellence standard)
    4. Legal risk (PII, copyright, restricted data)
    5. Public-data enforcement
    """

    def __init__(self) -> None:
        self._enabled = settings.governance_enabled
        self._only_public = settings.governance_only_public_data
        self._risk_threshold = settings.governance_legal_risk_threshold

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def validate(
        self,
        content: str,
        entities: list[dict[str, Any]] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> ValidationResult:
        """
        Run the full validation pipeline.

        Parameters
        ----------
        content:
            Rendered Markdown / plain text report content.
        entities:
            Extracted entities for additional PII checks.
        metadata:
            Contextual metadata (e.g., source URLs, query).

        Returns
        -------
        ValidationResult
        """
        if not self._enabled:
            log.info("governance.disabled")
            return ValidationResult(passed=True, details={"governance": "disabled"})

        if settings.governance_kill_switch:
            log.warning("governance.kill_switch_active")
            return ValidationResult(
                passed=False,
                flags=["KILL_SWITCH_ACTIVE"],
                risk_score=1.0,
                details={"reason": "Kill switch is active."},
            )

        flags: list[str] = []
        details: dict[str, Any] = {}

        # Layer 1 — TAP Protocol.
        tap_flags = self._check_tap(content, metadata or {})
        flags.extend(tap_flags)
        details["tap"] = {"flags": tap_flags, "passed": not tap_flags}

        # Layer 2 — 21 Laws compliance.
        laws_flags = self._check_21_laws(content)
        flags.extend(laws_flags)
        details["21_laws"] = {"flags": laws_flags, "passed": not laws_flags}

        # Layer 3 — 110% Protocol.
        protocol_flags = self._check_110_protocol(content)
        flags.extend(protocol_flags)
        details["110_protocol"] = {"flags": protocol_flags, "passed": not protocol_flags}

        # Layer 4 — Legal risk.
        legal_flags, legal_risk = self._check_legal_risk(content, entities or [])
        flags.extend(legal_flags)
        details["legal_risk"] = {
            "flags": legal_flags,
            "risk_score": legal_risk,
            "passed": legal_risk < self._risk_threshold,
        }

        # Compute aggregate risk score.
        risk_score = _aggregate_risk(legal_risk, flags)
        passed = risk_score < self._risk_threshold and not any(
            f.startswith("CRITICAL_") for f in flags
        )

        log.info(
            "governance.validated",
            passed=passed,
            risk_score=risk_score,
            flags=flags,
        )

        return ValidationResult(
            passed=passed,
            flags=flags,
            risk_score=round(risk_score, 4),
            details=details,
        )

    # ------------------------------------------------------------------
    # Private checkers
    # ------------------------------------------------------------------

    @staticmethod
    def _check_tap(
        content: str,
        metadata: dict[str, Any],
    ) -> list[str]:
        """TAP Protocol: Policy → Authority → Truth."""
        flags: list[str] = []
        # Policy: report must not explicitly disclaim sourcing.
        if re.search(r"\bunverified\b|\buntrusted\b", content, re.IGNORECASE):
            flags.append("TAP_POLICY_UNVERIFIED_SOURCE")
        # Authority: require at least one source URL in metadata.
        source_urls = metadata.get("source_urls", [])
        if not source_urls and len(content) > 500:
            flags.append("TAP_AUTHORITY_NO_SOURCES")
        # Truth: flag explicitly speculative language without caveat.
        if re.search(r"\b(definitely|certainly|guaranteed)\b", content, re.IGNORECASE):
            flags.append("TAP_TRUTH_ABSOLUTE_CLAIM")
        return flags

    @staticmethod
    def _check_21_laws(content: str) -> list[str]:
        """Check content against the 21 Discovery Laws."""
        flags: list[str] = []
        # Law 1: No personally identifiable data without consent marker.
        if re.search(r"\bSSN\b|\bsocial security\b", content, re.IGNORECASE):
            flags.append("LAW_1_PII_SSN_DETECTED")
        # Law 7: No misleading statistics.
        if re.search(r"\b100%\s+(certain|guaranteed|proven)\b", content, re.IGNORECASE):
            flags.append("LAW_7_MISLEADING_STATISTIC")
        # Law 14: Sources must be cited for factual claims.
        factual_claims = len(re.findall(r"\b(according to|studies show|data shows)\b", content, re.IGNORECASE))
        citations = len(re.findall(r"https?://\S+", content))
        if factual_claims > 3 and citations == 0:
            flags.append("LAW_14_UNCITED_FACTUAL_CLAIMS")
        return flags

    @staticmethod
    def _check_110_protocol(content: str) -> list[str]:
        """110% Protocol: content must meet excellence standard."""
        flags: list[str] = []
        if len(content.strip()) < 100:
            flags.append("PROTOCOL_110_CONTENT_TOO_SHORT")
        # Must have at least one section header.
        if not re.search(r"^#{1,3}\s", content, re.MULTILINE):
            flags.append("PROTOCOL_110_NO_STRUCTURE")
        return flags

    def _check_legal_risk(
        self,
        content: str,
        entities: list[dict[str, Any]],
    ) -> tuple[list[str], float]:
        """Detect PII, copyright markers, and restricted content."""
        flags: list[str] = []
        risk_components: list[float] = []

        # PII scan.
        for pii_type, pattern in _PII_PATTERNS.items():
            matches = pattern.findall(content)
            if matches:
                flags.append(f"CRITICAL_PII_{pii_type.upper()}_DETECTED")
                risk_components.append(0.9)

        # Copyright / restricted phrases.
        if _RESTRICTED_PHRASES.search(content):
            flags.append("LEGAL_RESTRICTED_CONTENT")
            risk_components.append(0.7)

        # Only-public-data enforcement.
        if self._only_public:
            private_indicators = re.findall(
                r"\b(internal|confidential|private|proprietary)\b",
                content,
                re.IGNORECASE,
            )
            if private_indicators:
                flags.append("GOVERNANCE_NON_PUBLIC_DATA")
                risk_components.append(0.8)

        legal_risk = max(risk_components, default=0.0)
        return flags, legal_risk


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _aggregate_risk(legal_risk: float, all_flags: list[str]) -> float:
    """Combine legal risk with flag severity into a single score."""
    critical_count = sum(1 for f in all_flags if f.startswith("CRITICAL_"))
    high_count = sum(1 for f in all_flags if f.startswith("LEGAL_") or f.startswith("TAP_"))
    score = legal_risk + critical_count * 0.15 + high_count * 0.05
    return min(1.0, score)
