"""
BenchmarkScorer — produces composite scores for the Mission 2 pipeline.

Scoring dimensions:
- user_happiness (0-100)
- efficiency (0-100)
- profitability (0-100)
- innovation (0-100)
- employee_happiness (0-100)
- automation_level (0-100)
- market_position (0-100)
- ai_readiness (0-100)

Composite score = weighted average of all dimensions.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from discovery.logger import get_logger

log = get_logger(__name__)

_DEFAULT_WEIGHTS: dict[str, float] = {
    "user_happiness": 0.18,
    "efficiency": 0.14,
    "profitability": 0.16,
    "innovation": 0.12,
    "employee_happiness": 0.10,
    "automation_level": 0.10,
    "market_position": 0.12,
    "ai_readiness": 0.08,
}


# ---------------------------------------------------------------------------
# Dataclasses
# ---------------------------------------------------------------------------


@dataclass
class ScorecardDimension:
    """A single scored dimension."""

    name: str
    score: float  # 0-100
    weight: float
    notes: str = ""
    improvement_potential: float = 0.0  # 0-100


@dataclass
class Scorecard:
    """Full scorecard for a single entity."""

    entity_name: str
    dimensions: list[ScorecardDimension]
    composite_score: float  # 0-100
    iteration: int
    timestamp: datetime
    vs_benchmark: dict[str, float] = field(default_factory=dict)
    improvement_areas: list[str] = field(default_factory=list)
    top_strengths: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "entity_name": self.entity_name,
            "composite_score": round(self.composite_score, 2),
            "iteration": self.iteration,
            "timestamp": self.timestamp.isoformat(),
            "dimensions": [
                {
                    "name": d.name,
                    "score": round(d.score, 2),
                    "weight": d.weight,
                    "notes": d.notes,
                    "improvement_potential": round(d.improvement_potential, 2),
                }
                for d in self.dimensions
            ],
            "vs_benchmark": {k: round(v, 2) for k, v in self.vs_benchmark.items()},
            "improvement_areas": self.improvement_areas,
            "top_strengths": self.top_strengths,
        }


# ---------------------------------------------------------------------------
# BenchmarkScorer
# ---------------------------------------------------------------------------


class BenchmarkScorer:
    """
    Produces composite scorecards from analysis data dicts.

    Parameters
    ----------
    weights:
        Optional custom weight mapping ``{dimension_name: weight}``.
        Values are normalised to sum to 1.0.
    """

    _DIMENSIONS = list(_DEFAULT_WEIGHTS.keys())

    def __init__(self, weights: dict[str, float] | None = None) -> None:
        raw = weights or _DEFAULT_WEIGHTS
        total = sum(raw.values()) or 1.0
        self._weights: dict[str, float] = {k: v / total for k, v in raw.items()}

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def score(self, entity_name: str, data: dict[str, Any], iteration: int = 1) -> Scorecard:
        """
        Compute a :class:`Scorecard` from an analysis data dict.

        The *data* dict may contain any of the dimension names as keys
        (values 0-100).  Missing dimensions are inferred from related
        keys or given a neutral default of 50.
        """
        dims: list[ScorecardDimension] = []
        composite = 0.0

        for dim_name, weight in self._weights.items():
            raw_score = self._extract_dim_score(dim_name, data)
            improve_potential = max(0.0, 100.0 - raw_score)
            dims.append(
                ScorecardDimension(
                    name=dim_name,
                    score=raw_score,
                    weight=weight,
                    notes=self._build_notes(dim_name, raw_score, data),
                    improvement_potential=improve_potential,
                )
            )
            composite += raw_score * weight

        improvement_areas = [
            d.name for d in sorted(dims, key=lambda d: d.score)[:3]
        ]
        top_strengths = [
            d.name for d in sorted(dims, key=lambda d: d.score, reverse=True)[:3]
        ]

        sc = Scorecard(
            entity_name=entity_name,
            dimensions=dims,
            composite_score=round(composite, 2),
            iteration=iteration,
            timestamp=datetime.now(timezone.utc),
            improvement_areas=improvement_areas,
            top_strengths=top_strengths,
        )
        log.info(
            "benchmark_scorer.scored",
            entity=entity_name,
            composite=sc.composite_score,
            iteration=iteration,
        )
        return sc

    def compare_to_benchmark(
        self, scorecard: Scorecard, benchmark_scorecard: Scorecard
    ) -> dict[str, Any]:
        """
        Gap analysis between *scorecard* and *benchmark_scorecard*.

        Returns a dict with per-dimension deltas and an overall gap.
        """
        bench_map = {d.name: d.score for d in benchmark_scorecard.dimensions}
        gaps: dict[str, float] = {}
        for dim in scorecard.dimensions:
            bench_val = bench_map.get(dim.name, 50.0)
            gaps[dim.name] = round(dim.score - bench_val, 2)

        overall_gap = round(
            scorecard.composite_score - benchmark_scorecard.composite_score, 2
        )
        updated_vs_benchmark = {k: round(v, 2) for k, v in gaps.items()}
        scorecard.vs_benchmark = updated_vs_benchmark

        return {
            "entity": scorecard.entity_name,
            "benchmark": benchmark_scorecard.entity_name,
            "overall_gap": overall_gap,
            "dimension_gaps": gaps,
            "above_benchmark": overall_gap >= 0,
        }

    def iterate_improvements(
        self,
        scorecard: Scorecard,
        improvements_applied: dict[str, float],
    ) -> Scorecard:
        """
        Re-score with *improvements_applied* — a dict of
        ``{dimension_name: points_added}``.

        Returns a new :class:`Scorecard` at ``iteration + 1``.
        """
        updated_data: dict[str, Any] = {d.name: d.score for d in scorecard.dimensions}
        for dim_name, delta in improvements_applied.items():
            if dim_name in updated_data:
                updated_data[dim_name] = min(100.0, updated_data[dim_name] + delta)

        return self.score(scorecard.entity_name, updated_data, iteration=scorecard.iteration + 1)

    def generate_improvement_targets(
        self,
        scorecard: Scorecard,
        min_improvement_pct: float = 10.0,
    ) -> list[dict[str, Any]]:
        """
        List dimensions where at least *min_improvement_pct* uplift is achievable.

        Returns a list of ``{dimension, current, target, improvement_pct}`` dicts.
        """
        targets = []
        for dim in scorecard.dimensions:
            potential_gain = dim.improvement_potential
            if potential_gain <= 0:
                continue
            improvement_pct = (potential_gain / max(dim.score, 1.0)) * 100.0
            if improvement_pct >= min_improvement_pct:
                target_score = min(100.0, dim.score + potential_gain * 0.3)
                targets.append(
                    {
                        "dimension": dim.name,
                        "current": round(dim.score, 2),
                        "target": round(target_score, 2),
                        "improvement_pct": round(improvement_pct, 1),
                    }
                )
        return sorted(targets, key=lambda t: t["improvement_pct"], reverse=True)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _extract_dim_score(self, dim_name: str, data: dict[str, Any]) -> float:
        """Extract a 0-100 score for *dim_name* from analysis data."""
        # Direct key hit
        if dim_name in data:
            val = data[dim_name]
            if isinstance(val, (int, float)):
                return max(0.0, min(100.0, float(val)))

        # Alias mappings
        _aliases: dict[str, list[str]] = {
            "user_happiness": ["customer_satisfaction", "nps", "csat", "user_score"],
            "efficiency": ["operational_efficiency", "process_efficiency"],
            "profitability": ["profit_margin", "roi", "revenue_growth"],
            "innovation": ["r_and_d", "patents", "product_launches"],
            "employee_happiness": ["employee_satisfaction", "engagement", "retention"],
            "automation_level": ["automation", "ai_adoption", "digitisation"],
            "market_position": ["market_share", "brand_strength", "competitive_rank"],
            "ai_readiness": ["ai_maturity", "ml_adoption", "data_infrastructure"],
        }
        for alias in _aliases.get(dim_name, []):
            if alias in data and isinstance(data[alias], (int, float)):
                return max(0.0, min(100.0, float(data[alias])))

        # Fallback: neutral score
        return 50.0

    @staticmethod
    def _build_notes(dim_name: str, score: float, data: dict[str, Any]) -> str:
        level = "low" if score < 40 else "moderate" if score < 70 else "high"
        return f"{dim_name.replace('_', ' ').title()} is {level} ({score:.1f}/100)."
