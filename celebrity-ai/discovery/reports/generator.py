"""
ReportGenerator — Builds structured Markdown and PDF discovery reports.

Combines all agent outputs into a comprehensive Markdown document using
Jinja2 templates, then converts to PDF via WeasyPrint.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from discovery.config import settings
from discovery.logger import get_logger

log = get_logger(__name__)

_TEMPLATE_DIR = Path(__file__).parent / "templates"
_TEMPLATE_NAME = "discovery_report.md.j2"

# Sub-directories created under the dated root.
_SUBDIRS = ["raw", "processed", "reports", "models"]


class ReportGenerator:
    """
    Generates Markdown and PDF reports from combined agent output dicts.

    Parameters
    ----------
    template_dir:
        Path to Jinja2 template directory (defaults to the bundled
        ``templates/`` folder).
    """

    def __init__(self, template_dir: Path | None = None) -> None:
        tdir = template_dir or _TEMPLATE_DIR
        self._env = Environment(
            loader=FileSystemLoader(str(tdir)),
            autoescape=select_autoescape([]),
            trim_blocks=True,
            lstrip_blocks=True,
        )
        self._env.filters["pct"] = lambda v: f"{float(v) * 100:.1f}%"
        self._env.filters["round2"] = lambda v: f"{float(v):.2f}"

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def generate(self, data: dict[str, Any]) -> dict[str, Any]:
        """
        Generate Markdown (and attempt PDF) from *data*.

        Parameters
        ----------
        data:
            Combined output from all agents plus ``query`` and
            ``report_date`` (ISO YYYY-MM-DD).

        Returns
        -------
        dict
            ``report_path`` (str), ``pdf_path`` (str | None).
        """
        report_date_str: str = data.get("report_date") or date.today().isoformat()
        query: str = data.get("query", "discovery")

        year, month, day = report_date_str.split("-")
        report_dir = (
            Path(settings.report_output_root) / year / month / day / "reports"
        )
        _ensure_subdirs(Path(settings.report_output_root) / year / month / day)

        safe_name = re.sub(r"[^\w\-]", "_", query.lower())[:64]
        md_path = report_dir / f"{safe_name}.md"

        # Render Markdown.
        markdown_content = self._render_markdown(data, report_date_str)
        md_path.write_text(markdown_content, encoding="utf-8")
        log.info("report_generator.markdown_saved", path=str(md_path))

        # Attempt PDF conversion.
        pdf_path = self._render_pdf(md_path, report_dir, safe_name)

        return {
            "report_path": str(md_path),
            "pdf_path": str(pdf_path) if pdf_path else None,
        }

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _render_markdown(
        self,
        data: dict[str, Any],
        report_date_str: str,
    ) -> str:
        """Render the Jinja2 Markdown template with *data*."""
        try:
            template = self._env.get_template(_TEMPLATE_NAME)
        except Exception as exc:
            log.warning(
                "report_generator.template_load_failed",
                error=str(exc),
                falling_back=True,
            )
            return _fallback_markdown(data, report_date_str)

        return template.render(
            data=data,
            report_date=report_date_str,
            generated_at=datetime.utcnow().isoformat() + "Z",
            query=data.get("query", ""),
            search_result=data.get("search_result", {}),
            crawl_result=data.get("crawl_result", {}),
            ingest_result=data.get("ingest_result", {}),
            analysis_result=data.get("analysis_result", {}),
            trend_result=data.get("trend_result", {}),
            strategy_result=data.get("strategy_result", {}),
            simulation_result=data.get("simulation_result", {}),
            validation_result=data.get("validation_result", {}),
            recommendations=data.get("recommendations", {}),
        )

    @staticmethod
    def _render_pdf(
        md_path: Path,
        output_dir: Path,
        safe_name: str,
    ) -> Path | None:
        """Convert Markdown to PDF using WeasyPrint."""
        try:
            import markdown as md_lib  # noqa: PLC0415
            from weasyprint import HTML  # noqa: PLC0415

            md_text = md_path.read_text(encoding="utf-8")
            html_body = md_lib.markdown(md_text, extensions=["tables", "fenced_code"])
            full_html = f"""<!DOCTYPE html>
<html><head>
<meta charset="utf-8">
<style>
  body {{ font-family: Arial, sans-serif; margin: 40px; font-size: 14px; }}
  h1, h2, h3 {{ color: #1a1a2e; }}
  table {{ border-collapse: collapse; width: 100%; margin: 10px 0; }}
  th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
  code {{ background: #f4f4f4; padding: 2px 4px; border-radius: 3px; }}
  pre {{ background: #f4f4f4; padding: 10px; overflow-x: auto; }}
</style>
</head><body>{html_body}</body></html>"""

            pdf_path = output_dir / f"{safe_name}.pdf"
            HTML(string=full_html).write_pdf(str(pdf_path))
            log.info("report_generator.pdf_saved", path=str(pdf_path))
            return pdf_path

        except Exception as exc:
            log.warning("report_generator.pdf_failed", error=str(exc))
            return None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _ensure_subdirs(base: Path) -> None:
    """Create the standard output sub-directories."""
    for subdir in _SUBDIRS:
        (base / subdir).mkdir(parents=True, exist_ok=True)


def _fallback_markdown(data: dict[str, Any], report_date: str) -> str:
    """Generate a minimal Markdown report without the Jinja template."""
    query = data.get("query", "Unknown")
    validation = data.get("validation_result", {})
    sim = data.get("simulation_result", {})
    strategy = data.get("strategy_result", {})

    lines = [
        f"# Discovery Report: {query}",
        f"\n**Date:** {report_date}  ",
        f"**Governance Status:** {validation.get('status', 'unknown')}  ",
        f"**Risk Score:** {validation.get('risk_score', 0.0):.2f}",
        "\n---\n",
        "## Executive Summary",
        "\nThis report was generated by the Universal Discovery System.",
        "\n## Risk Analysis",
        f"\n- Simulation risk score: {sim.get('risk_score', 0.5):.2f}",
        f"- Validation flags: {', '.join(validation.get('flags', [])) or 'None'}",
        "\n## Strategy Recommendations",
    ]
    for rec in strategy.get("recommendations", [])[:5]:
        lines.append(
            f"\n{rec.get('rank', '')}. **{rec.get('title', '')}** — "
            f"{rec.get('description', '')}"
        )
    return "\n".join(lines)
