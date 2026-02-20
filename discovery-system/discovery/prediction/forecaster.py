"""
PredictionForecaster — Multi-scenario time-series forecasting.

Uses Prophet (primary) with ARIMA/statsmodels fallback to produce
scenario-based forecasts with risk scoring and adoption likelihood.
"""

from __future__ import annotations

from typing import Any

from discovery.config import settings
from discovery.logger import get_logger

log = get_logger(__name__)


class PredictionForecaster:
    """
    Generates multi-scenario timeline forecasts for discovery signals.

    Parameters
    ----------
    horizon_days:
        Default forecast horizon in calendar days.
    """

    def __init__(self, horizon_days: int = 90) -> None:
        self._horizon_days = horizon_days

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def forecast(
        self,
        time_series: list[dict[str, Any]],
        horizon_days: int | None = None,
    ) -> dict[str, Any]:
        """
        Produce a multi-scenario forecast.

        Parameters
        ----------
        time_series:
            List of ``{"ts": ISO-str, "value": float}`` dicts.
        horizon_days:
            Forecast horizon (overrides constructor default).

        Returns
        -------
        dict
            ``scenarios`` (list), ``confidence_bands`` (dict),
            ``risk_score`` (float 0–1), ``adoption_likelihood`` (float),
            ``impact_projection`` (float).
        """
        horizon = horizon_days or self._horizon_days

        if not time_series:
            log.warning("forecaster.empty_input")
            return _empty_forecast()

        # Try Prophet first.
        try:
            return self._prophet_forecast(time_series, horizon)
        except Exception as exc:
            log.warning("forecaster.prophet_failed", error=str(exc))

        # Fallback to ARIMA.
        try:
            return self._arima_forecast(time_series, horizon)
        except Exception as exc:
            log.warning("forecaster.arima_failed", error=str(exc))

        # Final fallback: linear extrapolation.
        return self._linear_forecast(time_series, horizon)

    # ------------------------------------------------------------------
    # Private backends
    # ------------------------------------------------------------------

    def _prophet_forecast(
        self,
        time_series: list[dict[str, Any]],
        horizon: int,
    ) -> dict[str, Any]:
        import pandas as pd  # noqa: PLC0415
        from prophet import Prophet  # noqa: PLC0415

        df = _to_prophet_df(time_series)
        if len(df) < 3:
            raise ValueError("Insufficient data for Prophet.")

        model = Prophet(interval_width=0.95, daily_seasonality=False)
        model.fit(df)

        future = model.make_future_dataframe(periods=horizon)
        forecast_df = model.predict(future)

        tail = forecast_df.tail(horizon)
        scenarios = _prophet_scenarios(tail)
        risk_score = _compute_risk(forecast_df)
        adoption = _adoption_likelihood(forecast_df)
        impact = _impact_projection(forecast_df)
        bands = {
            "p5": float(tail["yhat_lower"].min()),
            "p50": float(tail["yhat"].mean()),
            "p95": float(tail["yhat_upper"].max()),
        }

        return {
            "scenarios": scenarios,
            "confidence_bands": bands,
            "risk_score": risk_score,
            "adoption_likelihood": adoption,
            "impact_projection": impact,
            "backend": "prophet",
        }

    def _arima_forecast(
        self,
        time_series: list[dict[str, Any]],
        horizon: int,
    ) -> dict[str, Any]:
        import numpy as np  # noqa: PLC0415
        from statsmodels.tsa.arima.model import ARIMA  # noqa: PLC0415

        values = [float(p.get("value", 0.0)) for p in time_series]
        if len(values) < 5:
            raise ValueError("Insufficient data for ARIMA.")

        model = ARIMA(values, order=(1, 1, 1))
        result = model.fit()
        forecast = result.forecast(steps=horizon)
        conf_int = result.get_forecast(steps=horizon).conf_int()

        bands = {
            "p5": float(conf_int.iloc[:, 0].min()),
            "p50": float(np.mean(forecast)),
            "p95": float(conf_int.iloc[:, 1].max()),
        }
        risk_score = _simple_risk_from_bands(bands)

        return {
            "scenarios": _simple_scenarios(bands),
            "confidence_bands": bands,
            "risk_score": risk_score,
            "adoption_likelihood": max(0.0, 1.0 - risk_score),
            "impact_projection": bands["p50"],
            "backend": "arima",
        }

    def _linear_forecast(
        self,
        time_series: list[dict[str, Any]],
        horizon: int,
    ) -> dict[str, Any]:
        """Naïve linear extrapolation fallback."""
        values = [float(p.get("value", 0.0)) for p in time_series]
        if len(values) < 2:
            return _empty_forecast()

        slope = (values[-1] - values[0]) / max(len(values) - 1, 1)
        p50 = values[-1] + slope * horizon
        spread = abs(p50 * 0.2) or 1.0
        bands = {
            "p5": round(p50 - spread, 4),
            "p50": round(p50, 4),
            "p95": round(p50 + spread, 4),
        }
        risk_score = _simple_risk_from_bands(bands)

        return {
            "scenarios": _simple_scenarios(bands),
            "confidence_bands": bands,
            "risk_score": risk_score,
            "adoption_likelihood": max(0.0, 1.0 - risk_score),
            "impact_projection": round(p50, 4),
            "backend": "linear",
        }


