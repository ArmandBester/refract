# Nonlinear regression

## Scope

This analysis is available for XY tables with exactly one X column and at least one Y column. Each Y column is fitted separately. Rows with a missing or non-numeric X or Y value are excluded for that Y column and counted in the result.

## Equations

The first slice supports six one-click equations. The equation key, label, formula, and parameter names are echoed in each result.

| Key | Equation | Parameters |
| --- | --- | --- |
| `linear` | `Y = Intercept + Slope * X` | `Intercept`, `Slope` |
| `exponential_growth` | `Y = Y0 * exp(k * X)` | `Y0`, `k` |
| `one_phase_decay` | `Y = Plateau + Span * exp(-k * X)` | `Plateau`, `Span`, `k` |
| `michaelis_menten` | `Y = Vmax * X / (Km + X)` | `Vmax`, `Km` |
| `four_parameter_logistic` | `Y = Bottom + (Top - Bottom) / (1 + 10^((LogEC50 - X) * HillSlope))` | `Bottom`, `Top`, `LogEC50`, `HillSlope` |
| `gaussian` | `Y = Baseline + Amplitude * exp(-0.5 * ((X - Mean) / SD)^2)` | `Baseline`, `Amplitude`, `Mean`, `SD` |

The four-parameter logistic equation expects `X` in log units, as written in the formula (`LogEC50`).

## Parameters

- `equation` (default `"one_phase_decay"`): one of the equation keys above.
- `confidence_level` (default `0.95`): confidence level for parameter confidence intervals.
- `alpha` (default `0.05`): significance level for assumption checks.
- `initial_values` (optional): explicit starting values for every free parameter (parameters not in `fixed_values`). When omitted, the backend computes deterministic starting values from the observed X and Y range and echoes the resolved values in each result.
- `fixed_values` (optional): mapping from equation parameter name to a finite fixed value. Fixed parameters are not estimated.
- `bounds` (optional): mapping from equation parameter name to `{lower, upper}`. Either side may be `null`. Finite bounds must have `lower < upper`. Bounds apply only to free parameters; bounds on a fixed parameter are rejected. Parameters without bounds are unbounded.

All options are explicit and echoed in `result.params`. Resolved starting values are echoed in each fit for every parameter, including fixed values. Initial values must name every free parameter, must not name fixed parameters, must be finite, and must lie within explicit bounds. Unknown names, invalid bounds, and fixed/bound conflicts return HTTP 422.

## Computed values

- Nonlinear least-squares fit using `scipy.optimize.least_squares` with a trust-region reflective algorithm and tight tolerances. Bounds are passed to the same optimizer.
- `parameter_count` is the total number of equation parameters. `fitted_parameter_count` is the number of free parameters (total minus fixed).
- Parameter table: estimate, standard error, t statistic, p-value, confidence interval at `confidence_level`, and a `fixed` flag.
- Fixed parameters keep their value as the estimate, have `fixed = true`, and have `null` standard error, t statistic, p-value, and confidence interval. They do not count as fitted parameters. If all parameters are fixed, no optimization runs and a note says so.
- When a free parameter estimate is at a lower or upper bound, the fit stays available with the usual Wald standard error and confidence interval, and a note says the interval does not account for the bound.
- Residual degrees of freedom (`n - fitted_parameter_count`), R squared (`1 - RSS/TSS`), adjusted R squared, residual standard error, residuals in valid-pair order, and a 100-point fitted curve over the observed X range.
- Residual diagnostics: Shapiro-Wilk normality, a sign-based runs test, and residuals in valid-pair order.
- Assumption checks for each Y: residual normality and residual independence, using the explicit `alpha`.
- Plain-language summary of each Y column's equation and R squared.

## Safe failures

Failed fits return `available = false` with a plain-language note. No stack trace reaches the user.

- Fewer than `fitted_parameter_count + 1` paired observations: unavailable with a note stating the minimum count.
- X has zero variance: unavailable with a note.
- Invalid fixed values or bounds (unknown names, non-finite values, `lower >= upper`, or bounds on a fixed parameter) return HTTP 422 before fitting.
- Invalid starting values (missing free parameter names, fixed parameters included, non-finite values, or explicit starts outside bounds) return HTTP 422 before fitting.
- Automatic starting values outside explicit bounds: unavailable with a note asking for starting values within the bounds. Automatic starts are not clipped.
- Non-finite trial curve, non-convergence within the iteration limit, or non-finite results: unavailable with a note.
- Zero residual variance: standard errors are zero, t statistics and p-values are `null`, and confidence intervals equal the estimates.
- Poorly determined fit (singular parameter covariance): the fit stays available with parameter estimates, but standard errors, t statistics, p-values, and confidence intervals are `null` and a note explains why.

## XY graph

The XY graph family has a `nonlinear` graph type. It requires one Y column, an explicit `equation`, and one X column. It accepts the same optional `initial_values`, `fixed_values`, and `bounds` options and uses the same fit computation. Failed fits draw no traces and show the safe-failure note. See `docs/graphs/xy.md`.

## Validation and reference

Values are checked against base R 4.6.2 `nls` with explicit starting values and `summary(nls)` for parameter estimates, standard errors, t statistics, and p-values. Fixed-parameter cases use a reduced R formula with the fixed value substituted. Bounded cases use `nls(..., algorithm = "port", lower = ..., upper = ...)`. Confidence intervals use the Wald interval `estimate +/- qt((1 + confidence_level)/2, n - p) * SE`, where `p` is the fitted parameter count. R squared, adjusted R squared, residual standard error, residuals, and the 100-point fitted curve use base R formulas and `predict`. Residual normality uses `shapiro.test`; residual independence uses the same base R sign-based runs-test formula as the linear regression fixtures.

The golden fixture lives in `backend/tests/golden/nonlinear_regression/` and covers all six equations with one noisy data set each, plus fixed parameters, interior bounds, an active bound, fixed plus bounds, and all parameters fixed. Because R `nls` and SciPy use different iterative steps, golden comparisons allow 1e-4 relative tolerance (1e-5 absolute) for estimates, standard errors, confidence intervals, residuals, and curve values, and 1e-3 relative tolerance (2e-4 absolute) for t statistics and p-values. Unit and API tests cover auto starting values, explicit starting values, fixed parameters, bounds, active-bound notes, safe failures, option echo, missing and non-numeric counts, graph options and settings, and JSON safety.

## Known limitations

- No global fitting, shared parameters across Y columns, weighting, robust fitting, outlier identification, model comparison, profile-likelihood intervals, confidence or prediction bands, or interpolation of unknown X values yet.
- No user-defined equations yet; equations are fixed backend definitions.
- The XY graph shows the fitted curve and observed points only; residual panels are not added for nonlinear graphs yet.
