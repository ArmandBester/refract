# Nonlinear regression

## Scope

This analysis is available for XY tables with exactly one X column and at least one Y column. Without shared parameters, each Y column is fitted separately. With `shared_parameters`, one joint fit is made across all Y columns. Rows with a missing or non-numeric X or Y value are excluded for that Y column and counted in the result. With a weighting choice other than `none`, rows whose weight is undefined are excluded and counted in `weighted_out_pairs`. For the `power` and `logarithmic` equations, rows with `X <= 0` are excluded for that Y column, counted in `domain_out_pairs`, and described in a note. For the `inverse_x` equation, rows with `X = 0` are excluded and counted the same way.

## Equations

The backend supports 20 one-click equations. The equation key, label, formula, and parameter names are echoed in each result.

| Key | Equation | Parameters |
| --- | --- | --- |
| `linear` | `Y = Intercept + Slope * X` | `Intercept`, `Slope` |
| `exponential_growth` | `Y = Y0 * exp(k * X)` | `Y0`, `k` |
| `one_phase_decay` | `Y = Plateau + Span * exp(-k * X)` | `Plateau`, `Span`, `k` |
| `michaelis_menten` | `Y = Vmax * X / (Km + X)` | `Vmax`, `Km` |
| `four_parameter_logistic` | `Y = Bottom + (Top - Bottom) / (1 + 10^((LogEC50 - X) * HillSlope))` | `Bottom`, `Top`, `LogEC50`, `HillSlope` |
| `gaussian` | `Y = Baseline + Amplitude * exp(-0.5 * ((X - Mean) / SD)^2)` | `Baseline`, `Amplitude`, `Mean`, `SD` |
| `two_phase_decay` | `Y = Plateau + Span1*exp(-k1*X) + Span2*exp(-k2*X)` | `Plateau`, `Span1`, `k1`, `Span2`, `k2` |
| `three_parameter_logistic` | `Y = Top / (1 + 10^((LogEC50 - X) * HillSlope))` | `Top`, `LogEC50`, `HillSlope` |
| `logistic_growth` | `Y = Bottom + (Top - Bottom) / (1 + exp(-k * (X - X0)))` | `Bottom`, `Top`, `k`, `X0` |
| `gompertz` | `Y = Bottom + (Top - Bottom) * exp(-exp(-k * (X - X0)))` | `Bottom`, `Top`, `k`, `X0` |
| `hill` | `Y = Vmax * X^h / (Kh^h + X^h)` | `Vmax`, `Kh`, `h` |
| `one_site_binding` | `Y = Bmax * X / (Kd + X)` | `Bmax`, `Kd` |
| `power` | `Y = a * X^b` | `a`, `b` |
| `logarithmic` | `Y = a + b * ln(X)` | `a`, `b` |
| `quadratic` | `Y = a + b*X + c*X^2` | `a`, `b`, `c` |
| `exponential_decay` | `Y = Y0 * exp(-k * X)` | `Y0`, `k` |
| `weibull` | `Y = Span * exp(-(X / Scale)^Shape)` | `Span`, `Scale`, `Shape` |
| `inhibitor_dose_response` | `Y = Bottom + (Top - Bottom) / (1 + X / IC50)` | `Bottom`, `Top`, `IC50` |
| `inverse_x` | `Y = a + b / X` | `a`, `b` |
| `sine_wave` | `Y = Baseline + Amplitude * sin(Frequency * X + Phase)` | `Baseline`, `Amplitude`, `Frequency`, `Phase` |

The four-parameter logistic and three-parameter logistic equations expect `X` in log units, as written in the formula (`LogEC50`). The `power` and `logarithmic` equations need `X > 0`; `inverse_x` needs `X != 0`.

## Parameters

