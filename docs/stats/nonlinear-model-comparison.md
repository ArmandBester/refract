# Nonlinear model comparison

## Scope

This analysis is available for XY tables with exactly one X column and at least one Y column. Each Y column is analyzed separately. Model A and model B are explicit model specifications with an equation, optional custom equation, optional initial values, optional fixed values, and optional bounds. Each model can use a built-in equation or a user-defined equation; mixed and custom/custom comparisons are supported. Missing or non-numeric X/Y pairs are excluded for that Y column and counted in `n_pairs`, `missing_pairs`, and `non_numeric_pairs`. Rows with an undefined weight under the shared `weight_by` choice are excluded and counted in `weighted_out_pairs`.

Global shared-parameter model comparison is a separate analysis (`docs/stats/global-nonlinear-model-comparison.md`). Prediction intervals and interpolation are not part of this analysis. Each fitted model includes its observed points and fitted curve for the result plot.

## Parameters

- `model_a` (required): `{equation, initial_values, fixed_values, bounds, custom_equation}`.
- `model_b` (required): `{equation, initial_values, fixed_values, bounds, custom_equation}`.
  - `custom_equation` is required when `equation` is `"custom"`, with `{expression, parameters}` following the safe expression rules in `docs/stats/safe-equations.md`. It must be `null` when `equation` is built in.
- `nested` (default `"none"`): `"none"`, `"a_in_b"`, or `"b_in_a"`.
  - `"a_in_b"` means model A is the reduced model and is nested inside model B.
  - `"b_in_a"` means model B is the reduced model and is nested inside model A.
  - `"none"` means no extra sum-of-squares F test is reported.
- `weight_by` (default `"none"`): one shared weighting choice for both models. Choices are `none`, `inverse_y` (`1/Y`), `inverse_y_squared` (`1/Y^2`), and `inverse_x_squared` (`1/X^2`). One shared choice keeps both models on the same rows and weights.
- `confidence_level` (default `0.95`): confidence level for parameter confidence intervals.
- `alpha` (default `0.05`): significance level for assumption checks.

Both model specifications use the same validation as nonlinear regression: equations must be known; custom equations require `custom_equation` with a valid safe expression and parameters; custom equations require initial values for every free parameter; fixed and bound names must be equation parameters (custom parameter names for custom equations); fixed values must be finite; bounds must have `lower < upper` and must not be set on fixed parameters; initial values must name every free parameter once, must not name fixed parameters, must be finite, and must lie inside explicit bounds. Unknown names and invalid bounds return HTTP 422.

When `nested` is not `"none"`, the reduced model must have fewer fitted parameters than the full model (fitted parameter count is equation parameter count minus fixed parameter count). A conflicting relation returns HTTP 422. The backend does not prove that the equations are mathematically nested; the user must declare the relation explicitly.

All options are explicit and echoed in `result.params`.

## Computed values

Both models are fitted with the same nonlinear least-squares engine as nonlinear regression, using the same confidence level and weighting. For each Y column, the result reports for model A and model B:

- `available`, equation key/label/formula, `n`, `parameter_count`, `fitted_parameter_count`, residual degrees of freedom, and resolved initial values. A custom equation has key `custom`, label `user-defined equation`, and formula `Y = <expression>`.
- Parameter table: estimate, standard error, t statistic, p-value, confidence interval at `confidence_level`, and a `fixed` flag.
- `observations`: valid X-Y pairs used by the fit (after weighting exclusions) as `{x, y}` points. `curve`: 100 equally spaced points over the observed X range with the fitted curve values. `residual_points`: one point per fitted pair with observed `x`, `fitted`, raw `residual = y - fitted`, and `standardized_residual = sqrt(w) * residual / residual_standard_error`.
- Weighted residual sum of squares `rss = sum(w_i * (y_i - fitted_i)^2)`, weighted R squared around the weighted mean (tiny negative rounding values clamped to `0`; larger negative values are kept), adjusted R squared, and weighted residual standard error.
- `aic` and `aicc` with the base R `AIC(fit)` convention for Gaussian `nls`: R counts the residual variance as one parameter, so `K = fitted_parameter_count + 1`. The base R `logLik.nls` formula uses weighted residuals and the sum of log weights:

  `AIC = n * (log(2*pi) + 1 - log(n) - sum(log(w_i)) / n + log(WRSS)) + 2*K`

  `AICc = AIC + 2*K*(K+1) / (n - K - 1)`

  `AIC` is reported when `WRSS > 0` and finite. `AICc` is reported only when `n > K + 1`; otherwise `aicc` is `null` and the model note says why. A zero or non-finite `WRSS` makes both `aic` and `aicc` `null` with a note.
- `note`: fit failure, fixed/bound/weight notes, and any AICc note. A fit at a bound keeps its usual Wald interval and adds a note, like nonlinear regression.

### AICc comparison

When both models have finite `AICc` values:

