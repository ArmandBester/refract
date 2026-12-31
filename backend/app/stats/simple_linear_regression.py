"""Pure computation for simple linear regression and correlation."""

from __future__ import annotations

import math

import numpy as np
from scipy import stats

from app.stats.column_data import cell_at, classify_cell
from app.stats.common import ResidualPoint, shapiro_wilk, sign_runs_test
from app.stats.simple_linear_regression_checks import build_checks
from app.stats.simple_linear_regression_fit import (
    LinearFit,
    fit_linear,
    prediction_intervals,
)
from app.stats.simple_linear_regression_influence import (
    compute_influence_diagnostics,
)
from app.stats.simple_linear_regression_models import (
    CorrelationResult,
    InfluenceDiagnostics,
    LackOfFitResult,
    PredictionResult,
    RegressionResult,
    ResidualDiagnostics,
    SimpleLinearRegressionInput,
    SimpleLinearRegressionInputError,
    SimpleLinearRegressionParams,
    SimpleLinearRegressionResult,
    SimpleLinearRegressionYResult,
)


def _fit_slr_regression(
    xs: np.ndarray,
    ys: np.ndarray,
    confidence: float,
) -> tuple[RegressionResult, LinearFit | None, InfluenceDiagnostics, str | None]:
    """Fit simple linear regression and influence diagnostics for given arrays."""
    n = len(xs)
    t_crit_cache: dict[int, float] = {}

    def t_crit(df: int) -> float:
        if df not in t_crit_cache:
            t_crit_cache[df] = float(stats.t.ppf((1.0 + confidence) / 2.0, df))
        return t_crit_cache[df]

    reg_available = False
    slope = None
    intercept = None
    slope_se = None
    intercept_se = None
    slope_t = None
    slope_p = None
    intercept_t = None
    intercept_p = None
    slope_lo = None
    slope_hi = None
    intercept_lo = None
    intercept_hi = None
    r_squared = None
    adj_r_squared = None
    residual_se = None
    f_stat = None
    f_p = None
    rdf = None
    reg_note = None
    fit: LinearFit | None = None
    if n >= 3 and float(xs.min()) < float(xs.max()):
        fit = fit_linear(xs, ys)
        slope = fit.slope
        intercept = fit.intercept
        rdf = fit.df
        residual_var = fit.residual_var
        residual_se = fit.residual_se
        slope_se = math.sqrt(residual_var / fit.sxx)
        intercept_se = math.sqrt(residual_var * (1.0 / n + fit.x_mean * fit.x_mean / fit.sxx))
        if slope_se > 0:
            slope_t = slope / slope_se
            slope_p = float(2.0 * stats.t.sf(abs(slope_t), rdf))
        if intercept_se > 0:
            intercept_t = intercept / intercept_se
            intercept_p = float(2.0 * stats.t.sf(abs(intercept_t), rdf))
        tc = t_crit(rdf)
        slope_lo = slope - tc * slope_se
        slope_hi = slope + tc * slope_se
        intercept_lo = intercept - tc * intercept_se
        intercept_hi = intercept + tc * intercept_se
        r_squared = max(0.0, 1.0 - fit.rss / fit.syy) if fit.syy > 0 else None
        if r_squared is not None:
            adj_r_squared = 1.0 - (1.0 - r_squared) * (n - 1) / (n - 2)
        if residual_var > 0:
            f_stat = (slope * slope * fit.sxx) / residual_var
            f_p = float(stats.f.sf(f_stat, 1, rdf))
        reg_available = True
    elif n < 3:
        reg_note = "At least three paired observations are required."
    else:
        reg_note = "X has zero variance; regression is undefined."

    influence = compute_influence_diagnostics(fit, xs, reg_note)
    reg = RegressionResult(
        available=reg_available,
        n=n,
        slope=slope,
        intercept=intercept,
        slope_standard_error=slope_se,
        intercept_standard_error=intercept_se,
        slope_t=slope_t,
        slope_p_value=slope_p,
        intercept_t=intercept_t,
        intercept_p_value=intercept_p,
        slope_ci_lower=slope_lo,
        slope_ci_upper=slope_hi,
        intercept_ci_lower=intercept_lo,
        intercept_ci_upper=intercept_hi,
        r_squared=r_squared,
        adjusted_r_squared=adj_r_squared,
        residual_standard_error=residual_se,
        f_statistic=f_stat,
        f_p_value=f_p,
        residual_degrees_of_freedom=rdf,
        note=reg_note,
    )
    return reg, fit, influence, reg_note


