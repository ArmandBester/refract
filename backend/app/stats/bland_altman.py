"""Bland-Altman agreement analysis for XY tables.

The table has exactly one X column (reference measurement) and one Y column
(comparison measurement). Each complete row gives the mean ``(X + Y) / 2`` and
the difference ``Y - X``. Bias is the mean difference. Limits of agreement are
``bias +/- z * SD`` with the normal quantile ``z`` at ``confidence_level``.
The bias confidence interval and test of zero bias use Student's t with
``n - 1`` degrees of freedom (matches base R ``t.test`` on the differences).
Limit confidence intervals use the Bland & Altman (1999) standard error
``sqrt(SD^2 / n + z^2 * SD^2 / (2 (n - 1)))`` with a t quantile multiplier.
The proportional bias check is the ordinary least-squares regression of the
differences on the pair means (matches base R ``lm(d ~ m)``, ``summary``, and
``confint`` for the slope).
"""

from __future__ import annotations

import math

import numpy as np
from scipy import stats

from app.stats.bland_altman_models import (
    BlandAltmanColumn,
    BlandAltmanInput,
    BlandAltmanInputError,
    BlandAltmanParams,
    BlandAltmanPoint,
    BlandAltmanResult,
)
from app.stats.column_data import cell_at, classify_cell, power_of_two_scale
from app.stats.common import AssumptionCheck


def _extract_pairs(
    rows: list[list[str | None]], x_index: int, y_index: int
) -> tuple[list[tuple[int, float, float]], int, int]:
    pairs: list[tuple[int, float, float]] = []
    missing = 0
    non_numeric = 0
    for row_index, row in enumerate(rows):
        x_kind, x_value = classify_cell(cell_at(row, x_index))
        y_kind, y_value = classify_cell(cell_at(row, y_index))
        if x_kind == "value" and y_kind == "value" and x_value is not None and y_value is not None:
            pairs.append((row_index, x_value, y_value))
        elif x_kind == "non_numeric" or y_kind == "non_numeric":
            non_numeric += 1
        else:
            missing += 1
    return pairs, missing, non_numeric


def _build_checks(result: BlandAltmanResult, proportional_reason: str) -> list[AssumptionCheck]:
    checks: list[AssumptionCheck] = []
    if result.non_numeric_pairs > 0:
        checks.append(
            AssumptionCheck(
                name="Numeric data",
                status="warning",
                detail=(
                    f"{result.non_numeric_pairs} non-numeric or non-finite pair(s) were ignored."
                ),
            )
        )
    else:
        checks.append(
            AssumptionCheck(
                name="Numeric data",
                status="passed",
                detail="Every non-empty paired cell is numeric and finite.",
            )
        )
    if result.available:
        checks.append(
            AssumptionCheck(
                name="Complete pairs",
                status="passed",
                detail=f"The analysis used {result.n_pairs} complete pair(s).",
            )
        )
    elif result.n_pairs < 2:
        checks.append(
            AssumptionCheck(
                name="Complete pairs",
                status="warning",
                detail="At least two complete numeric pairs are required.",
            )
        )
    else:
        checks.append(
            AssumptionCheck(
                name="Complete pairs",
                status="warning",
                detail="The values are too large to compute finite Bland-Altman statistics.",
            )
        )
    if result.proportional_available:
        if result.proportional_p_value is not None and result.proportional_t is not None:
            if result.proportional_p_value <= result.params.alpha:
                checks.append(
                    AssumptionCheck(
                        name="Proportional bias",
                        status="warning",
                        detail=(
                            "The regression slope of differences on pair means differs from "
                            f"zero at alpha = {result.params.alpha} "
                            f"(p = {result.proportional_p_value:.4g})."
                        ),
                    )
                )
            else:
                checks.append(
                    AssumptionCheck(
                        name="Proportional bias",
                        status="passed",
                        detail=(
                            "No evidence that the regression slope of differences on pair "
                            f"means differs from zero at alpha = {result.params.alpha} "
                            f"(p = {result.proportional_p_value:.4g})."
                        ),
                    )
                )
        else:
            checks.append(
                AssumptionCheck(
                    name="Proportional bias",
                    status="not_applicable",
                    detail="The regression residuals are zero, so the slope test is not available.",
                )
            )
    else:
        checks.append(
            AssumptionCheck(
                name="Proportional bias",
                status="not_applicable",
                detail=proportional_reason,
            )
        )
    checks.append(
        AssumptionCheck(
            name="Independent pairs",
            status="not_applicable",
            detail="Pairs must be independent observations; this cannot be verified automatically.",
        )
    )
    return checks


