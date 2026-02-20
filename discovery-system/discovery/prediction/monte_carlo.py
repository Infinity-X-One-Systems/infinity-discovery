"""
MonteCarloSimulator — N-iteration stochastic simulation.

Uses weighted influence matrices and normally-distributed perturbations
to generate outcome distributions with confidence percentiles.
"""

from __future__ import annotations

import math
import random
from typing import Any

from discovery.config import settings
from discovery.logger import get_logger

log = get_logger(__name__)


class MonteCarloSimulator:
    """
    Runs Monte Carlo simulations over a set of named parameters.

    Each parameter is treated as a random variable drawn from a normal
    distribution centred on its input value.  Influence weights shift the
    effective mean of downstream parameters.

    Parameters
    ----------
    iterations:
        Number of simulation iterations (overrides ``settings``).
    seed:
        Optional random seed for reproducibility.
    """

    def __init__(
        self,
        iterations: int | None = None,
        seed: int | None = None,
    ) -> None:
        self._iterations = iterations or settings.monte_carlo_iterations
        if seed is not None:
            random.seed(seed)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def simulate(
        self,
        parameters: dict[str, float],
        iterations: int | None = None,
        influence_matrix: dict[str, dict[str, float]] | None = None,
    ) -> dict[str, Any]:
        """
        Run Monte Carlo simulation.

        Parameters
        ----------
        parameters:
            Named input parameters with baseline float values.
        iterations:
            Override for number of iterations.
        influence_matrix:
            Optional ``{source: {target: weight}}`` dict. A positive
            weight means *source* shifts *target* upward when *source*
            is above its mean.

        Returns
        -------
        dict
            ``p5``, ``p50``, ``p95`` percentiles, ``mean``, ``std_dev``,
            ``risk_score``, ``outcome_distribution`` (list[float]),
            ``iterations`` (int).
        """
        n = iterations or self._iterations
        if not parameters:
            log.warning("monte_carlo.no_parameters")
            return _empty_result(n)

        log.debug("monte_carlo.start", parameters=list(parameters.keys()), n=n)

        outcomes: list[float] = []
        for _ in range(n):
            sample = _draw_sample(parameters, influence_matrix or {})
            outcome = _aggregate_outcome(sample)
            outcomes.append(outcome)

        result = _summarise(outcomes, n)
        log.debug(
            "monte_carlo.complete",
            p50=result["p50"],
            risk_score=result["risk_score"],
        )
        return result

    # ------------------------------------------------------------------
    # Convenience helpers
    # ------------------------------------------------------------------

    def sensitivity_analysis(
        self,
        parameters: dict[str, float],
        n_bootstrap: int = 100,
    ) -> dict[str, float]:
        """
        Estimate the sensitivity of the outcome to each parameter.

        Returns
        -------
        dict
            ``{parameter_name: sensitivity_score}`` (higher = more impact).
        """
        baseline = self.simulate(parameters, iterations=n_bootstrap)["p50"]
        sensitivities: dict[str, float] = {}

        for key, base_val in parameters.items():
            perturbed = dict(parameters)
            delta = abs(base_val) * 0.1 or 0.1
            perturbed[key] = base_val + delta
            new_p50 = self.simulate(perturbed, iterations=n_bootstrap)["p50"]
            sensitivities[key] = round(abs(new_p50 - baseline) / (delta or 1.0), 6)

        return sensitivities


# ---------------------------------------------------------------------------
# Module-level helpers
# ---------------------------------------------------------------------------

def _draw_sample(
    parameters: dict[str, float],
    influence_matrix: dict[str, dict[str, float]],
) -> dict[str, float]:
    """Draw a single sample with influence adjustments."""
    sample: dict[str, float] = {}

    # First pass: draw uncorrelated samples.
    for key, base in parameters.items():
        std = max(abs(base) * 0.15, 0.01)
        sample[key] = base + random.gauss(0, std)

    # Second pass: apply influence matrix shifts.
    for source, targets in influence_matrix.items():
        if source not in sample:
            continue
        base = parameters.get(source, 0.0)
        deviation = sample[source] - base
        for target, weight in targets.items():
            if target in sample:
                shift_std = abs(deviation * weight * 0.5)
                sample[target] += random.gauss(deviation * weight, shift_std)

    return sample


def _aggregate_outcome(sample: dict[str, float]) -> float:
    """Combine sampled values into a single scalar outcome."""
    if not sample:
        return 0.0
    values = list(sample.values())
    return sum(values) / len(values)


def _summarise(outcomes: list[float], n: int) -> dict[str, Any]:
    """Compute summary statistics from the outcome distribution."""
    if not outcomes:
        return _empty_result(n)

    sorted_outcomes = sorted(outcomes)
    count = len(sorted_outcomes)

    def pct(p: float) -> float:
        idx = max(0, min(count - 1, int(p / 100 * count)))
        return round(sorted_outcomes[idx], 6)

    mean = sum(outcomes) / count
    variance = sum((x - mean) ** 2 for x in outcomes) / count
    std_dev = math.sqrt(variance)

    p5 = pct(5)
    p50 = pct(50)
    p95 = pct(95)

    # Risk score: fraction of outcomes below zero (or below p5 baseline).
    negative_fraction = sum(1 for x in outcomes if x < 0) / count
    band_width = abs(p95 - p5)
    normalised_spread = band_width / (abs(p50) + 1.0)
    risk_score = round(min(1.0, 0.5 * negative_fraction + 0.5 * min(1.0, normalised_spread)), 4)

    return {
        "p5": p5,
        "p50": p50,
        "p95": p95,
        "mean": round(mean, 6),
        "std_dev": round(std_dev, 6),
        "risk_score": risk_score,
        "outcome_distribution": sorted_outcomes,
        "iterations": n,
    }


def _empty_result(n: int) -> dict[str, Any]:
    return {
        "p5": 0.0,
        "p50": 0.0,
        "p95": 0.0,
        "mean": 0.0,
        "std_dev": 0.0,
        "risk_score": 0.5,
        "outcome_distribution": [],
        "iterations": n,
    }
