# Simple linear regression and correlation

## Scope

This analysis is available for XY tables. It pairs one X column with every Y column row by row.

## Computed values

- Pearson correlation `r`, p-value, and Fisher z confidence interval.
- Spearman rank correlation `rho` and p-value.
- Ordinary least-squares slope and intercept, standard errors, t statistics, p-values, and confidence intervals.
- R squared, adjusted R squared, residual standard error, F statistic, and F p-value.
  R squared is clamped to at least `0`, so tiny negative values from floating-point
  rounding are reported as `0`.
- Residual diagnostics: Shapiro-Wilk normality and a sign-based runs test.
- Outlier and influence diagnostics per valid pair: standardized residual
  (`rstandard`), leverage (`hatvalues`), and Cook's distance (`cooks.distance`).
  Standardized residuals and Cook's distance are undefined when residual standard
  error is zero or leverage is 1; the result gives a note in those cases.
- Influence thresholds and flags: a pair is flagged when |standardized residual|
  exceeds 2 (a common textbook screening rule), Cook's distance exceeds
  `F(0.5; 2, n - 2)`, or leverage exceeds `3 * 2 / n`. The Cook's distance and
  leverage rules match base R `influence.measures`, which flags
  `pf(cook.d, 2, n - 2) > 0.5` and `hat > 3 * 2 / n`. The thresholds are
  echoed in the result. Each point has flags for all three statistics, and the
  note states the thresholds and lists flagged pair numbers (or states that no
  pair is flagged).
- Assumption checks use the explicit `alpha` option (default 0.05), which is echoed in results.
- Runs test values are checked against the same sign-based formula computed in base R.
- Prediction at a chosen X uses the explicit optional `predict_x` parameter. It
  reports the fitted Y and both the confidence interval for the mean Y and the
  prediction interval for a new observation at that X. The values are checked
  against base R `predict` with `interval = "confidence"` and `interval = "prediction"`.
- Lack-of-fit test: when X has replicated values, pure error is separated from
  lack of fit. The result reports both sums of squares, degrees of freedom, mean
  squares, the F statistic, and its p-value. It is available when there are   at least three distinct X values, at least one replicated X, and nonzero pure
  error. The values are checked against base R `anova(lm(y ~ x), lm(y ~ factor(x)))`.
- `residual_points`: one point per fitted pair with observed `x`, `fitted`,
  raw `residual`, and `standardized_residual` equal to the influence value
  (`rstandard`: residual divided by `s * sqrt(1 - h)`). The standardized value
  is `null` when residual standard error is zero or leverage is 1. The list is
  empty when regression is not available.
- `residual_plot`: a Plotly figure built in Python for an available fit, with
  one 2 × 2 block of panels per Y column. The panels show standardized residuals
  against observed X, fitted values, observation order, and normal theoretical
  quantiles (normal Q-Q). The three residual panels have a dashed zero line; the
  normal Q-Q panel has a dashed `y = x` reference line. Observation order uses
  the fitted-point position (1 to n), so a skipped point leaves a gap. Points
  with a `null` standardized residual are omitted. The figure is `null` when no
  point can be plotted. The golden test compares the residual points, residual
  order, Q-Q coordinates, and plotted traces against base R `fitted`,
  `residuals`, `rstandard`, `qnorm`, and `ppoints` values.

## Graph

XY table graphs include a `regression` graph type: observed points, fitted line,
confidence band, prediction band, and a residual plot. The bands use the explicit
`confidence_level` graph option and are checked against base R `predict` with
`interval = "confidence"` and `interval = "prediction"`. See `docs/graphs/xy.md`.

## Reference

Values are checked against base R 4.6.2 `lm`, `cor.test(method = "pearson")`,
`cor.test(method = "spearman")`, `predict` for regression graph bands and
point predictions, `anova` for the lack-of-fit test, and `rstandard`,
`hatvalues`, `cooks.distance`, and `influence.measures` for the influence
diagnostics and Cook's distance threshold. The normal Q-Q theoretical quantiles
use base R `qnorm(ppoints(m))` (`a = 3/8` for `m <= 10`, else `a = 1/2`). The
golden fixture also checks the residual order and Q-Q coordinates, and the
threshold flags on an outlier example against the same base R functions.
## Refit omitting flagged points

When `refit_omitting_flagged` is true, points flagged by any of the three
influence rules (standardized residual, Cook's distance, leverage) are omitted
and the regression is refit. Refit repeats up to `refit_max_rounds` (default 5,
capped at 10) rounds, stopping early when no points remain flagged. The result
stores `refit_omitted_indices`, `refit_regression`, and `refit_influence` for
each Y column, plus notes describing the omitted points and the round count.
If no points are flagged, a "No points are flagged; refit omitted." note is
added and no refit result is stored.
