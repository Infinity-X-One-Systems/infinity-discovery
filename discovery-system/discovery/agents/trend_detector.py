"""
TrendDetectorAgent — Temporal pattern detection and trend-breakout signals.

Analyses time-series data derived from ingested content to identify
trend directions, velocity changes, and breakout events.
"""

from __future__ import annotations

import statistics
from datetime import datetime, timezone
from typing import Any

from discovery.agents.base_agent import BaseAgent
from discovery.logger import get_logger

log = get_logger(__name__)

_MIN_DATA_POINTS = 3


class TrendDetectorAgent(BaseAgent):
    """
    Detects patterns in time-series data and identifies trend breakouts.

    Expected *task* keys
    --------------------
    - ``time_series`` (list[dict]): Each item ``{"ts": ISO-str, "value": float,
      "label": str}``.
    - ``topics`` (list[str], optional): Topic labels to analyse.
    - ``sensitivity`` (float, optional): Z-score threshold for breakout
      detection (default 2.0).
    """

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(name="TrendDetectorAgent", **kwargs)

    # ------------------------------------------------------------------
    # BaseAgent interface
    # ------------------------------------------------------------------

    async def execute(self, task: dict[str, Any]) -> dict[str, Any]:
        """
        Detect trends and breakouts in time-series data.

        Returns
        -------
        dict
            ``trends`` (list), ``breakouts`` (list), ``signals`` (list).
        """
        time_series: list[dict[str, Any]] = task.get("time_series", [])
        topics: list[str] = task.get("topics", [])
        sensitivity: float = float(task.get("sensitivity", 2.0))

        if len(time_series) < _MIN_DATA_POINTS:
            log.warning(
                "trend_detector.insufficient_data",
                points=len(time_series),
                required=_MIN_DATA_POINTS,
            )
            return {"trends": [], "breakouts": [], "signals": []}

        # Group by label / topic.
        groups: dict[str, list[dict[str, Any]]] = {}
        for point in time_series:
            label: str = point.get("label", "default")
            groups.setdefault(label, []).append(point)

        trends: list[dict[str, Any]] = []
        breakouts: list[dict[str, Any]] = []
        signals: list[dict[str, Any]] = []

        for label, points in groups.items():
            if len(points) < _MIN_DATA_POINTS:
                continue

            sorted_points = sorted(points, key=lambda p: p.get("ts", ""))
            values = [float(p.get("value", 0.0)) for p in sorted_points]

            direction, velocity = _compute_trend(values)
            trend_record = {
                "label": label,
                "direction": direction,
                "velocity": round(velocity, 4),
                "data_points": len(values),
                "latest_value": values[-1],
            }
            trends.append(trend_record)

            # Breakout detection using Z-score.
            detected = _detect_breakouts(sorted_points, values, sensitivity)
            breakouts.extend(detected)

            if detected:
                signals.append(
                    {
                        "label": label,
                        "signal_type": "breakout",
                        "breakout_count": len(detected),
                        "direction": direction,
                        "ts": datetime.now(timezone.utc).isoformat(),
                    }
                )

        # Topic-level signals.
        for topic in topics:
            signals.append(
                {
                    "label": topic,
                    "signal_type": "topic_mention",
                    "ts": datetime.now(timezone.utc).isoformat(),
                }
            )

        log.info(
            "trend_detector.complete",
            trends=len(trends),
            breakouts=len(breakouts),
            signals=len(signals),
        )

        return {"trends": trends, "breakouts": breakouts, "signals": signals}


# ---------------------------------------------------------------------------
# Module-level helpers
# ---------------------------------------------------------------------------

def _compute_trend(values: list[float]) -> tuple[str, float]:
    """
    Compute linear trend direction and velocity.

    Returns
    -------
    tuple
        (direction: "rising" | "falling" | "flat", velocity: float)
    """
    n = len(values)
    if n < 2:
        return "flat", 0.0

    # Simple linear regression slope.
    xs = list(range(n))
    x_mean = statistics.mean(xs)
    y_mean = statistics.mean(values)

    numerator = sum((xi - x_mean) * (yi - y_mean) for xi, yi in zip(xs, values))
    denominator = sum((xi - x_mean) ** 2 for xi in xs)

    slope = numerator / denominator if denominator != 0 else 0.0
    direction = "rising" if slope > 0.05 else ("falling" if slope < -0.05 else "flat")
    return direction, slope


def _detect_breakouts(
    points: list[dict[str, Any]],
    values: list[float],
    sensitivity: float,
) -> list[dict[str, Any]]:
    """Return points whose value exceeds *sensitivity* standard deviations."""
    if len(values) < 2:
        return []
    mean = statistics.mean(values)
    try:
        stdev = statistics.stdev(values)
    except statistics.StatisticsError:
        return []

    if stdev == 0:
        return []

    breakouts: list[dict[str, Any]] = []
    for point, value in zip(points, values):
        z = (value - mean) / stdev
        if abs(z) >= sensitivity:
            breakouts.append(
                {
                    "ts": point.get("ts"),
                    "value": value,
                    "z_score": round(z, 4),
                    "direction": "up" if z > 0 else "down",
                }
            )
    return breakouts
