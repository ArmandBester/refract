"""Linear trend line and fit annotation for bubble plots."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import plotly.graph_objects as go
from plotly.subplots import make_subplots
from scipy import stats

from app.graphs.bubble_models import (
    BubbleTrendInfluenceDiagnostics,
    BubbleTrendInfluencePoint,
    BubbleTrendLineResult,
    BubbleTrendRefitComparison,
    BubbleTrendRefitStats,
)
from app.graphs.common import format_number, rgba, serialize_figure, style_layout
from app.graphs.models import FigurePayload, GraphStyle


def _optional_finite(value: Any) -> float | None:
    """Return a finite float, or None when the value is missing or non-finite."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


_TREND_LINE_COLOR = "#333333"
_TREND_LINE_WIDTH = 2.0
_TREND_LINE_POINTS = 100
_FLAGGED_INFLUENCE_COLOR = "#b23a48"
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
    confidence_level: float = 0.95,
    standardized_residual_threshold: float = 2.0,
    label: str = "all",
    weights: list[float] | None = None,
) -> tuple[
    dict[str, Any] | None,
    dict[str, Any] | None,
    list[str],
    BubbleTrendLineResult | None,
    dict[str, Any] | None,
    dict[str, Any] | None,
]:
    """Fit an OLS line; return trace, annotation, notes, fit stats, bands."""
    count = len(xs)
    if count < 2:
        return None, None, [_NO_FIT_NOTE], None, None, None
    if weights is None:
        weights_list = [1.0] * count
    else:
        weights_list = weights
        if len(weights_list) != count:
            return None, None, [_NO_VALUE_NOTE], None, None, None
        weight_sum = sum(weights_list)
        if weight_sum <= 0 or not math.isfinite(weight_sum):
            return None, None, [_NO_VALUE_NOTE], None, None, None

    weight_sum = sum(weights_list)
    mean_x = sum(w * x for w, x in zip(weights_list, xs, strict=True)) / weight_sum
    mean_y = sum(w * y for w, y in zip(weights_list, ys, strict=True)) / weight_sum
    sxx = sum(w * (x - mean_x) ** 2 for w, x in zip(weights_list, xs, strict=True))
    sxy = sum(w * (x - mean_x) * (y - mean_y) for w, x, y in zip(weights_list, xs, ys, strict=True))
    if sxx == 0:
        return None, None, [_NO_FIT_NOTE], None, None, None
    slope = sxy / sxx
    intercept = mean_y - slope * mean_x
    if not math.isfinite(slope) or not math.isfinite(intercept):
        return None, None, [_NO_VALUE_NOTE], None, None, None
    residuals = [y - (slope * x + intercept) for x, y in zip(xs, ys, strict=True)]
    residual_sum_of_squares = sum(
        w * residual * residual for w, residual in zip(weights_list, residuals, strict=True)
    )
    tss = sum(w * (y - mean_y) ** 2 for w, y in zip(weights_list, ys, strict=True))
    r2 = None if tss == 0 else 1.0 - residual_sum_of_squares / tss
    band_mean_x = mean_x
    band_sxx = sxx
    band_weight_sum = weight_sum
    if r2 is not None:
        r2 = max(0.0, min(1.0, r2))
    degrees_of_freedom = count - 2
    # Weighted standard errors are filled in below for all fits.
    slope_stderr = None
    intercept_stderr = None
    p_value = None

    slope_ci_lower: float | None = None
    slope_ci_upper: float | None = None
    intercept_ci_lower: float | None = None
    intercept_ci_upper: float | None = None
    residual_standard_error: float | None = None
    t_critical: float | None = None
    if degrees_of_freedom >= 1:
        residual_standard_error = _optional_finite(
            math.sqrt(residual_sum_of_squares / degrees_of_freedom)
        )
        t_critical = _optional_finite(
            stats.t.ppf((1.0 + confidence_level) / 2.0, degrees_of_freedom)
        )
    if residual_standard_error is not None and tss != 0:
        # standard errors (weighted or unweighted with unit weights)
        sxx_value = sxx
        weight_sum_value = weight_sum
        mean_x_value = mean_x
        slope_stderr = _optional_finite(residual_standard_error / math.sqrt(sxx_value))
        intercept_stderr = _optional_finite(
            residual_standard_error
            * math.sqrt(1.0 / weight_sum_value + mean_x_value * mean_x_value / sxx_value)
        )
        if slope_stderr is not None and t_critical is not None:
            t_value = slope / slope_stderr if slope_stderr != 0 else float("inf")
            p_value = _optional_finite(2.0 * stats.t.sf(abs(t_value), degrees_of_freedom))
    if t_critical is not None:
        if slope_stderr is not None:
            margin = t_critical * slope_stderr
            slope_ci_lower = slope - margin
            slope_ci_upper = slope + margin
        if intercept_stderr is not None:
            margin = t_critical * intercept_stderr
            intercept_ci_lower = intercept - margin
            intercept_ci_upper = intercept + margin

    residual_values = [y - (slope * x + intercept) for x, y in zip(xs, ys, strict=True)]

    # Outlier and influence diagnostics.
    leverage_weights = weights_list
    zero_residual_variance = residual_standard_error is None or residual_standard_error <= 0
    unit_leverage = False
    influence_points: list[BubbleTrendInfluencePoint] = []
    standardized_flagged: list[int] = []
    cooks_flagged: list[int] = []
    leverage_flagged: list[int] = []
    cooks_threshold_value: float | None = None
    leverage_threshold_value: float | None = (
        3.0 * 2.0 / count if degrees_of_freedom >= 1 and count > 0 else None
    )
    if degrees_of_freedom >= 1:
        cooks_threshold_value = float(stats.f.ppf(0.5, 2, degrees_of_freedom))
    for index, (x_value, residual_value) in enumerate(
        zip(xs, residual_values, strict=True), start=1
    ):
        w_i = leverage_weights[index - 1]
        h_value = w_i * (1.0 / band_weight_sum + (x_value - band_mean_x) ** 2 / band_sxx)
        standardized = None
        cooks = None
        if degrees_of_freedom >= 1 and not zero_residual_variance and h_value < 1.0:
            assert residual_standard_error is not None
            standardized = residual_value / (
                residual_standard_error * math.sqrt((1.0 - h_value) / w_i)
            )
            cooks = standardized * standardized * h_value / (2.0 * (1.0 - h_value))
        elif h_value >= 1.0:
            unit_leverage = True
        standardized_is_flagged = (
            standardized is not None and abs(standardized) > standardized_residual_threshold
        )
        cooks_is_flagged = (
            cooks is not None
            and cooks_threshold_value is not None
            and cooks > cooks_threshold_value
        )
        leverage_is_flagged = (
            leverage_threshold_value is not None and h_value > leverage_threshold_value
        )
        if standardized_is_flagged:
            standardized_flagged.append(index)
        if cooks_is_flagged:
            cooks_flagged.append(index)
        if leverage_is_flagged:
            leverage_flagged.append(index)
        influence_points.append(
            BubbleTrendInfluencePoint(
                standardized_residual=standardized,
                leverage=h_value,
                cooks_distance=cooks,
                standardized_residual_flagged=standardized_is_flagged,
                cooks_distance_flagged=cooks_is_flagged,
                leverage_flagged=leverage_is_flagged,
            )
        )
    influence_available = degrees_of_freedom >= 1
    note_parts: list[str] = []
    if degrees_of_freedom < 1:
        note_parts.append(
            "Residual standard error is undefined; influence diagnostics are not available."
        )
    elif zero_residual_variance:
        note_parts.append(
            "Residual standard error is zero; "
            "standardized residuals and Cook's distance are undefined."
        )
    elif unit_leverage:
        note_parts.append(
            "A point has leverage 1; its standardized residual and Cook's distance are undefined."
        )
    if degrees_of_freedom >= 1:
        threshold_text = (
            f"{cooks_threshold_value:.4g}" if cooks_threshold_value is not None else "undefined"
        )
        note_parts.append(
            "Pairs are flagged when |standardized residual| > "
            + format(standardized_residual_threshold, "g")
            + ", Cook's distance > "
            + threshold_text
            + ", or leverage > "
            + format(leverage_threshold_value, "g")
            + " (Cook's threshold = F(0.5; 2, n - 2); "
            + "leverage threshold = 3 * p / n from R influence.measures)."
        )
        flagged_parts: list[str] = []
        if standardized_flagged:
            flagged_parts.append(
                "standardized residual: " + ", ".join(str(index) for index in standardized_flagged)
            )
        if cooks_flagged:
            flagged_parts.append(
                "Cook's distance: " + ", ".join(str(index) for index in cooks_flagged)
            )
        if leverage_flagged:
            flagged_parts.append(
                "leverage: " + ", ".join(str(index) for index in leverage_flagged)
            )
        if flagged_parts:
            note_parts.append("Flagged pairs: " + "; ".join(flagged_parts) + ".")
        else:
            note_parts.append("No pairs are flagged.")
    influence_diagnostics = BubbleTrendInfluenceDiagnostics(
        available=influence_available,
        points=influence_points if degrees_of_freedom >= 1 else [],
        standardized_residual_threshold=(
            standardized_residual_threshold if degrees_of_freedom >= 1 else None
        ),
        cooks_distance_threshold=cooks_threshold_value,
        leverage_threshold=leverage_threshold_value,
        note=" ".join(note_parts) if note_parts else None,
    )

    result = BubbleTrendLineResult(
        label=label,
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
        residual_sum_of_squares=residual_sum_of_squares,
        residual_standard_error=residual_standard_error,
        residual_degrees_of_freedom=degrees_of_freedom,
        influence=influence_diagnostics,
        confidence_level=confidence_level,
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
        return None, None, [*notes, _NO_LINE_NOTE], result, None, None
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
    # Confidence band for the mean response.
    confidence_band_trace: dict[str, Any] | None = None
    prediction_band_trace: dict[str, Any] | None = None
    if count >= 3 and t_critical is not None:
        mse = residual_sum_of_squares / degrees_of_freedom
        pct = int(round(confidence_level * 100))
        # Confidence (mean response) band.
        upper: list[float] = []
        lower: list[float] = []
        band_xs: list[float] = []
        for value, fitted in points:
            se_mean = math.sqrt(
                mse * (1.0 / band_weight_sum + (value - band_mean_x) ** 2 / band_sxx)
            )
            if not math.isfinite(se_mean):
                band_xs = []
                break
            margin = t_critical * se_mean
            upper.append(fitted + margin)
            lower.append(fitted - margin)
            band_xs.append(value)
        if len(band_xs) == len(points):
            confidence_band_trace = {
                "x": band_xs + list(reversed(band_xs)),
                "y": upper + list(reversed(lower)),
                "fill": "toself",
                "fillcolor": rgba(_TREND_LINE_COLOR, 0.12),
                "line": {"color": "rgba(0, 0, 0, 0)", "width": 0},
                "mode": "lines",
                "name": f"{pct}% confidence band",
                "showlegend": False,
                "hoverinfo": "skip",
            }
        # Prediction (new observation) band.
        upper = []
        lower = []
        band_xs = []
        for value, fitted in points:
            se_pred = math.sqrt(
                mse * (1.0 + 1.0 / band_weight_sum + (value - band_mean_x) ** 2 / band_sxx)
            )
            if not math.isfinite(se_pred):
                band_xs = []
                break
            margin = t_critical * se_pred
            upper.append(fitted + margin)
            lower.append(fitted - margin)
            band_xs.append(value)
        if len(band_xs) == len(points):
            prediction_band_trace = {
                "x": band_xs + list(reversed(band_xs)),
                "y": upper + list(reversed(lower)),
                "fill": "toself",
                "fillcolor": rgba(_TREND_LINE_COLOR, 0.06),
                "line": {"color": "rgba(0, 0, 0, 0)", "width": 0},
                "mode": "lines",
                "name": f"{pct}% prediction band",
                "showlegend": False,
                "hoverinfo": "skip",
            }
    return trace, annotation, notes, result, confidence_band_trace, prediction_band_trace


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
    weights: list[float] | None = None,
) -> tuple[
    list[dict[str, Any]],
    list[BubbleTrendLineResult],
    FigurePayload | None,
    list[BubbleTrendRefitComparison],
]:
    """Add global or per-category trend lines and return their annotations."""
    annotations: list[dict[str, Any]] = []
    results: list[BubbleTrendLineResult] = []
    comparisons: list[BubbleTrendRefitComparison] = []
    plot_trends: list[tuple[str, list[float], BubbleTrendInfluenceDiagnostics, str]] = []
    if params.trend_line == "linear":
        (
            trend_trace,
            annotation,
            trend_notes,
            result,
            confidence_band_trace,
            prediction_band_trace,
        ) = linear_trend_line(
            xs,
            ys,
            x_log=x_log,
            y_log=y_log,
            font_size=style.font_size,
            confidence_level=params.trend_line_confidence_level,
            standardized_residual_threshold=params.trend_line_standardized_residual_threshold,
            label="all",
            weights=weights,
        )
        notes.extend(trend_notes)
        if prediction_band_trace is not None:
            figure.add_trace(go.Scatter(**prediction_band_trace))
        if confidence_band_trace is not None:
            figure.add_trace(go.Scatter(**confidence_band_trace))
        if trend_trace is not None:
            figure.add_trace(go.Scatter(**trend_trace))
        if annotation is not None:
            annotations.append(annotation)
        if result is not None:
            results.append(result)
            plot_trends.append((result.label, xs, result.influence, _TREND_LINE_COLOR))
            if params.trend_line_refit_omitting_flagged:
                if result.influence.available:
                    outcome = _attempt_refit(
                        xs,
                        ys,
                        weights,
                        result.influence,
                        x_log=x_log,
                        y_log=y_log,
                        font_size=style.font_size,
                        confidence_level=params.trend_line_confidence_level,
                        standardized_residual_threshold=params.trend_line_standardized_residual_threshold,
                        label=f"{result.label} (flagged omitted)",
                        max_rounds=params.trend_line_refit_max_rounds,
                    )
                    notes.extend(outcome.notes)
                    _add_refit_to_figure(
                        figure,
                        annotations,
                        outcome,
                        color=_TREND_LINE_COLOR,
                        annotation_y=0.92,
                    )
                    if outcome.result is not None:
                        results.append(outcome.result)
                        comparisons.append(
                            BubbleTrendRefitComparison(
                                label=result.label,
                                omitted_indices=list(outcome.omitted_indices),
                                original=BubbleTrendRefitStats(
                                    slope=result.slope,
                                    intercept=result.intercept,
                                    r_squared=result.r_squared,
                                    point_count=result.point_count,
                                ),
                                refit=BubbleTrendRefitStats(
                                    slope=outcome.result.slope,
                                    intercept=outcome.result.intercept,
                                    r_squared=outcome.result.r_squared,
                                    point_count=outcome.result.point_count,
                                ),
                            )
                        )
                else:
                    notes.append("Refit not possible: influence diagnostics are unavailable.")
        else:
            if params.trend_line_refit_omitting_flagged:
                notes.append("Refit not possible: trend line is unavailable.")
    elif params.trend_line == "linear_by_category":
        if categorical_colors is None:
            notes.append("Per-category trend lines require a categorical color column.")
        else:
            for index, (category, color) in enumerate(categorical_colors.items()):
                indices = [i for i, value in enumerate(colors_categorical) if value == category]
                category_xs = [xs[i] for i in indices]
                category_ys = [ys[i] for i in indices]
                category_weights = None if weights is None else [weights[i] for i in indices]
                (
                    trend_trace,
                    annotation,
                    trend_notes,
                    result,
                    confidence_band_trace,
                    prediction_band_trace,
                ) = linear_trend_line(
                    category_xs,
                    category_ys,
                    x_log=x_log,
                    y_log=y_log,
                    font_size=style.font_size,
                    confidence_level=params.trend_line_confidence_level,
                    standardized_residual_threshold=params.trend_line_standardized_residual_threshold,
                    label=category,
                    weights=category_weights,
                )
                for trend_note in trend_notes:
                    notes.append(f"{category}: {trend_note}")
                if prediction_band_trace is not None:
                    figure.add_trace(go.Scatter(**prediction_band_trace))
                if confidence_band_trace is not None:
                    figure.add_trace(go.Scatter(**confidence_band_trace))
                if trend_trace is not None:
                    trend_trace["line"]["color"] = color
                    trend_trace["name"] = f"{category} trend line"
                    figure.add_trace(go.Scatter(**trend_trace))
                if annotation is not None:
                    annotation["font"]["color"] = color
                    annotation["y"] = 0.98 - 0.06 * index
                    annotations.append(annotation)
                if result is not None:
                    results.append(result)
                    plot_trends.append((result.label, category_xs, result.influence, color))
                    if params.trend_line_refit_omitting_flagged:
                        if result.influence.available:
                            outcome = _attempt_refit(
                                category_xs,
                                category_ys,
                                category_weights,
                                result.influence,
                                x_log=x_log,
                                y_log=y_log,
                                font_size=style.font_size,
                                confidence_level=params.trend_line_confidence_level,
                                standardized_residual_threshold=params.trend_line_standardized_residual_threshold,
                                label=f"{category} (flagged omitted)",
                                max_rounds=params.trend_line_refit_max_rounds,
                            )
                            for trend_note in outcome.notes:
                                notes.append(f"{category}: {trend_note}")
                            _add_refit_to_figure(
                                figure,
                                annotations,
                                outcome,
                                color=color,
                                annotation_y=0.98 - 0.06 * (index + 0.5),
                                trace_name=f"{category} trend line (flagged omitted)",
                            )
                            if outcome.result is not None:
                                results.append(outcome.result)
                                comparisons.append(
                                    BubbleTrendRefitComparison(
                                        label=category,
                                        omitted_indices=list(outcome.omitted_indices),
                                        original=BubbleTrendRefitStats(
                                            slope=result.slope,
                                            intercept=result.intercept,
                                            r_squared=result.r_squared,
                                            point_count=result.point_count,
                                        ),
                                        refit=BubbleTrendRefitStats(
                                            slope=outcome.result.slope,
                                            intercept=outcome.result.intercept,
                                            r_squared=outcome.result.r_squared,
                                            point_count=outcome.result.point_count,
                                        ),
                                    )
                                )
                        else:
                            notes.append(
                                f"{category}: refit not possible: influence diagnostics "
                                "are unavailable."
                            )
                else:
                    if params.trend_line_refit_omitting_flagged:
                        notes.append(f"{category}: refit not possible: trend line is unavailable.")

    influence_plot = _build_bubble_trend_influence_plot(plot_trends, x_log=x_log)
    return annotations, results, influence_plot, comparisons


