"""
SimulationOrchestratorAgent — Multi-scenario Monte Carlo forecasting.

Delegates to the MonteCarloSimulator and PredictionForecaster to produce
confidence-banded outcome distributions for each scenario.
"""

from __future__ import annotations

from typing import Any

from discovery.agents.base_agent import BaseAgent
from discovery.prediction.monte_carlo import MonteCarloSimulator
from discovery.prediction.forecaster import PredictionForecaster
from discovery.logger import get_logger

log = get_logger(__name__)


class SimulationOrchestratorAgent(BaseAgent):
    """
    Runs multi-scenario forecasting and Monte Carlo simulation.

    Expected *task* keys
    --------------------
    - ``scenarios`` (list[dict]): Each scenario has ``name`` (str) and
      ``parameters`` (dict of named float inputs).
    - ``iterations`` (int, optional): MC iteration count (default from config).
    - ``time_series`` (list[dict], optional): Historical time-series for
      Prophet/ARIMA forecasting.
    - ``horizon_days`` (int, optional): Forecast horizon in days (default 90).
    """

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(name="SimulationOrchestratorAgent", **kwargs)
        self._mc = MonteCarloSimulator()
        self._forecaster = PredictionForecaster()

    # ------------------------------------------------------------------
    # BaseAgent interface
    # ------------------------------------------------------------------

    async def execute(self, task: dict[str, Any]) -> dict[str, Any]:
        """
        Execute all scenarios and return aggregated simulation results.

        Returns
        -------
        dict
            ``scenario_results`` (list), ``forecast`` (dict),
            ``confidence_bands`` (dict), ``risk_score`` (float).
        """
        scenarios: list[dict[str, Any]] = task.get("scenarios", [])
        iterations: int = int(task.get("iterations", 0)) or None  # type: ignore[assignment]
        time_series: list[dict[str, Any]] = task.get("time_series", [])
        horizon_days: int = int(task.get("horizon_days", 90))

        if not scenarios:
            log.warning("simulation_orchestrator.no_scenarios")
            scenarios = [{"name": "baseline", "parameters": {}}]

        log.info(
            "simulation_orchestrator.start",
            scenario_count=len(scenarios),
            iterations=iterations,
            horizon_days=horizon_days,
        )

        scenario_results: list[dict[str, Any]] = []
        for scenario in scenarios:
            try:
                mc_result = self._mc.simulate(
                    parameters=scenario.get("parameters", {}),
                    iterations=iterations,
                )
                scenario_results.append(
                    {
                        "name": scenario.get("name", "unnamed"),
                        "mc_result": mc_result,
                    }
                )
            except Exception as exc:
                log.warning(
                    "simulation_orchestrator.scenario_failed",
                    scenario=scenario.get("name"),
                    error=str(exc),
                )
                scenario_results.append(
                    {
                        "name": scenario.get("name", "unnamed"),
                        "error": str(exc),
                    }
                )

        # Time-series forecast.
        forecast: dict[str, Any] = {}
        if time_series:
            try:
                forecast = self._forecaster.forecast(
                    time_series=time_series,
                    horizon_days=horizon_days,
                )
            except Exception as exc:
                log.warning(
                    "simulation_orchestrator.forecast_failed",
                    error=str(exc),
                )
                forecast = {"error": str(exc)}

        # Aggregate confidence bands across scenarios.
        confidence_bands = _aggregate_bands(scenario_results)
        risk_score = _aggregate_risk(scenario_results, forecast)

        log.info(
            "simulation_orchestrator.complete",
            scenarios=len(scenario_results),
            risk_score=risk_score,
        )

        return {
            "scenario_results": scenario_results,
            "forecast": forecast,
            "confidence_bands": confidence_bands,
            "risk_score": risk_score,
        }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _aggregate_bands(
    scenario_results: list[dict[str, Any]],
) -> dict[str, float]:
    """Average p5/p50/p95 bands across all successful scenarios."""
    p5s, p50s, p95s = [], [], []
    for sr in scenario_results:
        mc = sr.get("mc_result", {})
        if "p5" in mc:
            p5s.append(mc["p5"])
        if "p50" in mc:
            p50s.append(mc["p50"])
        if "p95" in mc:
            p95s.append(mc["p95"])

    def safe_avg(lst: list[float]) -> float:
        return sum(lst) / len(lst) if lst else 0.0

    return {
        "p5": round(safe_avg(p5s), 4),
        "p50": round(safe_avg(p50s), 4),
        "p95": round(safe_avg(p95s), 4),
    }


def _aggregate_risk(
    scenario_results: list[dict[str, Any]],
    forecast: dict[str, Any],
) -> float:
    """Produce a single 0–1 risk score from simulation outputs."""
    risk_scores: list[float] = []
    for sr in scenario_results:
        mc = sr.get("mc_result", {})
        if "risk_score" in mc:
            risk_scores.append(float(mc["risk_score"]))
    if "risk_score" in forecast:
        risk_scores.append(float(forecast["risk_score"]))
    return round(sum(risk_scores) / len(risk_scores), 4) if risk_scores else 0.5