def _build_summary(result: BlandAltmanResult) -> str:
    x_title = result.x_column_title
    y_title = result.y_column_title
    if not result.available:
        reason = result.notes[-1] if result.notes else "Not enough data."
        return f"Bland-Altman analysis is not available for {y_title} vs {x_title}: {reason}"
    percent = f"{result.params.confidence_level * 100:.4g}%"
    parts = [
        f"Bland-Altman analysis compared {y_title} with {x_title} "
        f"(difference = Y - X, n = {result.n_pairs}).",
        f"Bias = {result.bias:.4g} (SD of differences = {result.sd_differences:.4g}).",
        f"{percent} confidence interval for bias {result.bias_ci_lower:.4g} "
        f"to {result.bias_ci_upper:.4g}.",
    ]
    if result.bias_p_value is not None and result.bias_t is not None:
        decision = (
            "statistically different from zero"
            if result.bias_p_value <= result.params.alpha
            else "not statistically different from zero"
        )
        parts.append(
            f"The bias is {decision} at alpha = {result.params.alpha} "
            f"(t = {result.bias_t:.4g}, df = {result.bias_df}, "
            f"p = {result.bias_p_value:.4g})."
        )
    else:
        parts.append("The test of zero bias is not available for these pairs.")
    parts.append(f"{percent} limits of agreement {result.lower_loa:.4g} to {result.upper_loa:.4g}.")
    if result.proportional_available and result.proportional_slope is not None:
        slope_text = (
            "Proportional bias check: slope of differences on pair means = "
            f"{result.proportional_slope:.4g}"
        )
        if (
            result.proportional_slope_standard_error is not None
            and result.proportional_slope_ci_lower is not None
            and result.proportional_slope_ci_upper is not None
        ):
            slope_text += (
                f" (SE {result.proportional_slope_standard_error:.4g}, "
                f"{percent} CI {result.proportional_slope_ci_lower:.4g} to "
                f"{result.proportional_slope_ci_upper:.4g})"
            )
        if result.proportional_p_value is not None and result.proportional_t is not None:
            decision = (
                "statistically different from zero"
                if result.proportional_p_value <= result.params.alpha
                else "not statistically different from zero"
            )
            slope_text += (
                f"; the slope is {decision} at alpha = {result.params.alpha} "
                f"(t = {result.proportional_t:.4g}, df = {result.proportional_df}, "
                f"p = {result.proportional_p_value:.4g})."
            )
        else:
            slope_text += "; the slope test is not available."
        parts.append(slope_text)
    if result.notes:
        parts.append(" ".join(result.notes))
    return " ".join(parts)


