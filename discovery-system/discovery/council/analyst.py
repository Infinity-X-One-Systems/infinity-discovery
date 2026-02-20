"""AnalystAgent — rigorous data analysis, pattern detection, and benchmarking."""

from __future__ import annotations

from typing import Any

from discovery.council.base_council_agent import BaseCouncilAgent


class AnalystAgent(BaseCouncilAgent):
    """
    Analyses data rigorously, identifies patterns, benchmarks, and anomalies.

    Output keys (in addition to standard keys):
    - ``key_metrics`` — dict of important quantitative metrics
    - ``benchmarks`` — list of competitive/industry benchmarks
    - ``patterns`` — list of identified data patterns
    - ``anomalies`` — list of anomalies or outliers detected
    - ``data_quality_score`` — quality of available data (0–1)
    - ``analysis_depth`` — ``'shallow'`` | ``'moderate'`` | ``'deep'``
    """

    @property
    def role(self) -> str:
        return "Data Analyst"

    @property
    def perspective(self) -> str:
        return "Analyses data rigorously, identifies patterns, benchmarks, and anomalies"

    def _mock_output(self, task: dict[str, Any]) -> dict[str, Any]:
        return {
            "role": self.role,
            "perspective_summary": self.perspective,
            "key_metrics": {
                "total_addressable_market": "$4.2B",
                "serviceable_addressable_market": "$850M",
                "annual_growth_rate": "22%",
                "average_deal_size": "$12K",
                "customer_lifetime_value": "$36K",
            },
            "benchmarks": [
                "Category leaders achieve 120% net revenue retention",
                "Median CAC for B2B SaaS in this segment: $8K",
                "Industry gross margin benchmark: 65–75%",
            ],
            "patterns": [
                "Seasonal demand spikes in Q1 and Q3",
                "Enterprise deals have 3x longer sales cycles than SMB",
                "Churn correlates strongly with onboarding time > 30 days",
            ],
            "anomalies": [
                "Unusual spike in search interest over last 90 days (+340%)",
                "Two competitors raised Series B within 6 months — signals validation",
            ],
            "data_quality_score": 0.72,
            "analysis_depth": "moderate",
            "findings": [
                "Market is growing at 22% CAGR — above category average",
                "Competitive landscape is consolidating around 2–3 key players",
            ],
            "recommendations": [
                "Commission primary research to validate TAM assumptions",
                "Track competitor pricing changes as leading indicator",
            ],
            "confidence": 0.75,
            "flags": ["Some metrics estimated from public sources; primary data preferred"],
        }