- `equation` (default `"one_phase_decay"`): one of the equation keys above.
- `confidence_level` (default `0.95`): confidence level for parameter confidence intervals.
- `alpha` (default `0.05`): significance level for assumption checks.
- `initial_values` (optional): explicit starting values for every free parameter (parameters not in `fixed_values`). When omitted, the backend computes deterministic starting values from the observed X and Y range and echoes the resolved values in each result.
- `fixed_values` (optional): mapping from equation parameter name to a finite fixed value. Fixed parameters are not estimated.
- `bounds` (optional): mapping from equation parameter name to `{lower, upper}`. Either side may be `null`. Finite bounds must have `lower < upper`. Bounds apply only to free parameters; bounds on a fixed parameter are rejected. Parameters without bounds are unbounded.
- `shared_parameters` (optional): list of non-fixed equation parameter names to fit as one shared value across all Y columns. Names must be non-fixed, known, and unique; unknown names, duplicates, fixed/shared conflicts, and requests with fewer than two Y columns return HTTP 422. When omitted or `null`, the analysis uses separate fits.
- `interpolation_y` (optional): explicit list of target Y values to solve for X. Each value must be a finite number; at most 20 values are allowed. When omitted or `null`, no interpolation is computed.
- `weight_by` (default `"none"`): weighting choice from `none`, `inverse_y` (`1/Y`), `inverse_y_squared` (`1/Y^2`), or `inverse_x_squared` (`1/X^2`). Weights use observed X and Y. `inverse_y` and `inverse_y_squared` need `Y > 0`; `inverse_x_squared` needs `X != 0`. Rows with an undefined, non-finite, or non-positive weight are excluded for that Y column, counted in `weighted_out_pairs`, and described in a note.
- `ci_method` (default `"wald"`): parameter confidence interval method, either `wald` (symmetric `estimate +/- t * SE`) or `profile` (profile likelihood as described below). The choice is echoed in `result.params`. It applies to separate and global fits.

All options are explicit and echoed in `result.params`. Resolved starting values are echoed in each fit for every parameter, including fixed values. Initial values must name every free parameter, must not name fixed parameters, must be finite, and must lie within explicit bounds. Unknown names, invalid bounds, non-finite or more than 20 interpolation targets, unknown weight choices, and fixed/bound conflicts return HTTP 422.

## Computed values

