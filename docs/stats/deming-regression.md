# Deming regression

## Scope

This analysis is available for XY tables with exactly one X column and exactly one Y column.
Rows with a missing or non-numeric X or Y value are excluded and counted in the result.
At least three valid pairs are required.

## Parameters

- `confidence_level` (default `0.95`): confidence level for the slope and intercept intervals.
- `alpha` (default `0.05`): significance level for the assumption checks.
- `error_variance_ratio` (default `1.0`): lambda, the Y error variance divided by the X error
  variance. It must be positive and finite.

All parameters are explicit and echoed in `result.params`. The result also echoes
`confidence_interval_method = "jackknife"`.

## Computed values

- Unweighted Deming slope and intercept. Let `Sxx`, `Syy`, and `Sxy` be the centered sums of
  squares and cross-product, and let lambda be `error_variance_ratio`. The slope is
  `(Syy - lambda * Sxx + sqrt((Syy - lambda * Sxx)^2 + 4 * lambda * Sxy^2)) / (2 * Sxy)`.
  The sign of the slope follows the sign of `Sxy`. The intercept is
  `mean(Y) - slope * mean(X)`.
- Fit is unavailable with a note when there are fewer than three valid pairs, X or Y has zero
  variance, the covariance of X and Y is zero, or the estimate is not finite.
- Jackknife standard errors use the `n` leave-one-out slope and intercept estimates. With `J_i`
  as a leave-one-out estimate, `SE = sqrt(sum(((n - 1) * (mean(J) - J_i))^2) / (n * (n - 1)))`.
  If a leave-one-out fit is undefined, the slope and intercept stay available but the standard
  errors and confidence intervals are `null`, with a note.
- Confidence intervals are `estimate +/- t((1 + confidence_level) / 2, n - 2) * SE`.
- Residual diagnostics use vertical residuals `Y - (intercept + slope * X)`. They report
  Shapiro-Wilk normality, a sign-based runs test, and the residuals in fitted-pair order. The
  assumption checks use `alpha`. These diagnostics are descriptive; they do not test the
  equal-error-variance assumption of Deming regression.
- The result includes valid, missing, and non-numeric pair counts, residual degrees of freedom
  (`n - 2`), a plain-language summary, and assumption checks.

## Known limitations

- Lambda is supplied by the user. Replicate-based error variance estimation is not supported.
- Only unweighted Deming regression is supported.
- Only one X and one Y column are supported.
- No XY graph type is added for Deming regression.
- Jackknife confidence intervals are the only interval method.

## Reference

Golden values are checked against R 4.6.2 with `mcr` 1.3.3.1 using
`mcreg(x, y, error.ratio = 1 / error_variance_ratio, alpha = 1 - confidence_level,
method.reg = "Deming", method.ci = "jackknife")`. The `mcr::mcreg` argument `error.ratio` is
X error variance divided by Y error variance, so the generator uses the inverse of this app's
`error_variance_ratio`. The fixture is in `backend/tests/golden/deming_regression/`.
