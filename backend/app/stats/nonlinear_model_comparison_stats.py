"""AICc and nested extra sum-of-squares F test for model comparison."""

from __future__ import annotations

import math

from scipy import stats

from app.stats.nonlinear_model_comparison_models import (
    NestedRelation,
    NonlinearAiccComparison,
    NonlinearNestedFResult,
    PreferredModel,
)


def information_criteria(
    n: int,
    weighted_rss: float,
    sum_log_weights: float,
    fitted_parameter_count: int,
) -> tuple[float | None, float | None, str | None]:
    """Return AIC, AICc, and an AICc note matching base R's nls convention.

    R counts the residual variance as one parameter, so K = fitted parameters + 1.
    The log-likelihood uses weighted residuals and the sum of log weights.
    """
    if (
        n <= 0
        or not math.isfinite(weighted_rss)
        or weighted_rss <= 0.0
        or not math.isfinite(sum_log_weights)
    ):
        return (
            None,
            None,
            "AIC and AICc are not available because the residual sum of squares "
            "is zero or not finite.",
        )
    k = fitted_parameter_count + 1
    aic = (
        n
        * (
            math.log(2.0 * math.pi)
            + 1.0
            - math.log(n)
            - sum_log_weights / n
            + math.log(weighted_rss)
        )
        + 2.0 * k
    )
    if not math.isfinite(aic):
        return None, None, "AIC and AICc could not be computed for these data."
    if n <= k + 1:
        return (
            aic,
            None,
            f"AICc is not available because n ({n}) must be greater than "
            f"K + 1 ({k + 1}); n > K + 1 is required.",
        )
    aicc = aic + 2.0 * k * (k + 1.0) / (n - k - 1.0)
    if not math.isfinite(aicc):
        return aic, None, "AICc could not be computed for these data."
    return aic, aicc, None


def compare_aicc(aicc_a: float | None, aicc_b: float | None) -> NonlinearAiccComparison:
    """Compare two AICc values with delta AICc, Akaike weights, and preference."""
    if aicc_a is None and aicc_b is None:
        return NonlinearAiccComparison(
            available=False,
            note="AICc comparison is not available for either model.",
        )
    if aicc_a is None:
        return NonlinearAiccComparison(
            available=False,
            note="AICc comparison is not available for model A.",
        )
    if aicc_b is None:
        return NonlinearAiccComparison(
            available=False,
            note="AICc comparison is not available for model B.",
        )
    if not (math.isfinite(aicc_a) and math.isfinite(aicc_b)):
        return NonlinearAiccComparison(
            available=False,
            note="AICc comparison is not available because AICc is not finite.",
        )
    minimum = min(aicc_a, aicc_b)
    delta_a = aicc_a - minimum
    delta_b = aicc_b - minimum
    weight_raw_a = math.exp(-0.5 * delta_a)
    weight_raw_b = math.exp(-0.5 * delta_b)
    total = weight_raw_a + weight_raw_b
    if total <= 0.0 or not math.isfinite(total):
        return NonlinearAiccComparison(
            available=False,
            note="AICc comparison could not be computed for these data.",
        )
    preferred: PreferredModel
    if aicc_a < aicc_b:
        preferred = "a"
    elif aicc_b < aicc_a:
        preferred = "b"
    else:
        preferred = "tie"
    return NonlinearAiccComparison(
        available=True,
        delta_aicc_a=delta_a,
        delta_aicc_b=delta_b,
        akaike_weight_a=weight_raw_a / total,
        akaike_weight_b=weight_raw_b / total,
        preferred=preferred,
    )


def nested_f_test(
    relation: NestedRelation,
    *,
    available_a: bool,
    available_b: bool,
    n_a: int,
    n_b: int,
    fitted_a: int,
    fitted_b: int,
    rss_a: float | None,
    rss_b: float | None,
) -> NonlinearNestedFResult:
    """Return the extra sum-of-squares F test for an explicitly nested pair."""
    if relation == "none":
        return NonlinearNestedFResult(
            available=False,
            note="No nested F test was requested (nested = none).",
        )
    if not (available_a and available_b):
        return NonlinearNestedFResult(
            available=False,
            note="The extra sum-of-squares F test is not available because one "
            "or both models could not be fitted.",
        )
    if n_a != n_b:
        return NonlinearNestedFResult(
            available=False,
            note="The extra sum-of-squares F test requires both models to use "
            "the same number of observations.",
        )
    if rss_a is None or rss_b is None or not (math.isfinite(rss_a) and math.isfinite(rss_b)):
        return NonlinearNestedFResult(
            available=False,
            note="The extra sum-of-squares F test is not available because RSS is not finite.",
        )
    if relation == "a_in_b":
        fitted_reduced = fitted_a
        fitted_full = fitted_b
        rss_reduced = rss_a
        rss_full = rss_b
    else:
        fitted_reduced = fitted_b
        fitted_full = fitted_a
        rss_reduced = rss_b
        rss_full = rss_a
    df_numerator = fitted_full - fitted_reduced
    df_denominator = n_a - fitted_full
    if df_numerator <= 0 or df_denominator <= 0:
        return NonlinearNestedFResult(
            available=False,
            note="The extra sum-of-squares F test requires positive numerator "
            "and denominator degrees of freedom.",
        )
    if rss_full <= 0.0:
        return NonlinearNestedFResult(
            available=False,
            note="The extra sum-of-squares F test is not available because the "
            "full model has zero residual sum of squares.",
        )
    if rss_reduced < rss_full:
        return NonlinearNestedFResult(
            available=False,
            note="The reduced model has a smaller residual sum of squares than "
            "the full model; the extra sum-of-squares F test is not meaningful.",
        )
    f_value = ((rss_reduced - rss_full) / df_numerator) / (rss_full / df_denominator)
    if not math.isfinite(f_value) or f_value < 0.0:
        return NonlinearNestedFResult(
            available=False,
            note="The extra sum-of-squares F statistic is not finite.",
        )
    p_value = float(stats.f.sf(f_value, df_numerator, df_denominator))
    if not math.isfinite(p_value):
        return NonlinearNestedFResult(
            available=False,
            note="The extra sum-of-squares F p-value is not finite.",
        )
    return NonlinearNestedFResult(
        available=True,
        f=f_value,
        df_numerator=df_numerator,
        df_denominator=df_denominator,
        p_value=min(1.0, max(0.0, p_value)),
    )


__all__ = ["compare_aicc", "information_criteria", "nested_f_test"]
