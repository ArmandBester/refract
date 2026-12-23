# Multiple linear regression

## Scope

This analysis is available for XY tables with at least two X columns and at least one Y column. All X columns are predictors in table column order. Each Y column is fitted separately as the response. Rows with a missing or non-numeric predictor or Y value are excluded listwise for that Y column and counted in the result. On these tables the table page shows this analysis instead of the XY graph panel, because XY graphs need exactly one X column.

## Parameters

- `confidence_level` (default 0.95): confidence level for coefficient confidence intervals.
- `alpha` (default 0.05): significance level for assumption checks.

Both options are explicit and echoed in `result.params`.

## Computed values

- Ordinary least-squares fit of `Y = intercept + b1*X1 + ... + bk*Xk`.
- A coefficient table with the intercept and each predictor: estimate, standard error, t statistic, p-value, and confidence interval at `confidence_level`.
- R squared, adjusted R squared, residual standard error, overall F statistic, F p-value, and residual degrees of freedom (`n - k - 1`).
- Residual diagnostics: Shapiro-Wilk normality, a sign-based runs test, and residuals in valid-pair order. A valid pair is one row with all predictors and Y numeric.
- Assumption checks for each Y: residual normality and residual independence, using the explicit `alpha`.

## Edge cases

- Fewer than `k + 2` complete rows: the fit is unavailable with a note. Positive residual degrees of freedom are required.
- A constant predictor: the fit is unavailable with a note.
- Collinear predictors: the fit is unavailable with a note.
- Constant Y: the fit is available with zero slopes, but R squared, adjusted R squared, and the F test are undefined (`null`); coefficient t statistics and p-values are `null`.
- Zero residual variance: coefficient standard errors are zero, t statistics and p-values are `null`, and confidence intervals equal the estimates.
- Extreme finite values use centered and scaled predictors and response so the fit stays finite or returns an explicit unavailable note.

## Reference

Values are checked against base R 4.6.2 `lm(y ~ X1 + X2)` and `summary` for coefficients, standard errors, t statistics, p-values, R squared, adjusted R squared, residual standard error, and F; `confint` for coefficient confidence intervals; `shapiro.test` for residual normality; and the same base R sign-based runs-test formula used for simple linear regression. The golden fixture covers two predictors and two Y columns with one case in `backend/tests/golden/multiple_linear_regression/`.
