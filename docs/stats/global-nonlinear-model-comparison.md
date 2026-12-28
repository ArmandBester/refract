# Global nonlinear model comparison

## Scope

This analysis compares two explicit nonlinear models where each model selects
which parameters are shared across all Y columns. Each model can use a built-in
or user-defined equation; mixed and custom/custom comparisons are supported.
It is available for XY tables with exactly one X column and at least two Y
columns. Missing or non-numeric X/Y pairs are excluded per Y column and counted
in `n_pairs`, `missing_pairs`, and `non_numeric_pairs`. Rows with an undefined
weight under the shared `weight_by` choice are excluded and counted in
`weighted_out_pairs`.

Confidence bands and interpolation are not part of this analysis. Each fitted model reports its observed points, fitted curve, and residual points for the result plots.

## Parameters

- `model_a` (required): `{equation, shared_parameters, initial_values, fixed_values, bounds, custom_equation}`.
- `model_b` (required): `{equation, shared_parameters, initial_values, fixed_values, bounds, custom_equation}`.
  - `custom_equation` is required when `equation` is `"custom"`, with `{expression, parameters}` following the safe expression rules in `docs/stats/safe-equations.md`. It must be `null` when `equation` is built in.
- `shared_parameters` (required list): names of equation parameters shared
  across all Y columns. The list may be empty, which fits every free parameter
  per Y column separately.
- `initial_values` (optional for built-in equations, required for custom
  equations): one value per free parameter name. The same value is used for the
  shared parameter or for every per-Y copy of an unshared parameter. When
  omitted for a built-in equation, automatic starts are used: pooled data for
  shared parameters and each Y column for per-Y parameters.
- `fixed_values` (optional): parameters fixed to one explicit value on every Y
  column. Fixed parameters cannot be shared.
- `bounds` (optional): bound by parameter name and applied to every copy of the
  parameter.
- `nested` (default `"none"`): `"none"`, `"a_in_b"`, or `"b_in_a"`.
- `weight_by` (default `"none"`): one shared weighting choice for both models:
  `none`, `inverse_y`, `inverse_y_squared`, or `inverse_x_squared`.
- `confidence_level` (default `0.95`): confidence level for parameter intervals.
- `alpha` (default `0.05`): significance level for assumption checks.

Model specifications reuse the nonlinear regression validators: equations must
be known; custom equations require `custom_equation` with a valid safe
expression and parameters, and require initial values for every free parameter;
fixed, shared, and bound names must be equation parameters (custom parameter
names for custom equations); fixed values cannot be shared or bounded; initial
values must name every free parameter once and lie inside explicit bounds.
Unknown names and invalid bounds return HTTP 422.

The pooled fitted parameter count is:

`P = S + U * Y`

where `S` is the number of shared free parameters, `U` is the number of
unshared free parameters, and `Y` is the number of Y columns. When `nested` is
not `"none"`, the reduced model must have fewer fitted parameters than the full
model; a conflicting relation returns HTTP 422. The backend does not prove that
the equations are mathematically nested.

All options are explicit and echoed in `result.params`.

## Computed values

Both models are fitted simultaneously across all Y columns by minimizing the
pooled weighted residual sum of squares:

`WRSS = sum over Y columns sum_i w_i * (y_i - f_i)^2`

Let `N` be the total number of paired rows across Y columns, `P` the pooled
fitted parameter count, and `df = N - P`. For each model the result reports:

- `available`, equation key/label/formula, `n` (total paired rows), `y_count`,
  `parameter_count` (equation parameter names), `fitted_parameter_count`,
  residual degrees of freedom, and resolved initial values.