def _is_flagged(point: BubbleTrendInfluencePoint) -> bool:
    """Return whether any influence diagnostic flags this point."""
    return (
        point.standardized_residual_flagged
        or point.cooks_distance_flagged
        or point.leverage_flagged
    )


def _flagged_indices(influence: BubbleTrendInfluenceDiagnostics) -> list[int]:
    """Return 1-based indices of points flagged by any influence diagnostic."""
    return [
        index
        for index, point in enumerate(influence.points, start=1)
        if _is_flagged(point)
    ]


@dataclass
class _RefitOutcome:
    """Result of attempting a trend-line refit without flagged points."""

    result: BubbleTrendLineResult | None
    notes: list[str]
    omitted_indices: list[int] = field(default_factory=list)
    trace: Any = None
    annotation: Any = None
    confidence_band: Any = None
    prediction_band: Any = None


def _add_refit_to_figure(
    figure: Any,
    annotations: list[dict[str, Any]],
    outcome: _RefitOutcome,
    *,
    color: str,
    annotation_y: float,
    trace_name: str | None = None,
) -> None:
    """Add a refit's traces and annotation to the figure."""
    if outcome.prediction_band is not None:
        figure.add_trace(go.Scatter(**outcome.prediction_band))
    if outcome.confidence_band is not None:
        figure.add_trace(go.Scatter(**outcome.confidence_band))
    if outcome.trace is not None:
        outcome.trace["line"]["color"] = color
        outcome.trace["line"]["dash"] = "dash"
        if trace_name is not None:
            outcome.trace["name"] = trace_name
        figure.add_trace(go.Scatter(**outcome.trace))
    if outcome.annotation is not None:
        outcome.annotation["font"]["color"] = color
        outcome.annotation["y"] = annotation_y
        annotations.append(outcome.annotation)


