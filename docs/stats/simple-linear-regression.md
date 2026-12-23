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

## Reference

Values are checked against base R 4.6.2 `lm`, `cor.test(method = "pearson")`, and `cor.test(method = "spearman")`.