def compute_simple_linear_regression(
    data: SimpleLinearRegressionInput,
    params: SimpleLinearRegressionParams,
) -> SimpleLinearRegressionResult:
    if data.kind != "xy":
        raise SimpleLinearRegressionInputError(
            "Simple linear regression is supported for XY tables."
        )
    if not data.columns:
        raise SimpleLinearRegressionInputError("The table has no columns.")
    if any(column.role not in {"x", "y"} for column in data.columns):
        raise SimpleLinearRegressionInputError("XY tables only allow x and y columns.")

    x_indices = [i for i, c in enumerate(data.columns) if c.role == "x"]
    y_indices = [i for i, c in enumerate(data.columns) if c.role == "y"]
    if len(x_indices) != 1:
        raise SimpleLinearRegressionInputError(
            "Simple linear regression requires exactly one X column; "
            f"this table has {len(x_indices)}."
        )
    if not y_indices:
        raise SimpleLinearRegressionInputError(
            "Simple linear regression requires at least one Y column."
        )

    x_index = x_indices[0]
    x_title = data.columns[x_index].title
    confidence = params.confidence_level
    z_crit = float(stats.norm.ppf((1.0 + confidence) / 2.0))
    t_crit_cache: dict[int, float] = {}

    def t_crit(df: int) -> float:
        if df not in t_crit_cache:
            t_crit_cache[df] = float(stats.t.ppf((1.0 + confidence) / 2.0, df))
        return t_crit_cache[df]

    y_results: list[SimpleLinearRegressionYResult] = []
    for y_index in y_indices:
        y_title = data.columns[y_index].title
        pairs: list[tuple[float, float]] = []
        missing_pairs = 0
        non_numeric_pairs = 0
        for row in data.rows:
            x_kind, x_value = classify_cell(cell_at(row, x_index))
            y_kind, y_value = classify_cell(cell_at(row, y_index))
            if (
                x_kind == "value"
                and y_kind == "value"
                and x_value is not None
                and y_value is not None
            ):
                pairs.append((x_value, y_value))
            elif x_kind == "non_numeric" or y_kind == "non_numeric":
                non_numeric_pairs += 1
            else:
                missing_pairs += 1

        n = len(pairs)
        xs = np.asarray([p[0] for p in pairs], dtype=float)
        ys = np.asarray([p[1] for p in pairs], dtype=float)

        # Correlation.
        pearson_r = None
        pearson_p = None
        pearson_lo = None
        pearson_hi = None
        spearman_rho = None
        spearman_p = None
        corr_note = None
        if n >= 3:
            if xs.min() < xs.max() and ys.min() < ys.max():
                x_dev = xs - xs.mean()
                y_dev = ys - ys.mean()
                x_dev = x_dev / np.abs(x_dev).max()
                y_dev = y_dev / np.abs(y_dev).max()
                denominator = math.sqrt(float(np.sum(x_dev * x_dev) * np.sum(y_dev * y_dev)))
                pearson_r = float(np.clip(np.sum(x_dev * y_dev) / denominator, -1.0, 1.0))
                t_stat = pearson_r * math.sqrt((n - 2) / max(1e-300, 1.0 - pearson_r * pearson_r))
                pearson_p = float(2.0 * stats.t.sf(abs(t_stat), n - 2))
                if n >= 4:
                    if abs(pearson_r) >= 1.0:
                        pearson_lo = pearson_r
                        pearson_hi = pearson_r
                    else:
                        zr = math.atanh(pearson_r)
                        se = 1.0 / math.sqrt(n - 3)
                        pearson_lo = float(math.tanh(zr - z_crit * se))
                        pearson_hi = float(math.tanh(zr + z_crit * se))
                sp = stats.spearmanr(xs, ys)
                spearman_rho = float(sp.statistic)
                spearman_p = float(sp.pvalue)
            else:
                corr_note = "Zero variance in X or Y; correlation is undefined."
        else:
            corr_note = "At least three paired observations are required."

        # Regression.
        reg, fit, influence, reg_note = _fit_slr_regression(xs, ys, confidence)
        reg_available = reg.available
        slope = reg.slope
        intercept = reg.intercept
        slope_se = reg.slope_standard_error
        intercept_se = reg.intercept_standard_error
        slope_t = reg.slope_t
        slope_p = reg.slope_p_value
        intercept_t = reg.intercept_t
        intercept_p = reg.intercept_p_value
        slope_lo = reg.slope_ci_lower
        slope_hi = reg.slope_ci_upper
        intercept_lo = reg.intercept_ci_lower
        intercept_hi = reg.intercept_ci_upper
        r_squared = reg.r_squared
        adj_r_squared = reg.adjusted_r_squared
        residual_se = reg.residual_standard_error
        f_stat = reg.f_statistic
        f_p = reg.f_p_value
        rdf = reg.residual_degrees_of_freedom
        residuals_list = [] if fit is None else list(fit.residuals)

        lack_of_fit = _lack_of_fit(fit, xs, ys, reg_note)
        influence = compute_influence_diagnostics(fit, xs, reg_note)
        residual_points: list[ResidualPoint] = []
        if fit is not None:
            residual_points = [
                ResidualPoint(
                    x=float(x),
                    fitted=fit.intercept + fit.slope * float(x),
                    residual=float(residual),
                    standardized_residual=influence_point.standardized_residual,
                )
                for x, residual, influence_point in zip(
                    xs, fit.residuals, influence.points, strict=True
                )
            ]

        notes: list[str] = []
        # Refit omitting flagged points.
        refit_omitted_indices: list[int] = []
        refit_regression: RegressionResult | None = None
        refit_influence: InfluenceDiagnostics | None = None
        if params.refit_omitting_flagged:
            if not influence.available:
                notes.append("Refit not possible: influence diagnostics are unavailable.")
            elif fit is None:
                notes.append("Refit not possible: regression is unavailable.")
            else:
                current_xs = [float(v) for v in xs]
                current_ys = [float(v) for v in ys]
                current_indices = list(range(len(xs)))
                current_influence = influence
                cumulative_omitted: list[int] = []
                rounds = 0
                last_reg: RegressionResult | None = None
                last_influence: InfluenceDiagnostics | None = None
                stopped_early = False
                while rounds < params.refit_max_rounds:
                    omitted_local = [
                        i + 1
                        for i, point in enumerate(current_influence.points)
                        if (
                            point.standardized_residual_flagged
                            or point.cooks_distance_flagged
                            or point.leverage_flagged
                        )
                    ]
                    if not omitted_local:
                        break
                    omitted_original = [current_indices[i - 1] + 1 for i in omitted_local]
                    omitted_set = set(omitted_local)
                    keep_local = [
                        i for i in range(len(current_xs)) if (i + 1) not in omitted_set
                    ]
                    if len(keep_local) < 3:
                        notes.append(
                            "Refit not possible: fewer than three points remain "
                            "after omitting flagged points."
                        )
                        stopped_early = True
                        break
                    refit_xs = np.asarray([current_xs[i] for i in keep_local], dtype=float)
                    refit_ys = np.asarray([current_ys[i] for i in keep_local], dtype=float)
                    new_reg, new_fit, new_influence, new_reg_note = _fit_slr_regression(
                        refit_xs, refit_ys, confidence
                    )
                    rounds += 1
                    cumulative_omitted = sorted(
                        set(cumulative_omitted + omitted_original)
                    )
                    current_indices = [current_indices[i] for i in keep_local]
                    current_xs = [float(v) for v in refit_xs]
                    current_ys = [float(v) for v in refit_ys]
                    last_reg = new_reg
                    last_influence = new_influence
                    if new_fit is None or not new_influence.available:
                        if new_reg_note:
                            notes.append(new_reg_note)
                        break
                    current_influence = new_influence
                if rounds == 0 and not stopped_early:
                    notes.append("No points are flagged; refit omitted.")
                elif rounds > 0:
                    omitted_text = ", ".join(str(i) for i in cumulative_omitted)
                    notes.append(f"Refit omitting flagged points {omitted_text}.")
                    if rounds > 1:
                        notes.append(f"Refit completed in {rounds} round(s).")
                    if (
                        rounds >= params.refit_max_rounds
                        and last_influence is not None
                        and last_influence.available
                        and any(
                            p.standardized_residual_flagged
                            or p.cooks_distance_flagged
                            or p.leverage_flagged
                            for p in last_influence.points
                        )
                    ):
                        notes.append(
                            "Refit stopped after reaching the round cap of "
                            f"{params.refit_max_rounds}."
                        )
                    if last_reg is not None and not last_reg.available:
                        if last_reg.note:
                            notes.append(last_reg.note)
                    refit_omitted_indices = cumulative_omitted
                    refit_regression = last_reg
                    refit_influence = last_influence

        # Prediction at a user-chosen X.
        prediction = None
        if params.predict_x is not None:
            prediction = _predict_at_x(fit, reg_note, params.predict_x, confidence)

        # Diagnostics.
        shapiro_stat = None
        shapiro_p = None
        if len(residuals_list) >= 3:
            normality = shapiro_wilk(np.asarray(residuals_list, dtype=float))
            if normality.available:
                shapiro_stat = normality.statistic
                shapiro_p = normality.p_value
        runs_test = sign_runs_test(residuals_list)

        corr = CorrelationResult(
            n=n,
            pearson_r=pearson_r,
            pearson_p_value=pearson_p,
            pearson_ci_lower=pearson_lo,
            pearson_ci_upper=pearson_hi,
            spearman_rho=spearman_rho,
            spearman_p_value=spearman_p,
            note=corr_note,
        )
        reg = RegressionResult(
            available=reg_available,
            n=n,
            slope=slope,
            intercept=intercept,
            slope_standard_error=slope_se,
            intercept_standard_error=intercept_se,
            slope_t=slope_t,
            slope_p_value=slope_p,
            intercept_t=intercept_t,
            intercept_p_value=intercept_p,
            slope_ci_lower=slope_lo,
            slope_ci_upper=slope_hi,
            intercept_ci_lower=intercept_lo,
            intercept_ci_upper=intercept_hi,
            r_squared=r_squared,
            adjusted_r_squared=adj_r_squared,
            residual_standard_error=residual_se,
            f_statistic=f_stat,
            f_p_value=f_p,
            residual_degrees_of_freedom=rdf,
            note=reg_note,
        )
        diag = ResidualDiagnostics(
            shapiro_wilk_statistic=shapiro_stat,
            shapiro_wilk_p_value=shapiro_p,
            runs=runs_test.runs,
            expected_runs=runs_test.expected_runs,
            runs_z=runs_test.runs_z,
            runs_p_value=runs_test.p_value,
            residuals=residuals_list,
        )
        if corr_note:
            notes.append(corr_note)
        if reg_note and reg_note != corr_note:
            notes.append(reg_note)

        y_results.append(
            SimpleLinearRegressionYResult(
                column_index=y_index,
                title=y_title,
                n_pairs=n,
                missing_pairs=missing_pairs,
                non_numeric_pairs=non_numeric_pairs,
                x_title=x_title,
                correlation=corr,
                regression=reg,
                lack_of_fit=lack_of_fit,
                prediction=prediction,
                diagnostics=diag,
                influence=influence,
                residual_points=residual_points,
                refit_omitted_indices=refit_omitted_indices,
                refit_regression=refit_regression,
                refit_influence=refit_influence,
                notes=notes,
            )
        )

    # Checks.
    checks = build_checks(y_results, params)
    summary = _summary(y_results)

    return SimpleLinearRegressionResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        x_column_index=x_index,
        x_column_title=x_title,
        y_results=y_results,
        checks=checks,
        summary=summary,
    )


