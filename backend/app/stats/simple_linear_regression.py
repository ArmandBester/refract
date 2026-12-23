"""Pure computation for simple linear regression and correlation."""

from __future__ import annotations

import math

import numpy as np
from scipy import stats

from app.stats.simple_linear_regression_checks import build_checks
from app.stats.simple_linear_regression_fit import (
    LinearFit,
    fit_linear,
    prediction_intervals,
)
from app.stats.simple_linear_regression_models import (
    CorrelationResult,
    InfluenceDiagnostics,
    InfluencePoint,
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


def _cell(row: list[str | None], index: int) -> str | None:
    return row[index] if index < len(row) else None


def _classify(raw: str | None) -> tuple[str, float | None]:
    if raw is None or raw.strip() == "":
        return "missing", None
    try:
        value = float(raw.strip())
    except ValueError:
        return "non_numeric", None
    if not math.isfinite(value):
        return "non_numeric", None
    return "value", value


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
            x_kind, x_value = _classify(_cell(row, x_index))
            y_kind, y_value = _classify(_cell(row, y_index))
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
            if np.std(xs, ddof=0) > 0 and np.std(ys, ddof=0) > 0:
                pearson_r = float(np.clip(np.corrcoef(xs, ys)[0, 1], -1.0, 1.0))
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
        residuals_list: list[float] = []
        fit: LinearFit | None = None
        if n >= 3 and xs.std(ddof=0) > 0:
            fit = fit_linear(xs, ys)
            slope = fit.slope
            intercept = fit.intercept
            residuals_list = fit.residuals
            rdf = fit.df
            residual_var = fit.residual_var
            residual_se = fit.residual_se
            slope_se = math.sqrt(residual_var / fit.sxx)
            intercept_se = math.sqrt(
                residual_var * (1.0 / n + fit.x_mean * fit.x_mean / fit.sxx)
            )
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
            r_squared = 1.0 - fit.rss / fit.syy if fit.syy > 0 else None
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

        lack_of_fit = _lack_of_fit(fit, xs, ys, reg_note)
        influence = _influence_diagnostics(fit, xs, reg_note)

        # Prediction at a user-chosen X.
        prediction = None
        if params.predict_x is not None:
            prediction = _predict_at_x(fit, reg_note, params.predict_x, confidence)

        # Diagnostics.
        shapiro_stat = None
        shapiro_p = None
        if len(residuals_list) >= 3:
            try:
                sh = stats.shapiro(residuals_list)
                shapiro_stat = float(sh.statistic)
                shapiro_p = float(sh.pvalue)
            except Exception:
                pass

        runs = None
        expected_runs = None
        runs_z = None
        runs_p = None
        signs = [1 if r > 0 else -1 for r in residuals_list if r != 0]
        if len(signs) >= 2:
            runs = 1 + sum(1 for i in range(1, len(signs)) if signs[i] != signs[i - 1])
            n_pos = sum(1 for s in signs if s > 0)
            n_neg = len(signs) - n_pos
            if n_pos > 0 and n_neg > 0:
                total = n_pos + n_neg
                two_pn = 2.0 * n_pos * n_neg
                expected_runs = two_pn / total + 1.0
                var_runs = two_pn * (two_pn - total) / (total**2 * (total - 1))
                if var_runs > 0:
                    runs_z = (runs - expected_runs) / math.sqrt(var_runs)
                    runs_p = float(2.0 * stats.norm.sf(abs(runs_z)))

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
            runs=runs,
            expected_runs=expected_runs,
            runs_z=runs_z,
            runs_p_value=runs_p,
            residuals=residuals_list,
        )
        notes: list[str] = []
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
            note=(
                "At least three distinct X values are required for the "
                "lack-of-fit test."
            ),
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


def _influence_diagnostics(
    fit: LinearFit | None,
    xs: np.ndarray,
    reg_note: str | None,
) -> InfluenceDiagnostics:
    if fit is None:
        return InfluenceDiagnostics(
            available=False,
            note=reg_note or "Regression is not available.",
        )
    points: list[InfluencePoint] = []
    undefined_influence = False
    for x, residual in zip(xs, fit.residuals, strict=True):
        leverage = 1.0 / fit.n + (float(x) - fit.x_mean) ** 2 / fit.sxx
        standardized = None
        cooks = None
        if fit.residual_var > 0 and leverage < 1.0:
            standardized = residual / math.sqrt(fit.residual_var * (1.0 - leverage))
            cooks = standardized * standardized * leverage / (2.0 * (1.0 - leverage))
        else:
            undefined_influence = True
        points.append(
            InfluencePoint(
                standardized_residual=standardized,
                leverage=leverage,
                cooks_distance=cooks,
            )
        )
    note = None
    if undefined_influence:
        if fit.residual_var <= 0:
            note = (
                "Residual standard error is zero; standardized residuals and "
                "Cook's distance are undefined."
            )
        else:
            note = (
                "A point has leverage 1; its standardized residual and Cook's "
                "distance are undefined."
            )
    return InfluenceDiagnostics(available=True, points=points, note=note)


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