- Weighted nonlinear least-squares fit using `scipy.optimize.least_squares` with a trust-region reflective algorithm and tight tolerances. The residual vector is `sqrt(w_i) * (y_i - f(x_i; theta))`, so the optimizer minimizes `sum(w_i * (y_i - f(x_i; theta))^2)`. With `weight_by = "none"` all weights are `1`. Bounds are passed to the same optimizer.
- `parameter_count` is the total number of equation parameters. `fitted_parameter_count` is the number of free parameters (total minus fixed).
- Parameter table: estimate, standard error, t statistic, p-value, confidence interval at `confidence_level` using `ci_method`, and a `fixed` flag.
- Fixed parameters keep their value as the estimate, have `fixed = true`, and have `null` standard error, t statistic, p-value, and confidence interval. They do not count as fitted parameters. If all parameters are fixed, no optimization runs and a note says so.
- When a free parameter estimate is at a lower or upper bound, the fit stays available with the usual Wald standard error and confidence interval, and a note says the interval does not account for the bound.
- Residual degrees of freedom (`n - fitted_parameter_count`, using fitted rows after weight exclusions), weighted R squared `1 - WRSS/WTSS` with `WRSS = sum(w_i e_i^2)` and weighted mean `sum(w_i y_i)/sum(w_i)`, adjusted R squared, weighted residual standard error `sqrt(WRSS/df)`, diagnostics residuals in fitted-pair order, and a 100-point fitted curve over the observed X range of fitted rows. With `none`, weighted R squared and residual standard error equal the ordinary values.
- Profile-likelihood intervals (`ci_method = "profile"`) follow base R `confint.nls` and `profile.nls`. For each free parameter, fix it at a trial value `c` and minimize the weighted residual sum of squares `S(c)` over the other free parameters (same bounds and optimizer). With `S_min` at the fit and `s^2 = residual_standard_error^2`, the profile statistic is `tau(c) = sign(c - estimate) * sqrt((S(c) - S_min) / s^2)`. Each endpoint solves `|tau(c)| = t`, where `t = qt((1 + confidence_level)/2, df)`. The backend starts near the Wald endpoint, expands until `|tau| >= t`, and refines the root with Brent's method (tolerance `1e-10`). For global fits, all joint and per-Y free parameters are profiled in the joint model. Fixed parameters keep `null` intervals. If a bound is reached before `|tau| = t`, or a profile fit fails, both limits for that parameter are `null` and the note says `Profile confidence intervals are not available for: <names>.` When the residual standard error or a parameter standard error is zero, the profile limits equal the estimate, as with the Wald interval. Profile intervals use the selected `confidence_level` and do not otherwise change the bands or test statistics.
- `confidence_band`: delta-method confidence limits for the fitted mean curve at the 100 curve grid X values. At each grid point, `yhat +/- t * sqrt(g' C g)`, where `C = s^2 inv(J_w' J_w)` is the weighted fit covariance (`J_w = sqrt(W) J` is the weighted residual Jacobian), `g` is the central-difference gradient of the curve for the fitted parameters, and `t = qt((1 + confidence_level)/2, df)`. Fixed parameters have zero gradient.
- `prediction_band`: delta-method prediction limits for a new single observation at the same 100 curve grid X values. At each grid point, `yhat +/- t * sqrt(s^2 + g' C g)`, where `s^2` is the residual variance (`residual_standard_error^2`) and the other terms are the same as the confidence band. The prediction band is wider than the confidence band. It is empty for weighted fits (`weight_by` other than `none`) and when covariance is missing; the fit note says prediction bands are not available.
- `residual_points`: one point per fitted pair with observed `x`, `fitted`, raw `residual = y - fitted`, and `standardized_residual = sqrt(w_i) * residual / residual_standard_error`. When the residual standard error is zero, the standardized residual is `0`. Diagnostics residuals (Shapiro-Wilk runs test and residual lists) are `sqrt(w_i) * residual`, so weighted fits use weighted residuals for diagnostics.
- `interpolations`: one entry per solution of `curve(X) = target_y`, in input target order and ascending X order for each target. The backend scans 1001 evenly spaced X values over the observed X range, records exact grid hits and sign changes, and refines each sign change with `scipy.optimize.brentq` (tolerance `1e-12`). Multiple roots and targets with no root are supported; targets outside the curve range have no entry. Each entry has `target_y`, `x`, and delta-method `ci_lower`/`ci_upper` for X: `x +/- t * sqrt(g' C g) / |df/dx|`, using the curve gradient `g` over fitted parameters, the fit covariance `C`, central-difference steps `1e-6 * max(1, |value|)`, and the same `t` as parameter intervals. Fixed parameters have zero gradient. The interval is `null` when covariance is missing, the slope `df/dx` is zero, or the interval is not finite. Intervals do not account for parameter bounds.
- If all parameters are fixed or the parameter covariance is singular, `confidence_band` and `prediction_band` are empty and the fit note says bands are not available. Residual points are still reported.
- Residual diagnostics: Shapiro-Wilk normality, a sign-based runs test, and weighted residuals in fitted-pair order.
- Assumption checks for each Y: residual normality and residual independence, using the explicit `alpha`.
- Plain-language summary of each Y column's equation and R squared.
- `residual_plot`: a Plotly figure built in Python for an available fit, with one 2 × 2 block of panels per Y column: standardized residuals against observed X, fitted values, observation order, and normal theoretical quantiles (normal Q-Q). The three residual panels have a dashed zero line; the normal Q-Q panel has a dashed `y = x` reference line. Observation order uses the fitted-point position. The figure is `null` when no fit has residual points. The plotted values are the `standardized_residual` values of `residual_points` (weighted residual divided by the residual standard error). Normal Q-Q theoretical quantiles use base R `qnorm(ppoints(m))`; the golden test compares the plotted traces against R `nls` and `qnorm(ppoints)` values.

## Shared-parameter global fit

When `shared_parameters` is present, the backend fits one joint model across all Y columns. Shared parameters have one estimate for the whole model. Unshared free parameters get one copy per Y column. Fixed parameters stay fixed. A flat `initial_values` map applies the same starting value to each per-Y copy. Without explicit starts, shared parameters use automatic starts from all pooled pairs, and each unshared parameter uses automatic starts from its own Y column's pairs. Bounds apply once to shared parameters and once to each Y copy of unshared parameters.

The result keeps `y_results` empty and adds:

- `global_fit`: the joint fit (`available`, equation fields, total `n`, `y_count`, `parameter_count`, `fitted_parameter_count`, residual df, initial values, fixed and shared parameters, overall R squared, adjusted R squared, residual standard error, and `note`). Overall R squared uses the pooled mean total sum of squares across all valid pairs.
- `global_y_results`: one entry per Y column with counts including `weighted_out_pairs`, X title, unshared initial values, unshared fitted parameters, per-Y weighted R squared around that Y's weighted mean, the fitted curve, per-Y `confidence_band`, `residual_points`, `interpolations`, and per-Y weighted residual diagnostics. Global interpolation roots use that Y column's curve and fitted X range, and its delta-method intervals use the joint parameter vector and joint covariance.
- `global_plot`: a Plotly figure built in Python for an available global fit, with one panel per Y column showing observed points, the fitted curve, the confidence band, and the prediction band when available. It is `null` when no global fit was requested or the fit is unavailable. The figure uses the same curve and observation values as `global_y_results`; the golden test compares the plotted traces against the R `nls` global fixture.
- `residual_plot`: for a global fit, the same four panels per Y column as for separate fits, using each `global_y_results` entry's `residual_points`. The golden test compares the traces against R `nls` and `qnorm(ppoints)` values.

With `weight_by` other than `none`, weights apply per observation across all Y columns using that observation's X and Y. Global `n` counts fitted rows after weight exclusions. Joint parameter layout is shared free parameters first in equation order, then each Y column's unshared free parameters in equation order. The joint weighted residual vector stacks Y columns in table order and fitted-pair order. Standard errors use the joint weighted fit covariance `inv(J_w^T J_w) * sigma^2` with `df = total_n - fitted_parameter_count` and weighted residual variance `sigma^2 = WRSS / df`. Per-Y confidence and prediction bands use that same joint covariance and the gradient over the joint fitted parameters; the gradient entries for other Y columns are zero. Global residual points use the pooled weighted residual standard error.

Safe failures still return per-Y counts and empty diagnostics, with `global_fit.available = false`, `y_results` empty, and a note. A global fit requires at least one valid pair for every Y column and `total_n >= fitted_parameter_count + 1`.

Checks include the per-Y residual normality and independence checks, plus one pooled Shapiro-Wilk normality check over all joint residuals. There is no pooled runs test.

The shared-fit golden fixture is `backend/tests/golden/nonlinear_regression/input_global.csv`, with five R `nls` cases in `expected.json` (`global_cases`): shared slope with separate intercepts, shared plateau with bounded decay rates, all parameters shared, fixed plateau with shared span, and shared slope with `inverse_y_squared` weighting.

## Safe failures

Failed fits return `available = false` with a plain-language note. No stack trace reaches the user.

- Fewer than `fitted_parameter_count + 1` paired observations after weight exclusions: unavailable with a note stating the minimum count.
- No row has a valid weight (for example all Y values are non-positive with `inverse_y`): unavailable with a note and the excluded-row count.
- X has zero variance: unavailable with a note.
- Invalid fixed values or bounds (unknown names, non-finite values, `lower >= upper`, or bounds on a fixed parameter) return HTTP 422 before fitting.
- Invalid starting values (missing free parameter names, fixed parameters included, non-finite values, or explicit starts outside bounds) return HTTP 422 before fitting.
- Automatic starting values outside explicit bounds: unavailable with a note asking for starting values within the bounds. Automatic starts are not clipped.
- Non-finite trial curve, non-convergence within the iteration limit, or non-finite results: unavailable with a note.
- Zero residual variance: standard errors are zero, t statistics and p-values are `null`, and confidence intervals equal the estimates.
- Poorly determined fit (singular parameter covariance): the fit stays available with parameter estimates, but standard errors, t statistics, p-values, and confidence intervals are `null`, confidence and prediction bands are empty, and a note explains why.
- All parameters fixed: no optimization runs, confidence and prediction bands are empty with a note, and residual points are still reported.

## XY graph