- `parameters`: shared and fixed parameter table. `y_results` contains per-Y counts, per-Y initial values, per-Y free parameter table, per-Y `curve` points (100 grid points over that Y column's observed X range), per-Y R squared, and per-Y residual diagnostics.
- `observations`: one entry per Y column with the weighted-in observed X/Y `points` shared by both models.
- Parameter table entries: estimate, standard error from
  `inv(J'J) * WRSS / df` with weighted Jacobian `J`, t statistic, p-value,
  confidence interval at `confidence_level`, and a `fixed` flag. The inverse uses
  the SVD `J = U S V^T` as `V S^-2 V^T`, so near-collinear fits above the rank
  threshold keep finite positive standard errors.
- Weighted pooled RSS, pooled weighted R squared around the weighted mean
  (tiny negative rounding values clamped to `0`; larger negative values are
  kept), adjusted R squared, and residual standard error. Per-Y R squared uses
  the same clamp.
- `aic` and `aicc` using the same base R `AIC(fit)` convention as nonlinear
  model comparison: `K = fitted_parameter_count + 1` and

  `AIC = N * (log(2*pi) + 1 - log(N) - sum(log(w_i)) / N + log(WRSS)) + 2*K`

  `AICc = AIC + 2*K*(K+1) / (N - K - 1)`

  `AICc` is reported only when `N > K + 1`; otherwise it is `null` with a note.
- `note`: fit failure, fixed/bound/weight notes, and AICc notes. A fit at a
  bound keeps its usual Wald interval and adds a note.
- `y_results`: per-Y counts, resolved per-Y starts, per-Y free parameter table,
  per-Y `curve`, per-Y `residual_points` (observed `x`, `fitted`, raw `residual = y - fitted`, and `standardized_residual = sqrt(w) * residual / residual_standard_error` using the model's pooled residual standard error), per-Y R squared, and weighted residual diagnostics.

### AICc comparison and nested F test

The comparison fields reuse the per-Y model comparison rules:

- AICc differences use the minimum AICc; Akaike weights are
  `exp(-0.5 * delta) / sum(exp(-0.5 * delta))`; `preferred` is `"a"`, `"b"`, or
  `"tie"`.
- The nested extra sum-of-squares F test is reported only for an explicit
  nested relation, using pooled `N`, pooled fitted counts, and pooled WRSS:
  `F = ((WRSS_reduced - WRSS_full) / (P_full - P_reduced)) / (WRSS_full / (N - P_full))`.
  The test is unavailable with a note when the relation is `"none"`, a model
  failed, degrees of freedom are not positive, WRSS is not finite, the full
  model has zero WRSS, or the reduced model has a smaller WRSS.
- If either model fails, comparison fields are unavailable with notes while the
  other model result remains available.

### Result plot

`result.plot` is a Plotly figure built in Python with one panel per Y column
showing the observed points and both fitted model curves (model A and model B,
with explicit colors). A failed model is omitted from its panel. The plot is
`null` when no model has a curve. The plotted values use `result.observations`
and the per-Y curves returned in the model results.

### Residual plot

`result.residual_plot` is a Plotly figure built in Python with one 2 × 2 block
of panels per Y column: standardized residuals against observed X, fitted
values, observation order, and normal theoretical quantiles (normal Q-Q). Both
models are overlaid in the same four panels per Y column with their curve
colors (model A `#2f6f9f`, model B `#b23a48`). The three residual panels have a
dashed zero line; the normal Q-Q panel has a dashed `y = x` reference line.
Observation order uses each model's fitted-point position. A failed model is
omitted; the plot is `null` when no model has residual points. The plotted
values are the `standardized_residual` values of the per-Y `residual_points`.
Normal Q-Q theoretical quantiles use base R `qnorm(ppoints(m))`.

### Checks and summary

Assumption checks per model: per-Y residual normality (Shapiro-Wilk) and
residual independence (sign runs test) on weighted residuals, plus one pooled
residual normality check. Unavailable fits return `not_applicable` checks.
The plain-language summary gives model A and B AICc values, preferred model,
and nested F result when available.

## R validation

Golden fixture: `backend/tests/golden/global_nonlinear_model_comparison/` with
base R `generate.R`, committed `expected.json`, and
`test_global_nonlinear_model_comparison_golden.py`. R stacks Y columns into a
long data frame with a group indicator for per-Y parameters, fits with base R
`nls()` (bounds via `algorithm = "port"`), computes `AIC(fit)`, and computes the
pooled F p-value with `pf`. Ten cases cover nested shared-slope versus
separate-slope models in both directions, non-nested different equations,
bounded and fixed specifications, weighted comparison with excluded rows,
missing pairs, AICc unavailable for small `N`, custom versus built-in with
shared and fixed parameters, custom versus custom weighted comparison, and
custom bounds. R computes per-Y observations,
fitted curves with `predict`, and residual points from the fitted values, raw
residuals, weights, and pooled residual standard error. Golden tests compare the
result fields, per-Y residual diagnostics (Shapiro-Wilk statistic and p-value,
sign-runs statistic, expected runs, z, p-value, and weighted residual sequence),
the result plot traces, and the residual plot traces against those values,
including residual order and normal Q-Q coordinates from R `qnorm(ppoints)`.

Known differences and conventions:

- Matching base R `AIC(fit)` means residual variance counts as one parameter in
  `K`; textbook formulas that exclude variance differ in absolute values.
- R `nls` lacks bounds natively, so bounded cases use `algorithm = "port"` as in
  the nonlinear regression fixture; fixed parameters substitute constants into
  the formula.
- The F test assumes the declared nesting is true and that both models use the
  same rows and weights.
- Nonlinear parameter comparison is a separate analysis and also supports
  custom equations.

## API

`POST /api/tables/{table_id}/analyses/global-nonlinear-model-comparison`

The JSON body is required and validates as
`GlobalNonlinearModelComparisonParams`. Missing or unowned tables return 404.
Invalid parameters return 422. Non-XY tables, tables with other than one X
column, and tables with fewer than two Y columns return 422 with a
plain-language detail.
