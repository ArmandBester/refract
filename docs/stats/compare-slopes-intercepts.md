# Comparing slopes and intercepts

## Scope

This analysis is available for XY tables with exactly one X column and exactly two Y
columns. Each Y column is fitted separately with the same X values. Rows with a
missing or non-numeric X or Y value are excluded for that Y column and counted in the
result. Each Y column needs at least three valid pairs and non-constant X values.

## Parameters

- `alpha` (default `0.05`): significance level for the assumption checks.

The parameter is explicit and echoed in `result.params`.

## Computed values

Let `Y1` and `Y2` be the two Y columns. Three ordinary least-squares models are fitted
on the combined valid pairs from both columns:

- Separate lines: each Y column has its own intercept and slope.
- Parallel lines: each Y column has its own intercept, with one shared slope.
- Common line: both Y columns share one intercept and one slope.

The slope test compares the separate lines with the parallel lines. The null
hypothesis is equal slopes, with separate intercepts allowed. With `N` valid pairs in
total, the test has `df1 = 1` and `df2 = N - 4`:

`F = ((RSS_parallel - RSS_separate) / 1) / (RSS_separate / (N - 4))`.

The intercept test compares the parallel lines with the common line. The null
hypothesis is equal intercepts, and the test assumes equal slopes. It has `df1 = 1`
and `df2 = N - 3`:

`F = ((RSS_common - RSS_parallel) / 1) / (RSS_parallel / (N - 3))`.

The p-value for each test is the upper tail of the F distribution. Both tests are
always shown. Results report `df2`; `df1` is always 1. The intercept test note says
that it assumes equal slopes.

Each Y column also reports its own slope, intercept, residual degrees of freedom
(`n - 2`), valid, missing, and non-numeric pair counts, and residual diagnostics.
Residual diagnostics use the vertical residuals from that column's separate line fit:
Shapiro-Wilk normality, a sign-based runs test, and the residual list. The assumption
checks use `alpha`.

A test is unavailable with a note when either line cannot be fitted, or when the
corresponding full model fits perfectly (zero residual sum of squares). The parallel
fit and shared slope are unavailable when either line cannot be fitted.

## Known limitations

- Exactly two Y columns are supported. There is no omnibus test or pairwise comparison
  for three or more Y columns.
- The intercept test assumes equal slopes. It is reported even when the slope test is
  significant.
- Only unweighted ordinary least squares is supported.
- No graph type is added for this analysis.

## Reference

Golden values are checked against base R 4.6.2 using `lm()` for the separate,
parallel, and common models and `anova()` for the two extra sum-of-squares F tests.
The fixture is in `backend/tests/golden/compare_slopes_intercepts/`.