The XY graph family has a `nonlinear` graph type. Without shared parameters it requires one Y column, an explicit `equation`, and one X column. With `shared_parameters` it requires at least two Y columns and uses the global fit. It accepts the same optional `initial_values`, `fixed_values`, `bounds`, `shared_parameters`, `interpolation_y`, and `weight_by` options and uses the same fit computation. A graph draws the fitted curve, its confidence band, its prediction band, and observed points, with standardized residual plots below. A global graph draws these for each Y column in table order and one residual panel per Y column. Failed fits draw no traces and show the safe-failure note. See `docs/graphs/xy.md`.

## Validation and reference

Values are checked against base R 4.6.2 `nls` with explicit starting values and `summary(nls)` for parameter estimates, standard errors, t statistics, and p-values. Fixed-parameter cases use a reduced R formula with the fixed value substituted. Bounded cases use `nls(..., algorithm = "port", lower = ..., upper = ...)`. Weighted cases use `nls(..., weights = w)` with weights computed from observed X or Y; rows with undefined weights are excluded before fitting. Confidence intervals use the Wald interval `estimate +/- qt((1 + confidence_level)/2, n - p) * SE`, where `p` is the fitted parameter count. Weighted R squared, adjusted R squared, residual standard error, and fitted curve use base R formulas and `predict`. Confidence bands use weighted `vcov(fit)` and a central-difference gradient with relative step `1e-6 * max(1, |theta|)` in both R and Python. Residual points use raw residual `y - fitted` and standardized residuals `sqrt(w) * residual / weighted residual standard error`; diagnostics residuals and `shapiro.test` use `sqrt(w) * residual` (base R `nls` residuals are raw). Interpolated roots use a 1001-point scan plus base R `uniroot` (tolerance `1e-12`); interpolation intervals use the delta-method formula with weighted `vcov(fit)` and central-difference steps in X and theta. Residual normality uses `shapiro.test`; residual independence uses the same base R sign-based runs-test formula as the linear regression fixtures.

The golden fixture lives in `backend/tests/golden/nonlinear_regression/` and covers all 20 equations with one noisy data set each, plus fixed parameters, interior bounds, an active bound, fixed plus bounds, all parameters fixed, weighted cases for `inverse_y`, `inverse_y_squared`, and `inverse_x_squared` (including excluded rows), and five profile-likelihood cases (`linear`, `one_phase_decay`, `logistic_growth`, `one_phase_decay` with fixed `Plateau`, and weighted `linear`) plus two profile global cases. Profile limits are compared against base R `confint(fit, parm, level)`. Unit and API tests also cover X-domain exclusions (`X <= 0` for `power` and `logarithmic`, `X = 0` for `inverse_x`) and guarded evaluation for extreme values and zero denominators. Selected cases and all five global cases include explicit `interpolation_y` targets, including a two-root Gaussian case and an all-fixed case with no interval; global weighted coverage adds an `inverse_y_squared` case. Because R `nls` and SciPy use different iterative steps, golden comparisons allow 1e-4 relative tolerance (1e-5 absolute) for estimates, standard errors, confidence intervals, residuals, curve values, and residual points, 2e-4 relative tolerance for confidence and prediction band limits and interpolation intervals, 1e-5 relative tolerance for interpolation X values, and 1e-3 relative tolerance (2e-4 absolute) for t statistics and p-values. Standardized residuals allow 1e-3 absolute tolerance. Profile-likelihood intervals allow 1e-3 relative tolerance (1e-4 absolute) because R interpolates a spline through profile points. Unit and API tests cover auto starting values, explicit starting values, fixed parameters, bounds, active-bound notes, safe failures, option echo, missing and non-numeric counts, weighted fits, weight exclusions, confidence and prediction bands, Wald and profile confidence intervals, residual points, graph options and settings, and JSON safety.

## Known limitations

- No robust fitting or outlier identification yet. Profile-likelihood intervals stop at parameter bounds and return `null` limits when an endpoint is not reached inside them. Interpolation covers only target Y values inside the observed X range and uses delta-method intervals that ignore parameter bounds. Weighting uses observed-value choices only; user-supplied weights or replicate SD weights are not supported.
- Confidence bands use the delta method (Gauss-Newton linearization); they do not account for parameter bounds. No user-defined equations yet; equations are fixed backend definitions.
- Interpolation targets are limited to 20 values per request, and repeated targets produce repeated result entries.
