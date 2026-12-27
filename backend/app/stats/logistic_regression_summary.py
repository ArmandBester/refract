"""Plain-language summaries for logistic regression."""

from __future__ import annotations

import math

from app.stats.logistic_regression_models import LogisticRegressionResult


def _format_statistic(value: float | None) -> str:
    if value is None or not math.isfinite(value):
        return "not available"
    if value == 0.0:
        return "0"
    if abs(value) < 0.0001:
        return f"{value:.3e}"
    return f"{value:.6g}"


def _format_p_value(value: float | None) -> str:
    if value is None or not math.isfinite(value):
        return "not available"
    if value < 0.0001:
        return f"{value:.3e}"
    return f"{value:.4f}"


def build_logistic_summary(result: LogisticRegressionResult) -> str:
    if not result.available:
        return f"Logistic regression is not available: {result.note}"
    assert result.outcome is not None
    alpha = result.params.alpha
    parts = [
        f"Logistic regression was fit to {result.n_rows_used} complete row(s) "
        f"({result.n_events} event(s) and {result.n_non_events} non-event(s)) with "
        f"{len(result.predictors)} predictor column(s).",
        f"The outcome '{result.outcome.column}' uses '{result.outcome.reference_level}' as "
        f"the reference level and '{result.outcome.event_level}' as the event.",
    ]
    categorical = [
        predictor for predictor in result.predictors if predictor.coding == "categorical"
    ]
    if categorical:
        parts.append(
            "Categorical predictor reference levels: "
            + ", ".join(
                f"{predictor.column} = {predictor.reference_level}" for predictor in categorical
            )
            + "."
        )
    overall = result.overall
    if overall.statistic is not None and overall.p_value is not None:
        decision = (
            "statistically significant"
            if overall.p_value <= alpha
            else "not statistically significant"
        )
        parts.append(
            f"The overall likelihood-ratio test is {decision} at alpha = {alpha} "
            f"(chi-square = {_format_statistic(overall.statistic)}, df = {overall.df}, "
            f"p = {_format_p_value(overall.p_value)})."
        )
    parts.append(
        f"McFadden R squared = {_format_statistic(result.mcfadden_r2)}, "
        f"AIC = {_format_statistic(result.aic)}."
    )
    if result.n_rows_excluded > 0:
        parts.append(f"{result.n_rows_excluded} row(s) with missing values were excluded listwise.")
    return " ".join(parts)


__all__ = ["build_logistic_summary"]
