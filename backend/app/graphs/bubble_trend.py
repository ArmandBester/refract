"""Linear trend line and fit annotation for bubble plots."""

from __future__ import annotations

import math
from typing import Any

from app.graphs.common import format_number

_TREND_LINE_COLOR = "#333333"
_TREND_LINE_WIDTH = 2.0
_TREND_LINE_POINTS = 100
_NO_FIT_NOTE = "Trend line needs at least two plotted points with different X values."
_NO_VALUE_NOTE = "Trend line could not be computed for these values."
_NO_LINE_NOTE = "Trend line could not be drawn for these values."


def _grid(x_min: float, x_max: float, x_log: bool) -> list[float]:
    steps = _TREND_LINE_POINTS - 1
    if x_log:
        return [x_min * (x_max / x_min) ** (index / steps) for index in range(steps + 1)]
    return [x_min + (x_max - x_min) * index / steps for index in range(steps + 1)]


def linear_trend_line(
    xs: list[float],
    ys: list[float],
    *,
    x_log: bool,
    y_log: bool,
    font_size: float,
) -> tuple[dict[str, Any] | None, dict[str, Any] | None, list[str]]:
    """Fit an ordinary least squares line and return its trace, annotation, and notes."""
    count = len(xs)
    if count < 2:
        return None, None, [_NO_FIT_NOTE]
    mean_x = sum(xs) / count
    mean_y = sum(ys) / count
    var_x = sum((x - mean_x) ** 2 for x in xs)
    if var_x == 0:
        return None, None, [_NO_FIT_NOTE]
    slope = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys, strict=True)) / var_x
    intercept = mean_y - slope * mean_x
    if not math.isfinite(slope) or not math.isfinite(intercept):
        return None, None, [_NO_VALUE_NOTE]

    ss_tot = sum((y - mean_y) ** 2 for y in ys)
    ss_res = sum((y - (slope * x + intercept)) ** 2 for x, y in zip(xs, ys, strict=True))
    r2: float | None = None
    if ss_tot > 0:
        r2 = max(0.0, min(1.0, 1.0 - ss_res / ss_tot))

    sign = "+" if intercept >= 0 else "-"
    text = f"y = {format_number(slope)}x {sign} {format_number(abs(intercept))}"
    notes: list[str] = []
    if r2 is None:
        notes.append("R² is not defined because Y does not vary.")
    else:
        text += f"<br>R² = {format_number(r2)}"

    grid = _grid(min(xs), max(xs), x_log)
    points: list[tuple[float, float]] = []
    for value in grid:
        fitted = slope * value + intercept
        if math.isfinite(fitted) and (not y_log or fitted > 0):
            points.append((value, fitted))
    if len(points) < 2:
        return None, None, [*notes, _NO_LINE_NOTE]
    if y_log and len(points) < len(grid):
        notes.append(
            "The trend line stops where fitted values are zero or below on the log Y axis."
        )
    trace: dict[str, Any] = {
        "x": [value for value, _ in points],
        "y": [fitted for _, fitted in points],
        "mode": "lines",
        "line": {"color": _TREND_LINE_COLOR, "width": _TREND_LINE_WIDTH},
        "showlegend": False,
        "hoverinfo": "skip",
    }
    annotation: dict[str, Any] = {
        "text": text,
        "xref": "paper",
        "yref": "paper",
        "x": 0.02,
        "y": 0.98,
        "xanchor": "left",
        "yanchor": "top",
        "showarrow": False,
        "font": {"size": max(font_size - 2.0, 6.0), "color": _TREND_LINE_COLOR},
    }
    return trace, annotation, notes
