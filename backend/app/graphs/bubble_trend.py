"""Linear trend line and fit annotation for bubble plots."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import plotly.graph_objects as go
from scipy import stats

from app.graphs.bubble_models import BubbleTrendLineResult
from app.graphs.common import format_number

_TREND_LINE_COLOR = "#333333"
_TREND_LINE_WIDTH = 2.0
_TREND_LINE_POINTS = 100
_NO_FIT_NOTE = "Trend line needs at least two plotted points with different X values."
_NO_VALUE_NOTE = "Trend line could not be computed for these values."
_NO_LINE_NOTE = "Trend line could not be drawn for these values."
_CONFIDENCE_LEVEL = 0.95


@dataclass(frozen=True)
class TrendFit:
    slope: float
    intercept: float
    r_squared: float | None
    p_value: float | None
    slope_stderr: float | None
    intercept_stderr: float | None
    slope_ci_lower: float | None
    slope_ci_upper: float | None
    intercept_ci_lower: float | None
    intercept_ci_upper: float | None
    point_count: int
    confidence_level: float


def _trend_result(label: str, fit: TrendFit) -> BubbleTrendLineResult:
    return BubbleTrendLineResult(
        label=label,
        slope=fit.slope,
        intercept=fit.intercept,
        r_squared=fit.r_squared,
        p_value=fit.p_value,
        slope_stderr=fit.slope_stderr,
        intercept_stderr=fit.intercept_stderr,
        slope_ci_lower=fit.slope_ci_lower,
        slope_ci_upper=fit.slope_ci_upper,
        intercept_ci_lower=fit.intercept_ci_lower,
        intercept_ci_upper=fit.intercept_ci_upper,
        point_count=fit.point_count,
        confidence_level=fit.confidence_level,
    )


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
) -> tuple[dict[str, Any] | None, dict[str, Any] | None, list[str], TrendFit | None]:
    """Fit an ordinary least squares line and return its trace, annotation, notes, and fit stats."""
    count = len(xs)
    if count < 2:
        return None, None, [_NO_FIT_NOTE], None
    mean_x = sum(xs) / count
    var_x = sum((x - mean_x) ** 2 for x in xs)
    if var_x == 0:
        return None, None, [_NO_FIT_NOTE], None

    regression = stats.linregress(xs, ys)
    slope = float(regression.slope)
    intercept = float(regression.intercept)
    if not math.isfinite(slope) or not math.isfinite(intercept):
        return None, None, [_NO_VALUE_NOTE], None

    rvalue = regression.rvalue
    r2: float | None = None
    if isinstance(rvalue, (int, float)) and math.isfinite(rvalue):
        r2 = max(0.0, min(1.0, float(rvalue) ** 2))

    p_value_raw = regression.pvalue
    p_value = (
        float(p_value_raw)
        if isinstance(p_value_raw, (int, float)) and math.isfinite(p_value_raw)
        else None
    )
    slope_stderr_raw = regression.stderr
    slope_stderr = (
        float(slope_stderr_raw)
        if isinstance(slope_stderr_raw, (int, float)) and math.isfinite(slope_stderr_raw)
        else None
    )
    intercept_stderr_raw = regression.intercept_stderr
    intercept_stderr = (
        float(intercept_stderr_raw)
        if isinstance(intercept_stderr_raw, (int, float)) and math.isfinite(intercept_stderr_raw)
        else None
    )

    slope_ci_lower: float | None = None
    slope_ci_upper: float | None = None
    intercept_ci_lower: float | None = None
    intercept_ci_upper: float | None = None
    degrees_of_freedom = count - 2
    if degrees_of_freedom >= 1:
        try:
            t_critical = float(stats.t.ppf((1.0 + _CONFIDENCE_LEVEL) / 2.0, degrees_of_freedom))
        except (ValueError, OverflowError):
            t_critical = float("nan")
        if math.isfinite(t_critical):
            if slope_stderr is not None:
                margin = t_critical * slope_stderr
                slope_ci_lower = slope - margin
                slope_ci_upper = slope + margin
            if intercept_stderr is not None:
                margin = t_critical * intercept_stderr
                intercept_ci_lower = intercept - margin
                intercept_ci_upper = intercept + margin

    fit = TrendFit(
        slope=slope,
        intercept=intercept,
        r_squared=r2,
        p_value=p_value,
        slope_stderr=slope_stderr,
        intercept_stderr=intercept_stderr,
        slope_ci_lower=slope_ci_lower,
        slope_ci_upper=slope_ci_upper,
        intercept_ci_lower=intercept_ci_lower,
        intercept_ci_upper=intercept_ci_upper,
        point_count=count,
        confidence_level=_CONFIDENCE_LEVEL,
    )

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
        return None, None, [*notes, _NO_LINE_NOTE], fit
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
    return trace, annotation, notes, fit


def add_bubble_trend_lines(
    figure: Any,
    params: Any,
    xs: list[float],
    ys: list[float],
    colors_categorical: list[str],
    x_log: bool,
    y_log: bool,
    style: Any,
    categorical_colors: dict[str, str] | None,
    notes: list[str],
) -> tuple[list[dict[str, Any]], list[BubbleTrendLineResult]]:
    """Add global or per-category trend lines and return their annotations."""
    annotations: list[dict[str, Any]] = []
    results: list[BubbleTrendLineResult] = []
    if params.trend_line == "linear":
        trend_trace, annotation, trend_notes, fit = linear_trend_line(
            xs, ys, x_log=x_log, y_log=y_log, font_size=style.font_size
        )
        notes.extend(trend_notes)
        if trend_trace is not None:
            figure.add_trace(go.Scatter(**trend_trace))
        if annotation is not None:
            annotations.append(annotation)
        if fit is not None:
            results.append(_trend_result("all", fit))
    elif params.trend_line == "linear_by_category":
        if categorical_colors is None:
            notes.append("Per-category trend lines require a categorical color column.")
        else:
            for index, (category, color) in enumerate(categorical_colors.items()):
                indices = [i for i, value in enumerate(colors_categorical) if value == category]
                category_xs = [xs[i] for i in indices]
                category_ys = [ys[i] for i in indices]
                trend_trace, annotation, trend_notes, fit = linear_trend_line(
                    category_xs,
                    category_ys,
                    x_log=x_log,
                    y_log=y_log,
                    font_size=style.font_size,
                )
                for trend_note in trend_notes:
                    notes.append(f"{category}: {trend_note}")
                if trend_trace is not None:
                    trend_trace.setdefault("line", {})["color"] = color
                    trend_trace["name"] = f"{category} trend line"
                    figure.add_trace(go.Scatter(**trend_trace))
                if annotation is not None:
                    annotation.setdefault("font", {})["color"] = color
                    annotation["y"] = 0.98 - 0.06 * index
                    annotations.append(annotation)
                if fit is not None:
                    results.append(_trend_result(category, fit))
    return annotations, results