def _attempt_refit(
    xs: list[float],
    ys: list[float],
    weights: list[float] | None,
    influence: BubbleTrendInfluenceDiagnostics,
    *,
    x_log: bool,
    y_log: bool,
    font_size: float,
    confidence_level: float,
    standardized_residual_threshold: float,
    label: str,
    max_rounds: int = 1,
) -> _RefitOutcome:
    """Refit a trend line, omitting flagged points, for up to ``max_rounds`` rounds."""
    current_xs = list(xs)
    current_ys = list(ys)
    current_weights = None if weights is None else list(weights)
    current_influence = influence
    current_indices = list(range(len(xs)))  # positions in the original point list
    cumulative_omitted: list[int] = []
    rounds = 0
    last_result: BubbleTrendLineResult | None = None
    last_trace: Any = None
    last_annotation: Any = None
    last_confidence_band: Any = None
    last_prediction_band: Any = None
    last_refit_notes: list[str] = []
    while rounds < max_rounds:
        omitted_local = _flagged_indices(current_influence)
        if not omitted_local:
            break
        omitted_original = [current_indices[i - 1] + 1 for i in omitted_local]
        omitted_set = set(omitted_local)
        keep_local = [i for i in range(len(current_xs)) if (i + 1) not in omitted_set]
        if len(keep_local) < 2:
            return _RefitOutcome(
                None,
                ["Refit not possible: fewer than two points remain after omitting flagged points."],
                omitted_indices=sorted(set(cumulative_omitted + omitted_original)),
            )
        refit_xs = [current_xs[i] for i in keep_local]
        refit_ys = [current_ys[i] for i in keep_local]
        refit_weights = (
            None
            if current_weights is None
            else [current_weights[i] for i in keep_local]
        )
        (
            trace,
            annotation,
            refit_notes,
            result,
            confidence_band,
            prediction_band,
        ) = linear_trend_line(
            refit_xs,
            refit_ys,
            x_log=x_log,
            y_log=y_log,
            font_size=font_size,
            confidence_level=confidence_level,
            standardized_residual_threshold=standardized_residual_threshold,
            label=label,
            weights=refit_weights,
        )
        rounds += 1
        cumulative_omitted = sorted(set(cumulative_omitted + omitted_original))
        current_indices = [current_indices[i] for i in keep_local]
        current_xs, current_ys, current_weights = refit_xs, refit_ys, refit_weights
        last_result = result
        last_trace = trace
        last_annotation = annotation
        last_confidence_band = confidence_band
        last_prediction_band = prediction_band
        last_refit_notes = list(refit_notes)
        if result is None or not result.influence.available:
            break
        current_influence = result.influence
    if rounds == 0:
        return _RefitOutcome(
            None,
            ["No points are flagged; refit omitted."],
            omitted_indices=[],
        )
    notes = list(last_refit_notes)
    if last_result is not None:
        omitted_text = ", ".join(str(i) for i in cumulative_omitted)
        notes.append(f"Refit omitting flagged points {omitted_text}.")
        if rounds > 1:
            notes.append(f"Refit completed in {rounds} round(s).")
        # Warn if the cap stopped the process while flags remain.
        if rounds >= max_rounds and last_result.influence.available:
            remaining_flags = _flagged_indices(last_result.influence)
            if remaining_flags:
                notes.append(
                    f"Refit stopped after reaching the round cap of {max_rounds}."
                )
    else:
        notes.append("Refit could not be computed for the remaining points.")
    return _RefitOutcome(
        result=last_result,
        notes=notes,
        omitted_indices=cumulative_omitted,
        trace=last_trace,
        annotation=last_annotation,
        confidence_band=last_confidence_band,
        prediction_band=last_prediction_band,
    )