# ---------------------------------------------------------------------------
# Module-level helpers
# ---------------------------------------------------------------------------

def _empty_forecast() -> dict[str, Any]:
    return {
        "scenarios": [],
        "confidence_bands": {"p5": 0.0, "p50": 0.0, "p95": 0.0},
        "risk_score": 0.5,
        "adoption_likelihood": 0.5,
        "impact_projection": 0.0,
        "backend": "none",
    }


def _to_prophet_df(time_series: list[dict[str, Any]]) -> Any:
    import pandas as pd  # noqa: PLC0415

    rows = []
    for point in time_series:
        ts = point.get("ts") or point.get("date") or ""
        value = point.get("value", 0.0)
        if ts:
            rows.append({"ds": pd.to_datetime(ts), "y": float(value)})
    return pd.DataFrame(rows).sort_values("ds").reset_index(drop=True)


def _prophet_scenarios(tail: Any) -> list[dict[str, Any]]:
    import pandas as pd  # noqa: PLC0415

    return [
        {
            "name": "optimistic",
            "projection": round(float(tail["yhat_upper"].mean()), 4),
        },
        {
            "name": "base",
            "projection": round(float(tail["yhat"].mean()), 4),
        },
        {
            "name": "pessimistic",
            "projection": round(float(tail["yhat_lower"].mean()), 4),
        },
    ]


def _simple_scenarios(bands: dict[str, float]) -> list[dict[str, Any]]:
    return [
        {"name": "optimistic", "projection": bands["p95"]},
        {"name": "base", "projection": bands["p50"]},
        {"name": "pessimistic", "projection": bands["p5"]},
    ]


def _compute_risk(forecast_df: Any) -> float:
    """Risk ∝ coefficient of variation of the forecast."""
    try:
        std = float(forecast_df["yhat"].std())
        mean = float(forecast_df["yhat"].mean())
        if mean == 0:
            return 0.5
        cv = abs(std / mean)
        return round(min(1.0, cv), 4)
    except Exception:
        return 0.5


def _adoption_likelihood(forecast_df: Any) -> float:
    """Likelihood of adoption ≈ fraction of forecast above baseline."""
    try:
        baseline = float(forecast_df["yhat"].iloc[0])
        above = (forecast_df["yhat"] > baseline).sum()
        return round(float(above) / len(forecast_df), 4)
    except Exception:
        return 0.5


def _impact_projection(forecast_df: Any) -> float:
    try:
        return round(float(forecast_df["yhat"].iloc[-1]), 4)
    except Exception:
        return 0.0


def _simple_risk_from_bands(bands: dict[str, float]) -> float:
    spread = bands["p95"] - bands["p5"]
    base = abs(bands["p50"]) or 1.0
    return round(min(1.0, spread / (base * 4)), 4)
