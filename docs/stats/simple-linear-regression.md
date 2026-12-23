# Simple linear regression and correlation

## Scope

This analysis is available for XY tables. It pairs one X column with every Y column row by row.

## Computed values

- Pearson correlation `r`, p-value, and Fisher z confidence interval.
- Spearman rank correlation `rho` and p-value.
- Ordinary least-squares slope and intercept, standard errors, t statistics, p-values, and confidence intervals.
- R squared, adjusted R squared, residual standard error, F statistic, and F p-value.
- Residual diagnostics: Shapiro-Wilk normality and a sign-based runs test.
- Assumption checks use the explicit `alpha` option (default 0.05), which is echoed in results.
- Runs test values are checked against the same sign-based formula computed in base R.
- Prediction at a chosen X uses the explicit optional `predict_x` parameter. It
  reports the fitted Y and both the confidence interval for the mean Y and the
  prediction interval for a new observation at that X. The values are checked
  against base R `predict` with `interval = "confidence"` and `interval = "prediction"`.

## Graph

XY table graphs include a `regression` graph type: observed points, fitted line,
confidence band, prediction band, and a residual plot. The bands use the explicit
`confidence_level` graph option and are checked against base R `predict` with
`interval = "confidence"` and `interval = "prediction"`. See `docs/graphs/xy.md`.

## Reference

Values are checked against base R 4.6.2 `lm`, `cor.test(method = "pearson")`,
`cor.test(method = "spearman")`, and `predict` for regression graph bands and
point predictions.