def compute_bland_altman(
    data: BlandAltmanInput,
    params: BlandAltmanParams,
) -> BlandAltmanResult:
    """Compute bias, limits of agreement, and the zero-bias test on an XY table."""
    if data.kind != "xy":
        raise BlandAltmanInputError("Bland-Altman analysis is supported for XY tables.")
    if not data.columns:
        raise BlandAltmanInputError("The table has no columns.")
    if any(column.role not in {"x", "y"} for column in data.columns):
        raise BlandAltmanInputError("XY tables only allow x and y columns.")

    x_indices = [i for i, column in enumerate(data.columns) if column.role == "x"]
    y_indices = [i for i, column in enumerate(data.columns) if column.role == "y"]
    if len(x_indices) != 1:
        raise BlandAltmanInputError(
            f"Bland-Altman analysis requires exactly one X column; this table has {len(x_indices)}."
        )
    if len(y_indices) != 1:
        raise BlandAltmanInputError(
            f"Bland-Altman analysis requires exactly one Y column; this table has {len(y_indices)}."
        )

    x_index = x_indices[0]
    y_index = y_indices[0]
    x_title = data.columns[x_index].title
    y_title = data.columns[y_index].title
    pairs, missing_pairs, non_numeric_pairs = _extract_pairs(data.rows, x_index, y_index)
    n = len(pairs)
    notes: list[str] = []
    if non_numeric_pairs > 0:
        notes.append(f"{non_numeric_pairs} non-numeric or non-finite pair(s) were ignored.")

    bias: float | None = None
    sd: float | None = None
    se: float | None = None
    ci_lower: float | None = None
    ci_upper: float | None = None
    t_statistic: float | None = None
    p_value: float | None = None
    lower_loa: float | None = None
    upper_loa: float | None = None
    lower_loa_ci_lower: float | None = None
    lower_loa_ci_upper: float | None = None
    upper_loa_ci_lower: float | None = None
    upper_loa_ci_upper: float | None = None
    df: int | None = None
    proportional_available = False
    proportional_slope: float | None = None
    proportional_intercept: float | None = None
    proportional_slope_standard_error: float | None = None
    proportional_slope_ci_lower: float | None = None
    proportional_slope_ci_upper: float | None = None
    proportional_t: float | None = None
    proportional_df: int | None = None
    proportional_p_value: float | None = None
    proportional_reason = "The proportional bias test needs at least three complete pairs."
    points: list[BlandAltmanPoint] = []
    available = n >= 2

    if available:
        max_absolute = max(max(abs(x), abs(y)) for _row_index, x, y in pairs)
        scale = float(power_of_two_scale(max_absolute))
        xs = np.asarray([x / scale for _row_index, x, _y in pairs], dtype=float)
        ys = np.asarray([y / scale for _row_index, _x, y in pairs], dtype=float)
        differences = ys - xs
        means = (xs + ys) / 2.0
        bias_scaled = float(differences.mean())
        sd_scaled = float(differences.std(ddof=1))
        df = n - 1
        z = float(stats.norm.ppf(1.0 - (1.0 - params.confidence_level) / 2.0))
        t_critical = float(stats.t.ppf(1.0 - (1.0 - params.confidence_level) / 2.0, df))
        se_scaled = sd_scaled / math.sqrt(n)
        limit_se_scaled = math.sqrt(sd_scaled**2 / n + z**2 * sd_scaled**2 / (2.0 * (n - 1)))
        lower_scaled = bias_scaled - z * sd_scaled
        upper_scaled = bias_scaled + z * sd_scaled

        bias = bias_scaled * scale
        sd = sd_scaled * scale
        se = se_scaled * scale
        ci_lower = (bias_scaled - t_critical * se_scaled) * scale
        ci_upper = (bias_scaled + t_critical * se_scaled) * scale
        lower_loa = lower_scaled * scale
        upper_loa = upper_scaled * scale
        lower_loa_ci_lower = (lower_scaled - t_critical * limit_se_scaled) * scale
        lower_loa_ci_upper = (lower_scaled + t_critical * limit_se_scaled) * scale
        upper_loa_ci_lower = (upper_scaled - t_critical * limit_se_scaled) * scale
        upper_loa_ci_upper = (upper_scaled + t_critical * limit_se_scaled) * scale
        if sd_scaled > 0.0:
            t_statistic = bias_scaled / se_scaled
            p_value = min(1.0, float(2.0 * stats.t.sf(abs(t_statistic), df)))
        else:
            notes.append(
                "The standard deviation of the differences is zero, "
                "so the bias test is not available."
            )
        points = [
            BlandAltmanPoint(
                row_index=row_index,
                mean=float(mean) * scale,
                difference=float(difference) * scale,
            )
            for (row_index, _x, _y), mean, difference in zip(pairs, means, differences, strict=True)
        ]

        rescaled = [
            bias,
            sd,
            se,
            ci_lower,
            ci_upper,
            lower_loa,
            upper_loa,
            lower_loa_ci_lower,
            lower_loa_ci_upper,
            upper_loa_ci_lower,
            upper_loa_ci_upper,
            *(point.mean for point in points),
            *(point.difference for point in points),
        ]
        if any(value is not None and not math.isfinite(value) for value in rescaled):
            available = False
            bias = sd = se = ci_lower = ci_upper = t_statistic = p_value = None
            lower_loa = upper_loa = None
            lower_loa_ci_lower = lower_loa_ci_upper = None
            upper_loa_ci_lower = upper_loa_ci_upper = None
            df = None
            points = []
            notes.append("The values are too large to compute finite Bland-Altman statistics.")
            if n >= 3:
                proportional_reason = (
                    "The proportional bias test is not available because the "
                    "Bland-Altman statistics are too large."
                )
        if available:
            if n < 3:
                notes.append(proportional_reason)
            else:
                mean_of_means = float(means.mean())
                centered_means = means - mean_of_means
                sum_squares_means = float(np.sum(centered_means * centered_means))
                if sum_squares_means <= 0.0:
                    proportional_reason = (
                        "The pair means have zero variance, so the proportional bias test "
                        "is not available."
                    )
                    notes.append(proportional_reason)
                else:
                    centered_differences = differences - bias_scaled
                    covariance = float(np.sum(centered_means * centered_differences))
                    slope_scaled = covariance / sum_squares_means
                    intercept_scaled = bias_scaled - slope_scaled * mean_of_means
                    prop_df = n - 2
                    residuals = differences - (intercept_scaled + slope_scaled * means)
                    residual_ss = float(np.sum(residuals * residuals))
                    slope_se_scaled = math.sqrt(residual_ss / prop_df) / math.sqrt(
                        sum_squares_means
                    )
                    prop_t_critical = float(
                        stats.t.ppf(1.0 - (1.0 - params.confidence_level) / 2.0, prop_df)
                    )
                    slope_ci_lower_scaled = slope_scaled - prop_t_critical * slope_se_scaled
                    slope_ci_upper_scaled = slope_scaled + prop_t_critical * slope_se_scaled
                    slope_t: float | None = None
                    slope_p: float | None = None
                    if slope_se_scaled > 0.0:
                        slope_t = slope_scaled / slope_se_scaled
                        slope_p = min(1.0, float(2.0 * stats.t.sf(abs(slope_t), prop_df)))
                    else:
                        proportional_reason = (
                            "The regression residuals are zero, so the slope test is not available."
                        )
                        notes.append(proportional_reason)
                    intercept_rescaled = intercept_scaled * scale
                    proportional_values = [
                        slope_scaled,
                        intercept_rescaled,
                        slope_se_scaled,
                        slope_ci_lower_scaled,
                        slope_ci_upper_scaled,
                        slope_t,
                        slope_p,
                    ]
                    if any(
                        value is not None and not math.isfinite(value)
                        for value in proportional_values
                    ):
                        proportional_reason = (
                            "The proportional bias estimate is too large to compute finite values."
                        )
                        notes.append(proportional_reason)
                    else:
                        proportional_available = True
                        proportional_slope = slope_scaled
                        proportional_intercept = intercept_rescaled
                        proportional_slope_standard_error = slope_se_scaled
                        proportional_slope_ci_lower = slope_ci_lower_scaled
                        proportional_slope_ci_upper = slope_ci_upper_scaled
                        proportional_t = slope_t
                        proportional_df = prop_df
                        proportional_p_value = slope_p
    else:
        notes.append("At least two complete numeric pairs are required.")

    result = BlandAltmanResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        x_column_index=x_index,
        x_column_title=x_title,
        y_column_index=y_index,
        y_column_title=y_title,
        n_pairs=n,
        missing_pairs=missing_pairs,
        non_numeric_pairs=non_numeric_pairs,
        available=available,
        bias=bias,
        sd_differences=sd,
        bias_standard_error=se,
        bias_ci_lower=ci_lower,
        bias_ci_upper=ci_upper,
        bias_t=t_statistic,
        bias_df=df,
        bias_p_value=p_value,
        lower_loa=lower_loa,
        upper_loa=upper_loa,
        lower_loa_ci_lower=lower_loa_ci_lower,
        lower_loa_ci_upper=lower_loa_ci_upper,
        upper_loa_ci_lower=upper_loa_ci_lower,
        upper_loa_ci_upper=upper_loa_ci_upper,
        proportional_available=proportional_available,
        proportional_slope=proportional_slope,
        proportional_intercept=proportional_intercept,
        proportional_slope_standard_error=proportional_slope_standard_error,
        proportional_slope_ci_lower=proportional_slope_ci_lower,
        proportional_slope_ci_upper=proportional_slope_ci_upper,
        proportional_t=proportional_t,
        proportional_df=proportional_df,
        proportional_p_value=proportional_p_value,
        points=points,
        notes=notes,
        checks=[],
        summary="",
    )
    result.checks = _build_checks(result, proportional_reason)
    result.summary = _build_summary(result)
    return result


__all__ = [
    "BlandAltmanColumn",
    "BlandAltmanInput",
    "BlandAltmanInputError",
    "BlandAltmanParams",
    "BlandAltmanPoint",
    "BlandAltmanResult",
    "compute_bland_altman",
]