def _optional_text(value: float | None) -> str:
    """Format an optional diagnostic value for hover text."""
    return "—" if value is None else str(value)


def _build_bubble_trend_influence_plot(
    plot_trends: list[tuple[str, list[float], BubbleTrendInfluenceDiagnostics, str]],
    *,
    x_log: bool = False,
) -> FigurePayload | None:
    """Build a three-row influence diagnostic plot for fitted bubble trend lines."""
    available = [
        trend for trend in plot_trends if trend[2].available and trend[2].points
    ]
    if not available:
        return None
    all_xs = [x for trend in available for x in trend[1]]
    if not all_xs:
        return None

    figure = make_subplots(
        rows=3,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.10,
        subplot_titles=("Standardized residual", "Cook's distance", "Leverage"),
    )
    legend_names: set[str] = set()
    for label, trend_xs, influence, color in available:
        std_points = [
            (x, point)
            for x, point in zip(trend_xs, influence.points, strict=True)
            if point.standardized_residual is not None
        ]
        if std_points:
            std_xs = [x for x, _ in std_points]
            std_ys = [point.standardized_residual for _, point in std_points]
            std_colors = [
                _FLAGGED_INFLUENCE_COLOR if point.standardized_residual_flagged else color
                for _, point in std_points
            ]
            std_symbols = [
                "x" if point.standardized_residual_flagged else "circle"
                for _, point in std_points
            ]
            std_hover = [
                (
                    f"{label}<br>X: {x}<br>Standardized residual: {point.standardized_residual}<br>"
                    f"Leverage: {point.leverage}<br>"
                    f"Cook's distance: {_optional_text(point.cooks_distance)}<br>"
                    f"Flagged: {'yes' if _is_flagged(point) else 'no'}"
                    "<extra></extra>"
                )
                for x, point in std_points
            ]
            figure.add_trace(
                go.Scatter(
                    x=std_xs,
                    y=std_ys,
                    mode="markers",
                    name=label,
                    marker={"color": std_colors, "size": 6, "symbol": std_symbols},
                    showlegend=label not in legend_names,
                    hovertext=std_hover,
                    hoverinfo="text",
                ),
                row=1,
                col=1,
            )
            legend_names.add(label)
        cook_points = [
            (x, point)
            for x, point in zip(trend_xs, influence.points, strict=True)
            if point.cooks_distance is not None
        ]
        if cook_points:
            cook_xs = [x for x, _ in cook_points]
            cook_ys = [point.cooks_distance for _, point in cook_points]
            cook_colors = [
                _FLAGGED_INFLUENCE_COLOR if point.cooks_distance_flagged else color
                for _, point in cook_points
            ]
            cook_symbols = [
                "x" if point.cooks_distance_flagged else "circle"
                for _, point in cook_points
            ]
            cook_hover = [
                (
                    f"{label}<br>X: {x}<br>Cook's distance: {point.cooks_distance}<br>"
                    f"Standardized residual: {_optional_text(point.standardized_residual)}<br>"
                    f"Leverage: {point.leverage}<br>"
                    f"Flagged: {'yes' if _is_flagged(point) else 'no'}"
                    "<extra></extra>"
                )
                for x, point in cook_points
            ]
            figure.add_trace(
                go.Scatter(
                    x=cook_xs,
                    y=cook_ys,
                    mode="markers",
                    name=label,
                    marker={"color": cook_colors, "size": 6, "symbol": cook_symbols},
                    showlegend=False,
                    hovertext=cook_hover,
                    hoverinfo="text",
                ),
                row=2,
                col=1,
            )
        leverage_points = [
            (x, point)
            for x, point in zip(trend_xs, influence.points, strict=True)
        ]
        if leverage_points:
            leverage_xs = [x for x, _ in leverage_points]
            leverage_ys = [point.leverage for _, point in leverage_points]
            leverage_colors = [
                _FLAGGED_INFLUENCE_COLOR if point.leverage_flagged else color
                for _, point in leverage_points
            ]
            leverage_symbols = [
                "x" if point.leverage_flagged else "circle"
                for _, point in leverage_points
            ]
            leverage_hover = [
                (
                    f"{label}<br>X: {x}<br>Leverage: {point.leverage}<br>"
                    f"Standardized residual: {_optional_text(point.standardized_residual)}<br>"
                    f"Cook's distance: {_optional_text(point.cooks_distance)}<br>"
                    f"Flagged: {'yes' if _is_flagged(point) else 'no'}"
                    "<extra></extra>"
                )
                for x, point in leverage_points
            ]
            figure.add_trace(
                go.Scatter(
                    x=leverage_xs,
                    y=leverage_ys,
                    mode="markers",
                    name=label,
                    marker={"color": leverage_colors, "size": 6, "symbol": leverage_symbols},
                    showlegend=False,
                    hovertext=leverage_hover,
                    hoverinfo="text",
                ),
                row=3,
                col=1,
            )

    figure.add_trace(
        go.Scatter(
            x=[None],
            y=[None],
            mode="markers",
            name="Flagged",
            marker={"color": _FLAGGED_INFLUENCE_COLOR, "size": 6, "symbol": "x"},
            showlegend=True,
        ),
        row=1,
        col=1,
    )

    std_threshold: float | None = None
    for _label, _trend_xs, influence, _color in available:
        if influence.standardized_residual_threshold is not None:
            std_threshold = influence.standardized_residual_threshold
            break
    if std_threshold is not None:
        figure.add_hline(
            y=std_threshold, row=1, col=1, line_dash="dash", line_color="#b23a48", line_width=1.0
        )
        figure.add_hline(
            y=-std_threshold, row=1, col=1, line_dash="dash", line_color="#b23a48", line_width=1.0
        )
    figure.add_hline(y=0.0, row=1, col=1, line_dash="dash", line_color="#6b7280", line_width=1.0)

    seen_thresholds: set[float] = set()
    for _label, _trend_xs, influence, color in available:
        threshold = influence.cooks_distance_threshold
        if threshold is not None and threshold not in seen_thresholds:
            seen_thresholds.add(threshold)
            figure.add_hline(
                y=threshold,
                row=2,
                col=1,
                line_dash="dash",
                line_color=color,
                line_width=1.0,
            )

    seen_leverage_thresholds: set[float] = set()
    for _label, _trend_xs, influence, color in available:
        threshold = influence.leverage_threshold
        if threshold is not None and threshold not in seen_leverage_thresholds:
            seen_leverage_thresholds.add(threshold)
            figure.add_hline(
                y=threshold,
                row=3,
                col=1,
                line_dash="dash",
                line_color=color,
                line_width=1.0,
            )

    xaxis_kwargs: dict[str, Any] = {"title_text": "X"}
    if x_log:
        xaxis_kwargs["type"] = "log"
    figure.update_xaxes(**xaxis_kwargs)
    figure.update_yaxes(title_text="Standardized residual", row=1, col=1)
    figure.update_yaxes(title_text="Cook's distance", row=2, col=1)
    figure.update_yaxes(title_text="Leverage", row=3, col=1)

    layout = style_layout(
        GraphStyle(),
        showlegend=len(available) > 1,
        margin={"l": 70, "r": 30, "t": 60, "b": 60},
    )
    layout["title"] = {"text": "Influence diagnostics", "x": 0.5}
    layout["height"] = 720
    return serialize_figure(figure, layout)
