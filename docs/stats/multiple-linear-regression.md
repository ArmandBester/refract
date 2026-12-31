# Multiple linear regression

## Scope

This analysis is available for XY tables with at least two X columns and at least one Y column. All X columns are predictors in table column order. Each Y column is fitted separately as the response. Rows with a missing or non-numeric predictor or Y value are excluded listwise for that Y column and counted in the result. On these tables the table page shows this analysis instead of the XY graph panel, because XY graphs need exactly one X column.

## Parameters

- `confidence_level` (default 0.95): confidence level for coefficient confidence intervals.
- `alpha` (default 0.05): significance level for assumption checks.

Both options are explicit and echoed in `result.params`.

## Computed values

- Ordinary least-squares fit of `Y = intercept + b1*X1 + ... + bk*Xk`.
- A coefficient table with the intercept and each predictor: estimate, standard error, t statistic, p-value, confidence interval at `confidence_level`, and predictor `vif` (variance inflation factor; `null` for the intercept).
- R squared, adjusted R squared, residual standard error, overall F statistic, F p-value, and residual degrees of freedom (`n - k - 1`). R squared is clamped to at least `0`, so tiny negative values from floating-point rounding are reported as `0`. The F statistic is also clamped to at least `0`, so the same rounding gives `0` with p-value `1`.
- Collinearity: for predictor `j`, `VIF_j = 1 / (1 - R_j^2)`, where `R_j^2` comes from regressing predictor `j` on the other predictors. Values above the fixed threshold `5` (`regression.vif_threshold`) are echoed in the result and give a collinearity warning check. The constant is a screening rule, not a failure of the fit.
- Residual diagnostics: Shapiro-Wilk normality, a sign-based runs test, and residuals in valid-pair order. A valid pair is one row with all predictors and Y numeric.
- `residual_points`: one point per fitted row with `fitted`, predictor `leverage` (`hatvalues`), raw `residual`, `standardized_residual` (`rstandard`: residual divided by `s * sqrt(1 - h)`), `cooks_distance`, `standardized_residual_flagged`, `cooks_distance_flagged`, and `leverage_flagged`. Cook's distance is `D = rstandard^2 * h / ((k + 1) * (1 - h))`. Standardized residuals and Cook's distance are `null` when residual standard error is zero or leverage is 1. The list is empty when the fit is not available.
- `influence`: per-Y thresholds (`standardized_residual_threshold = 2`, `cooks_distance_threshold = F(0.5; k + 1, n - k - 1)`, `leverage_threshold = 3 * (k + 1) / n`), availability, and a note that lists flagged pair numbers. A point is flagged when `|standardized_residual| > 2`, Cook's distance exceeds the Cook's threshold, or leverage exceeds the leverage threshold. The Cook's and leverage rules match base R `influence.measures` (`pf(cook.d, k + 1, residual df) > 0.5` and `hat > 3 * (k + 1) / n`).
- `residual_plot`: a Plotly figure built in Python for an available fit, with one 2 × 2 block of panels per Y column. The panels show standardized residuals against leverage, fitted values, observation order, and normal theoretical quantiles (normal Q-Q). The three residual panels have a dashed zero line; the normal Q-Q panel has a dashed `y = x` reference line. Observation order uses the fitted-point position (1 to n), so a skipped point leaves a gap. Points with a `null` standardized residual are omitted. The figure is `null` when no point can be plotted.
- Assumption checks for each Y: residual normality, residual independence, and predictor collinearity. Residual checks use the explicit `alpha`; the collinearity check reports `passed` when all VIF <= 5, `warning` when any VIF > 5, and `not_applicable` when the fit is unavailable.

## Edge cases

- Fewer than `k + 2` complete rows: the fit is unavailable with a note. Positive residual degrees of freedom are required.
- A constant predictor: the fit is unavailable with a note.
- Collinear predictors: the fit is unavailable with a note.
- Constant Y: the fit is available with zero slopes, but R squared, adjusted R squared, and the F test are undefined (`null`); coefficient t statistics and p-values are `null`. Standardized residuals and Cook's distances are `null`, and no influence flags are set. VIF values are still computed from the predictors.
- Zero residual variance: coefficient standard errors are zero, t statistics and p-values are `null`, and confidence intervals equal the estimates.
- Per-Y complete rows: leverage, Cook's distance, flags, and VIF use the complete rows for that Y column, so they can differ between Y columns that exclude different rows.
- Extreme finite values use centered and scaled predictors and response so the fit stays finite or returns an explicit unavailable note. For near-collinear predictors that pass the collinearity check, the inverse diagonal and intercept factor use nonnegative SVD sums of squares, so rounding cannot make a standard-error input negative.
- The singular-value decomposition uses the shared `svd_scaled_basis` helper in `stable_linear_algebra.py` for finite and full-rank checks.
- Rows are sorted into a canonical order for the numerical fit and then restored to input row order in all per-row outputs. Results therefore do not depend on row order, even when residuals are at floating-point noise level.

## Reference

Values are checked against base R 4.6.2 `lm(y ~ X1 + X2)` and `summary` for coefficients, standard errors, t statistics, p-values, R squared, adjusted R squared, residual standard error, and F; `confint` for coefficient confidence intervals; `shapiro.test` for residual normality; the same base R sign-based runs-test formula used for simple linear regression; `fitted`, `hatvalues`, `residuals`, and `rstandard` for the residual points; `cooks.distance` for Cook's distance; `influence.measures` for Cook's flags and the threshold rule; and base R auxiliary regressions (`1 / (1 - R^2)`) for VIF. The golden fixture also raises the first Y value by 5 to check standardized-residual and Cook's flags against R. The normal Q-Q theoretical quantiles use base R `qnorm(ppoints(m))` (`a = 3/8` for `m <= 10`, else `a = 1/2`), and the golden test compares the residual order and Q-Q coordinates. The golden fixture covers two predictors and two Y columns with one case in `backend/tests/golden/multiple_linear_regression/`.

## Refit omitting flagged points

When `refit_omitted_indices` is non-empty, the listed 1-based row indices are
omitted and the regression is refit once. The result stores
`refit_omitted_indices`, `refit_regression`, and `refit_influence` for each Y
column, plus notes describing the omitted rows. A warning note is added when
many rows are flagged by the influence diagnostics. The table page provides a
"Use flagged points" button that fills this field with the flagged point indices
across all Y columns, deduplicated and sorted.