def _lack_of_fit(
    fit: LinearFit | None,
    xs: np.ndarray,
    ys: np.ndarray,
    reg_note: str | None,
) -> LackOfFitResult:
    if fit is None:
        return LackOfFitResult(
            available=False,
            note=reg_note or "Regression is not available.",
        )
    unique_x, inverse = np.unique(xs, return_inverse=True)
    distinct_x = len(unique_x)
    if distinct_x == len(xs):
        return LackOfFitResult(
            available=False,
            distinct_x=distinct_x,
            note="No replicated X values; the lack-of-fit test is not available.",
        )
    if distinct_x < 3:
        return LackOfFitResult(
            available=False,
            distinct_x=distinct_x,
            note=("At least three distinct X values are required for the lack-of-fit test."),
        )
    counts = np.bincount(inverse)
    group_means = np.bincount(inverse, weights=ys) / counts
    pure_error_ss = float(np.sum((ys - group_means[inverse]) ** 2))
    if pure_error_ss <= 0.0:
        return LackOfFitResult(
            available=False,
            distinct_x=distinct_x,
            note="Pure error is zero; the lack-of-fit F test is undefined.",
        )
    lack_of_fit_ss = float(
        np.sum(counts * (group_means - (fit.intercept + fit.slope * unique_x)) ** 2)
    )
    pure_error_df = len(xs) - distinct_x
    lack_of_fit_df = distinct_x - 2
    pure_error_ms = pure_error_ss / pure_error_df
    lack_of_fit_ms = lack_of_fit_ss / lack_of_fit_df
    f_stat = lack_of_fit_ms / pure_error_ms
    return LackOfFitResult(
        available=True,
        distinct_x=distinct_x,
        pure_error_ss=pure_error_ss,
        pure_error_df=pure_error_df,
        pure_error_mean_square=pure_error_ms,
        lack_of_fit_ss=lack_of_fit_ss,
        lack_of_fit_df=lack_of_fit_df,
        lack_of_fit_mean_square=lack_of_fit_ms,
        f_statistic=f_stat,
        p_value=float(stats.f.sf(f_stat, lack_of_fit_df, pure_error_df)),
    )


def _predict_at_x(
    fit: LinearFit | None,
    reg_note: str | None,
    x: float,
    confidence_level: float,
) -> PredictionResult:
    if fit is None:
        return PredictionResult(
            available=False,
            x=x,
            note=reg_note or "Regression is not available.",
        )
    intervals = prediction_intervals(fit, x, confidence_level)
    return PredictionResult(
        available=True,
        x=x,
        fitted=intervals.fitted,
        confidence_lower=intervals.confidence_lower,
        confidence_upper=intervals.confidence_upper,
        prediction_lower=intervals.prediction_lower,
        prediction_upper=intervals.prediction_upper,
    )


def _summary(y_results: list[SimpleLinearRegressionYResult]) -> str:
    parts = []
    for yr in y_results:
        r = yr.correlation.pearson_r
        slope = yr.regression.slope
        parts.append(
            f"{yr.title}: Pearson r = {r:.4g}, slope = {slope:.4g} (n = {yr.n_pairs})."
            if r is not None and slope is not None
            else f"{yr.title}: not available (n = {yr.n_pairs})."
        )
    return " ".join(parts)


__all__ = ["SimpleLinearRegressionInputError", "compute_simple_linear_regression"]
