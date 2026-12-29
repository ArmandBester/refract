# Poisson regression

Poisson regression on Multiple variables tables, with a non-negative count outcome,
explicit categorical reference levels, and a log link.

Reference implementation: base R 4.6.2 `glm(family = poisson())` and statsmodels
0.15.0 `GLM(family=Poisson())`. Golden fixture: `backend/tests/golden/poisson_regression/`
with `generate.R`. The golden test checks the pure Python result against the R
`expected.json` fixture and against a statsmodels Poisson fit on the same encoded
design matrix.

## Table layout and selection

The analysis runs only on `multiple_variables` tables, where every column has role
`value`. Parameters select:

- `outcome_column`: zero-based index of the non-negative count outcome column
- `predictor_columns`: non-empty list of zero-based predictor column indices
- `reference_levels`: list of `{column_index, level}` entries for categorical predictors

Columns cannot repeat, and the outcome column cannot also be a predictor.

Rows with a missing outcome or predictor value (blank or whitespace only) are
excluded listwise. `n_rows_used`, `n_rows_excluded`, `total_count`, and
`zero_count` are reported.

The outcome must contain non-negative finite numbers in the used rows. A predictor
column is numeric when every non-missing value in the used rows parses as a
finite number. Otherwise it is categorical. Categorical predictor levels are
sorted text values. Categorical predictors use treatment coding: one coefficient
per non-reference level, compared with the chosen reference level. Every
categorical predictor needs an explicit reference level; a reference level for a
numeric predictor or the outcome is rejected. All levels and reference levels are
echoed in `predictors`. The result terms use labels such as `Group: A vs B` for
reference level `B`.

## Parameters

| Parameter | Default | Constraints | Meaning |
| --- | --- | --- | --- |
| `outcome_column` | required | index in table | Non-negative count outcome column |
| `predictor_columns` | required | non-empty list of indices | Predictor columns |
| `reference_levels` | `[]` | list of `{column_index, level}` | Reference level for each categorical predictor |
| `confidence_level` | `0.95` | `0 < x < 1` | Confidence level for coefficient and rate-ratio intervals |
| `alpha` | `0.05` | `0 < x < 1` | Rejection threshold for the summary likelihood-ratio decision |

All options are echoed in `params`.

## Model and result

The model includes an intercept and is fitted by maximum likelihood with the
statsmodels Poisson GLM solver (`maxiter = 100`, `tol = 1e-12`).

For each coefficient, the result reports the log rate ratio estimate, standard
error, Wald `z = estimate / SE`, two-sided p-value `2 * (1 - Phi(|z|))`, and
confidence limits `estimate +/- z_(1 - alpha_ci/2) * SE` at `confidence_level`.
It also reports the incidence rate ratio `exp(estimate)` and its confidence
limits `exp(ci_lower)` and `exp(ci_upper)`.

The fit summary reports:

- `log_likelihood` and `null_log_likelihood`
- `null_deviance` and `residual_deviance`
- `aic = -2 * log_likelihood + 2 * number_of_parameters` (including intercept)
- `mcfadden_r2 = 1 - log_likelihood / null_log_likelihood`
- overall likelihood-ratio test `2 * (log_likelihood - null_log_likelihood)` with
  `df = number_of_parameters - 1` and chi-square p-value
- `residual_degrees_of_freedom = n_rows_used - number_of_parameters`

## Unavailable cases and checks

An input error (HTTP 422) is returned for:

- a table that is not `multiple_variables`, or a column with a role other than `value`
- out-of-range or repeated column indices, an empty predictor list, or the outcome
  used as a predictor
- an outcome that contains a non-numeric, negative, or non-finite value
- a missing or blank reference level for a categorical predictor
- a duplicate or unused reference level column, or a level that is not in the data
- a reference level given for a numeric predictor or the outcome
- no complete rows

An unavailable result with a note is returned for:

- fewer than `parameters + 1` complete rows
- a categorical predictor with fewer than two levels
- an outcome total of zero
- collinear predictors
- a fit that does not converge, is non-finite, or has a non-positive fitted mean

The assumption checklist covers complete observations, the non-negative outcome,
a positive outcome total, reference levels, counts per predictor coefficient
(warning below 10 total counts per coefficient), overdispersion (warning when
residual deviance divided by residual degrees of freedom exceeds 1.5; not
applicable when the model is unavailable), convergence, and independent
observations (cannot be verified automatically).

## Known differences and limits

- The model is unweighted, has an intercept, and has no interaction terms,
  regularization, offsets, robust variance, or exposure time.
- Missing values are handled by listwise exclusion only.
- Column type detection is automatic: a numeric column intended as categorical
  must contain at least one text value.
- Stata-style or other coding schemes are not offered; predictors use treatment
  coding against the chosen reference level.
- R `glm` and statsmodels Poisson GLM converge slightly differently. Golden
  comparisons use `rel = 1e-5`, `abs = 1e-7` against R; statsmodels comparisons
  use `rel = 1e-5`, `abs = 1e-7` as well.
- Overdispersion is reported as a warning only; the fitted model remains a
  standard Poisson model.

## API

- `POST /api/tables/{table_id}/analyses/poisson-regression`
- Saved analysis key: `poisson-regression`
- Async job analysis key: `poisson-regression`

Backend modules: `app/stats/poisson_regression.py`,
`app/stats/poisson_regression_fit.py`, `app/stats/poisson_regression_models.py`,
`app/stats/poisson_regression_checks.py`, and
`app/stats/poisson_regression_summary.py`.
