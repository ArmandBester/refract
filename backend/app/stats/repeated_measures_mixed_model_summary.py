"""Plain-language summary for the random-intercept mixed model."""

from __future__ import annotations

from app.stats.repeated_measures_mixed_model_models import RepeatedMeasuresMixedModelResult


def summarize_repeated_measures_mixed_model(result: RepeatedMeasuresMixedModelResult) -> str:
    if not result.likelihood_ratio.available or result.likelihood_ratio.p_value is None:
        return (
            "The random-intercept mixed model could not be fit for these data; "
            "no condition effect test is reported."
        )
    p_value = result.likelihood_ratio.p_value
    alpha = result.params.alpha
    decision = "statistically significant" if p_value <= alpha else "not statistically significant"
    return (
        f"A random-intercept mixed model was fit to {result.rows.observations} observed "
        f"cell(s) from {result.rows.subjects} subject(s) and {result.rows.conditions} "
        f"conditions. The likelihood-ratio test for the condition effect is "
        f"{decision} (chi-square = {result.likelihood_ratio.statistic:.4g}, "
        f"df = {result.likelihood_ratio.df}, p = {p_value:.4g})."
    )
