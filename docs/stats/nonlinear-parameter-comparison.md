# Nonlinear parameter comparison between two datasets

## Scope

This analysis compares one fitted parameter from two separate nonlinear fits with
the same equation. It is available for XY tables with exactly one X column and
exactly two Y columns. Dataset A is the first Y column and dataset B is the second.
Missing or non-numeric X/Y pairs are excluded per dataset and counted in
`n_pairs`, `missing_pairs`, and `non_numeric_pairs`.

This is different from global nonlinear model comparison. Global comparison fits
a shared model and a separate model to answer whether parameters differ, using an
extra sum-of-squares F test or AICc. This analysis fits the two datasets separately
and compares the two best-fit values with a t test.

## Parameters

- `equation` (required): a known nonlinear equation key.
- `parameter` (required): the parameter to compare. It must be a free parameter of
  the selected equation and must not be fixed.
- `fixed_values` (optional): fixed parameters used for both dataset fits.
- `bounds` (optional): parameter bounds used for both dataset fits.
- `confidence_level` (default `0.95`): confidence level for the parameter
  confidence interval of the difference.
- `alpha` (default `0.05`): significance level for the per-dataset residual
  assumption checks.

Fixed values and bounds use the same validation as nonlinear regression. Unknown
parameters, unknown fixed or bound names, bounds with `lower >= upper`, bounds on
fixed parameters, and a compared parameter that is fixed return HTTP 422. All
options are explicit and echoed in `result.params`.

## Computed values

Each Y column is fitted separately with the nonlinear regression engine using
ordinary least squares, automatic starting values, Wald standard errors, and the
explicit `fixed_values`, `bounds`, and `confidence_level`. Dataset results include
the pair counts, the full nonlinear fit result (available flag, formula, n,
parameter table, R squared, curve, bands, residual points, note), residual
diagnostics, and per-dataset normality and independence checks at `alpha`. Prediction
bands are included by the shared fit result; weighting, ROUT, shared parameters,
profile intervals, and interpolation are not part of this analysis.

The comparison uses the t-test approach in GraphPad Prism FAQ 1765, "Comparing fits
to two sets of data (same equation)". With `estimate_A` and `estimate_B` for the
selected parameter and their Wald standard errors `SE_A` and `SE_B`:

- `difference = estimate_A - estimate_B`.
- `standard_error_difference = sqrt(SE_A^2 + SE_B^2)`.
- `df_a` and `df_b` are the residual degrees of freedom of the two fits.
- `df = df_a + df_b`.
- `t = difference / standard_error_difference`.
- `p_value = 2 * P(T > |t|)` for a t distribution with `df` degrees of freedom.
- `ci_lower = difference - t_critical * standard_error_difference` and
  `ci_upper = difference + t_critical * standard_error_difference`, where
  `t_critical = qt((1 + confidence_level) / 2, df)`.

The available comparison always carries this note: "This t test uses
SE_difference = sqrt(SE_A^2 + SE_B^2) and df = df_A + df_B; it assumes similar
residual variance and sample sizes." This follows the Prism FAQ, which says not to
rely on the calculation if the sample sizes are very different.

The comparison is unavailable with a note when either fit is unavailable, the
selected parameter lacks a positive finite standard error in one or both fits, the
degrees of freedom are not positive, or a result is not finite. In that case all
comparison numbers are `null`. The fits themselves remain available.

The result includes a plain-language summary with both estimates, the difference,
its confidence interval, `t(df)`, and the p-value, or a plain note when the
comparison is unavailable.

## Reference and validation

The method follows GraphPad Prism FAQ 1765:
https://www.graphpad.com/support/faq/comparing-fits-to-two-sets-of-data-same-equation

Golden values are in `backend/tests/golden/nonlinear_parameter_comparison/`. The
base R script `generate.R` fits each dataset with `nls()` (reduced formulas for
fixed parameters and `algorithm = "port"` for bounds) and computes the difference,
standard error, t statistic, sum of degrees of freedom, p-value with `pt`, and
confidence interval with `qt` directly in base R. Five cases cover a significant
linear slope difference, a non-significant linear intercept difference with a 90%
confidence level, a one-phase decay rate difference with one missing pair, a decay
rate with fixed `Plateau = 5`, and a bounded linear slope. Golden tolerances are
`1e-4` relative (or `1e-5` absolute) for estimates, `1e-3` relative (or `2e-4`
absolute) for standard errors, differences, and interval limits, and `2e-3`
relative (or `5e-4` absolute) for t statistics and p-values.

## Known limitations

- Exactly two Y columns are supported. There is no comparison across different
  tables, across three or more datasets, or for several parameters at once.
- Only unweighted ordinary least squares fits with automatic starting values and
  Wald standard errors are supported.
- The t test compares two separate fits and assumes similar residual variance and
  sample sizes. It does not use a Welch-Satterthwaite correction.
- Only the difference `A - B` is reported, not the ratio.
- No new graph type is added; the result view shows the comparison and both fits.
- The normal residual checks per dataset use the residuals from the final fits.

## API

`POST /api/tables/{table_id}/analyses/nonlinear-parameter-comparison`

The JSON body is required and validates as `NonlinearParameterComparisonParams`.
Missing or unowned tables return 404. Invalid parameters return 422. Non-XY
tables, tables with other than one X column, and tables with other than two Y
columns return 422 with a plain-language detail.
