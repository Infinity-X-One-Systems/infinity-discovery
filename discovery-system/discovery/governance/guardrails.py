"""
GuardrailSystem — Content moderation, kill switches, and legal safeguards.

Provides a layered safety net around all discovery outputs.
"""

from __future__ import annotations

import re
from typing import Any

from discovery.config import settings
from discovery.logger import get_logger

log = get_logger(__name__)

# ---------------------------------------------------------------------------
# Content moderation word-list (minimal — extend in production).
# ---------------------------------------------------------------------------
_MODERATED_PATTERNS = re.compile(
    r"\b(hack|exploit|malware|ransomware|phishing|doxx(?:ing)?|"
    r"stalk(?:ing)?|harass(?:ment)?)\b",
    re.IGNORECASE,
)

_DUAL_APPROVAL_OPERATIONS = frozenset(
    [
        "publish_report",
        "delete_data",
        "export_pii",
        "override_governance",
    ]
)


class GuardrailSystem:
    """
    Wraps discovery outputs with a set of content and legal guardrails.

    Methods
    -------
    check_kill_switch():
        Raises RuntimeError if the kill switch is active.
    moderate_content(text):
        Returns (clean_text, flags) after applying content moderation.
    generate_disclaimer():
        Returns a standard legal disclaimer string.
    enforce_public_data_only(sources):
        Filters source list to publicly accessible URLs only.
    require_dual_approval(operation):
        Returns True if *operation* requires dual approval.
    """

    def __init__(self) -> None:
        self._kill_switch = settings.governance_kill_switch
        self._dual_approval = settings.governance_dual_approval_required
        self._only_public = settings.governance_only_public_data

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def check_kill_switch(self) -> None:
        """
        Raise RuntimeError if the governance kill switch is active.

        Call this at the start of any sensitive operation.
        """
        if self._kill_switch or settings.governance_kill_switch:
            log.critical("guardrail.kill_switch_triggered")
            raise RuntimeError(
                "Discovery system kill switch is active. "
                "All operations are halted."
            )

    def moderate_content(self, text: str) -> tuple[str, list[str]]:
        """
        Apply content moderation to *text*.

        Returns
        -------
        tuple
            ``(moderated_text, flags)`` where ``moderated_text`` has
            matched phrases replaced with ``[REDACTED]`` and ``flags``
            lists every moderated term.
        """
        flags: list[str] = []
        moderated = text

        for match in _MODERATED_PATTERNS.finditer(text):
            term = match.group(0)
            flags.append(f"MODERATED:{term.lower()}")
            moderated = moderated.replace(term, "[REDACTED]")

        if flags:
            log.warning(
                "guardrail.content_moderated",
                flags=flags,
                count=len(flags),
            )

        return moderated, flags

    def generate_disclaimer(self) -> str:
        """
        Return the standard legal disclaimer to prepend to all reports.
        """
        return (
            "> **Legal Disclaimer**: This report is generated automatically "
            "by the Universal Discovery System for informational purposes only. "
            "All data is sourced exclusively from publicly available information. "
            "Nothing in this report constitutes legal, financial, or professional "
            "advice. The system operator makes no representations regarding the "
            "accuracy, completeness, or timeliness of the information. "
            "Use of this report is subject to the applicable terms of service."
        )

    def enforce_public_data_only(self, sources: list[str]) -> list[str]:
        """
        Filter *sources* to retain only publicly accessible URLs.

        Non-HTTP(S) URLs and those matching private-network patterns are
        removed.
        """
        if not self._only_public:
            return sources

        _private_ip = re.compile(
            r"https?://(localhost|127\.|10\.|192\.168\.|172\.(1[6-9]|2\d|3[0-1])\.)"
        )
        filtered: list[str] = []
        for src in sources:
            if not src.startswith(("http://", "https://")):
                log.debug("guardrail.non_http_source_dropped", url=src)
                continue
            if _private_ip.match(src):
                log.debug("guardrail.private_ip_source_dropped", url=src)
                continue
            filtered.append(src)

        return filtered

    def require_dual_approval(self, operation: str) -> bool:
        """
        Return True if *operation* requires dual approval.

        If dual approval is globally disabled, always returns False.
        """
        if not self._dual_approval:
            return False
        required = operation in _DUAL_APPROVAL_OPERATIONS
        if required:
            log.warning(
                "guardrail.dual_approval_required",
                operation=operation,
            )
        return required

    def validate_output(self, output: dict[str, Any]) -> dict[str, Any]:
        """
        Convenience method: run moderation on any string values in *output*.

        Returns the output dict with an added ``_guardrail_flags`` key.
        """
        all_flags: list[str] = []
        sanitised: dict[str, Any] = {}

        for key, value in output.items():
            if isinstance(value, str):
                clean, flags = self.moderate_content(value)
                sanitised[key] = clean
                all_flags.extend(flags)
            else:
                sanitised[key] = value

        sanitised["_guardrail_flags"] = all_flags
        return sanitised
