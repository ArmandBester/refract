"""Plain-language summaries for Poisson regression."""

from __future__ import annotations

import math

from app.stats.poisson_regression_models import PoissonRegressionResult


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


def build_poisson_summary(result: PoissonRegressionResult) -> str:
    if not result.available:
        return f"Poisson regression is not available: {result.note}"
    alpha = result.params.alpha
    parts = [
        f"Poisson regression was fit to {result.n_rows_used} complete row(s) with "
        f"an outcome total of {result.total_count:g} and "
        f"{len(result.predictors)} predictor column(s).",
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
    if result.zero_count > 0:
        parts.append(f"{result.zero_count} row(s) have an outcome of zero.")
    return " ".join(parts)


__all__ = ["build_poisson_summary"]
