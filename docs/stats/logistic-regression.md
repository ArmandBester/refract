# Logistic regression

Binary logistic regression on Multiple variables tables, with explicit categorical
reference levels, fit with maximum likelihood.

Reference implementation: base R 4.6.2 `glm(family = binomial())` and statsmodels
0.15.0 `Logit`. Golden fixture: `backend/tests/golden/logistic_regression/` with
`generate.R`. The golden test checks the pure Python result against the R
`expected.json` fixture and against a statsmodels `Logit` fit on the same encoded
design matrix.

## Table layout and selection

The analysis runs only on `multiple_variables` tables, where every column has role
`value`. Parameters select:

- `outcome_column`: zero-based index of the binary outcome column
- `predictor_columns`: non-empty list of zero-based predictor column indices
- `reference_levels`: list of `{column_index, level}` entries

Columns cannot repeat, and the outcome column cannot also be a predictor.

Rows with a missing outcome or predictor value (blank or whitespace only) are
excluded listwise. `n_rows_used`, `n_rows_excluded`, `n_events`, and
`n_non_events` are reported.

The outcome is always treated as categorical. It must have exactly two non-missing
levels in the used rows. The chosen outcome reference level is coded 0; the other
level is the event and is coded 1.

A predictor column is numeric when every non-missing value in the used rows parses
as a finite number. Otherwise it is categorical. Categorical predictor levels are
sorted text values. Categorical predictors use treatment coding: one coefficient
per non-reference level, compared with the chosen reference level. Every
categorical column (including the outcome) needs an explicit reference level; a
reference level for a numeric column is rejected. All levels and reference levels
are echoed in `outcome` and `predictors`. The result terms use labels such as
`Group: A vs B` for reference level `B`.

## Parameters

| Parameter | Default | Constraints | Meaning |
| --- | --- | --- | --- |
| `outcome_column` | required | index in table | Binary outcome column |
| `predictor_columns` | required | non-empty list of indices | Predictor columns |
| `reference_levels` | `[]` | list of `{column_index, level}` | Reference level for each categorical selected column |
| `confidence_level` | `0.95` | `0 < x < 1` | Confidence level for coefficient and odds-ratio intervals |
| `alpha` | `0.05` | `0 < x < 1` | Rejection threshold for the summary likelihood-ratio decision |

All options are echoed in `params`.

## Model and result

The model includes an intercept and is fitted by maximum likelihood with the
statsmodels `Logit` Newton solver (`maxiter = 100`, `tol = 1e-12`).

For each coefficient, the result reports the log-odds estimate, standard error,
Wald `z = estimate / SE`, two-sided p-value `2 * (1 - Phi(|z|))`, and confidence
limits `estimate +/- z_(1 - alpha_ci/2) * SE` at `confidence_level`. It also reports
the odds ratio `exp(estimate)` and its confidence limits `exp(ci_lower)` and
`exp(ci_upper)`.

The fit summary reports:

- `log_likelihood` and `null_log_likelihood`
- `null_deviance = -2 * null_log_likelihood` and
  `residual_deviance = -2 * log_likelihood`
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
- an outcome that does not have exactly two levels in the used rows
- a missing, blank, duplicate, unused, or unknown reference level
- a reference level given for a numeric column
- no complete rows

An unavailable result with a note is returned for:

- fewer than `parameters + 1` complete rows
- both outcome levels not present in the complete rows
- a categorical predictor with fewer than two levels
- collinear predictors
- a fit that does not converge, is non-finite, or shows fitted probabilities
  numerically 0 or 1 (possible complete or quasi-complete separation)

The assumption checklist covers complete observations, binary outcome, both
outcome classes observed, reference levels, events per predictor coefficient
(warning below 10 rows in the smaller outcome class per coefficient), convergence
and separation, and independent observations (cannot be verified automatically).

## Known differences and limits

- The model is unweighted, has an intercept, and has no interaction terms,
  regularization, offsets, robust variance, or classification cutoff table.
- Missing values are handled by listwise exclusion only.
- Column type detection is automatic: a numeric column intended as categorical
  must contain at least one text value.
- Stata-style or other coding schemes are not offered; predictors use treatment
  coding against the chosen reference level.
- R `glm` and statsmodels `Logit` converge slightly differently. Golden
  comparisons use `rel = 1e-5`, `abs = 1e-7` against R; statsmodels comparisons
  use `rel = 1e-5`, `abs = 1e-7` as well.

## API

- `POST /api/tables/{table_id}/analyses/logistic-regression`
- Saved analysis key: `logistic-regression`
- Async job analysis key: `logistic-regression`

Backend modules: `app/stats/logistic_regression.py`,
`app/stats/logistic_regression_fit.py`, `app/stats/logistic_regression_models.py`,
`app/stats/logistic_regression_checks.py`, and
`app/stats/logistic_regression_summary.py`.
