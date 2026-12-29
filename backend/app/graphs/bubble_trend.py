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

    text = f"y = {format_number(slope)}x"
    text += (
        f" + {format_number(intercept)}" if intercept >= 0 else f" - {format_number(-intercept)}"
    )
    notes: list[str] = []
    if r2 is None:
        notes.append("R² is not defined because Y does not vary.")
    else:
        text += f"<br>R² = {format_number(r2)}"

    line_x: list[float] = []
    line_y: list[float] = []
    skipped = 0
    for value in _grid(min(xs), max(xs), x_log):
        fitted = slope * value + intercept
        if not math.isfinite(fitted) or (y_log and fitted <= 0):
            skipped += 1
            continue
        line_x.append(value)
        line_y.append(fitted)
    if len(line_x) < 2:
        return None, None, [*notes, "Trend line could not be drawn on this axis scale."]
    if skipped and y_log:
        notes.append(
            "The trend line stops where fitted values are zero or below on the log Y axis."
        )
    trace: dict[str, Any] = {
        "x": line_x,
        "y": line_y,
        "mode": "lines",
        "line": {"color": _TREND_LINE_COLOR, "width": _TREND_LINE_WIDTH},
        "name": "",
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