- `delta_aicc_a = AICc_A - min(AICc_A, AICc_B)` and `delta_aicc_b = AICc_B - min(AICc_A, AICc_B)`.
- `akaike_weight_a = exp(-0.5 * delta_aicc_a) / (exp(-0.5 * delta_aicc_a) + exp(-0.5 * delta_aicc_b))`, and similarly for B. The two weights sum to 1.
- `preferred` is `"a"` when `AICc_A < AICc_B`, `"b"` when `AICc_B < AICc_A`, and `"tie"` when they are equal.

When either model is unavailable or its `AICc` is not finite, `aicc_comparison.available` is false, all numeric comparison fields are `null`, and `note` says which model is missing.

### Extra sum-of-squares F test

The F test is reported only for an explicit nested relation. Let `reduced` be the model selected by `nested` and `full` the other model:

- `df_numerator = k_full - k_reduced`
- `df_denominator = n - k_full`
- `F = ((RSS_reduced - RSS_full) / df_numerator) / (RSS_full / df_denominator)`
- `p_value = F upper-tail probability` using SciPy `stats.f.sf` and base R `pf(F, df1, df2, lower.tail = FALSE)`.

The test is unavailable with a note when `nested = "none"`, either model is unavailable, the models use different observation counts, RSS is not finite, degrees of freedom are not positive, the full model has zero RSS, or `RSS_reduced < RSS_full`. Equal positive RSS gives `F = 0` and `p = 1`.

### Other result fields

- Per Y counts: `n_pairs`, `missing_pairs`, `non_numeric_pairs`, `weighted_out_pairs`.
- Per Y `observations` (observed X/Y points once per Y column), `model_a`, `model_b`, `aicc_comparison`, and `extra_sum_of_squares_f`. Each model result also includes its 100-point fitted `curve` and its `residual_points`.
- Assumption checks for each Y and each model: residual normality (Shapiro-Wilk) and residual independence (sign runs test) using weighted residuals and the explicit `alpha`. Unavailable fits return `not_applicable` checks.
- Plain-language `summary` per Y with AICc values, preferred model, and nested F result when available.
- `plot`: a Plotly figure built in Python with one panel per Y column showing observed points and both fitted model curves (model A and model B, with explicit colors). A failed model is omitted from its panel; `plot` is `null` when both models have no curve.
- `residual_plot`: a Plotly figure built in Python with one 2 × 2 block of panels per Y column: standardized residuals against observed X, fitted values, observation order, and normal theoretical quantiles (normal Q-Q). Both models are overlaid in the same four panels per Y column with their curve colors (model A `#2f6f9f`, model B `#b23a48`). The three residual panels have a dashed zero line; the normal Q-Q panel has a dashed `y = x` reference line. Observation order uses each model's fitted-point position. A failed model is omitted; `residual_plot` is `null` when no model has residual points. Normal Q-Q theoretical quantiles use base R `qnorm(ppoints(m))`. The golden test compares the traces against R `nls` and `qnorm(ppoints)` values.

If one model fails, the other model result stays available. Comparison fields are unavailable with notes. The result is strict JSON: non-finite values are replaced by `null` with notes.

## R validation

Golden fixture: `backend/tests/golden/nonlinear_model_comparison/` with base R `generate.R`, committed `expected.json`, and `test_nonlinear_model_comparison_golden.py`. R computes fits with `nls` (custom expressions are substituted as R formulas, fixed parameters use reduced formulas, and bounds use `algorithm = "port"`), `AIC(fit)` for AIC, `AICc = AIC + 2*K*(K+1)/(n-K-1)` with `K = length(coef(fit)) + 1`, and `pf` for the nested F p-value. Ten cases cover nested `a_in_b` and `b_in_a`, non-nested AICc-only comparison, bounded and fixed specifications, weighted nested comparison with `nls(..., weights = w)`, AICc unavailable for small `n`, multiple Y columns with a missing pair, custom versus built-in nested comparison, custom versus custom weighted comparison, and custom bounds. The fixture also checks per-Y observations, per-model fitted curves from R `predict`, and per-model residual points computed in R from the fitted values, raw residuals, weights, and residual standard error. Golden tests compare the result plot and residual plot traces against those R values, including residual order and normal Q-Q coordinates from R `qnorm(ppoints)`.

Known differences and conventions:

- Matching base R `AIC(fit)` means residual variance counts as one parameter in `K`; textbook formulas that exclude variance differ in absolute AIC/AICc and in the AICc correction.
- R `nls` lacks bounds natively, so bounded cases use `algorithm = "port"` as in the nonlinear regression fixture; fixed parameters substitute constants into the reduced formula.
- The F test assumes the declared nesting is true and that both models use the same rows and weights. Only fitted-parameter counts, rows, and RSS ordering are checked mechanically.
- Weighted AIC follows R's `logLik.nls` formula with weighted residuals and `sum(log(w))`.
- Model comparison runs separate fits per Y column. Shared-parameter global comparison is a separate analysis (`docs/stats/global-nonlinear-model-comparison.md`) that also supports custom equations.

## API

`POST /api/tables/{table_id}/analyses/nonlinear-model-comparison`

The JSON body is required and validates as `NonlinearModelComparisonParams`. Missing or unowned tables return 404. Invalid parameters return 422. Non-XY tables, tables with other than one X column, and tables with no Y column return 422 with a plain-language detail.
