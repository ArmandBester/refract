# Cox proportional-hazards regression

Cox regression on Survival tables, with an explicit ties method and a
proportional-hazards score test.

Reference implementation: R 4.6.2 with `survival` 3.8.13 (`coxph` with
`ties = "efron"` or `"breslow"`, and `cox.zph(transform = "km")`). Golden
fixture: `backend/tests/golden/cox/` with `generate.R`.

## Table layout and predictors

The first column must be `time` and the second must be `event`. Columns after
the event column may be:

- at most one `group` column (optional)
- any number of `covariate` columns

Blank group cells join a group named `All`. Blank covariate cells exclude the
row from the Cox model. Rows with a blank time or event are ignored, and rows
with time `0` are excluded, matching the Kaplan-Meier analysis.

A group column is always categorical. A covariate column is numeric when every
non-blank value in the used rows is a finite number; otherwise it is
categorical. Categorical predictors use the first-seen level as the reference
level. All levels and reference levels are echoed in `predictors`. The
Kaplan-Meier analysis ignores covariate columns.

Rows with a missing value in any covariate are excluded listwise. The result
reports `n_subjects`, `n_events`, `n_excluded`, and notes for each exclusion
reason.

## Parameters

| Parameter | Default | Constraints | Meaning |
| --- | --- | --- | --- |
| `alpha` | `0.05` | `0 < x < 1` | Rejection threshold for summary decisions |
| `confidence_level` | `0.95` | `0 < x < 1` | Confidence level for hazard-ratio intervals |
| `ties` | `"efron"` | `"efron"` or `"breslow"` | Handling of tied event times |

All options are echoed in the result.

## Model and result

For coefficients `beta`, the partial log-likelihood uses Efron or Breslow
handling at tied event times. The fit uses Newton-Raphson and reports:

- one coefficient per numeric predictor or non-reference categorical level:
  log hazard ratio, standard error, Wald z, two-sided p-value, hazard ratio
  `exp(beta)`, and log-normal confidence limits
  `exp(beta +/- z * SE)` at `confidence_level`
- overall likelihood-ratio test `2 * (loglik - null_loglik)` with
  `df = number of coefficients`
- fitted and null log-likelihood and `AIC = -2 * loglik + 2 * df`

Categorical coefficient rows use labels such as `Group: B vs A` for reference
level `A`.

## Proportional-hazards test

The model adds the time-interaction contrast `x * g(t)` and computes the score
test at the fitted coefficients, matching R `cox.zph(fit, transform = "km")`:

- `g(t)` is the centered Kaplan-Meier transform `1 - S(t-)`, where `S(t-)` is
  the pooled left-continuous Kaplan-Meier survival estimate before each event
  time.
- For each event time, the observed-minus-expected covariate vector and risk-set
  covariance matrix are accumulated with the fitted Cox weights and the chosen
  ties method.
- Per-term tests use the term's coefficient columns and report chi-square, df,
  and p-value. The global test uses all coefficient columns and has
  `df = number of coefficients`.

The PH test is unavailable when its score matrix is singular or non-finite. The
main Cox fit can still be available in that case.

The Newton steps, the information-matrix inverse, and the PH quadratic forms use
the shared SVD helpers in `app/stats/stable_linear_algebra.py`. A square matrix
is treated as rank deficient when its smallest singular value is at or below
`max(rows, columns) * machine_epsilon * largest_singular_value`. Near-collinear
covariates above this threshold keep finite standard errors; this is checked by
an R golden case (`near_collinear.csv`).

## Unavailable cases and checks

- No group or covariate column: `Cox regression needs at least one group or covariate column.`
- No events: `Cox regression needs at least one event.`
- A categorical predictor with fewer than two levels:
  `Cox regression needs each categorical predictor to have at least two levels.`
- A singular or non-finite fit, or non-finite hazard-ratio interval:
  `Cox regression could not be computed for these data.`
- Unavailable PH test:
  `The proportional-hazards test could not be computed for these data.`, or
  `The proportional-hazards test needs a fitted Cox model.` when the fit is unavailable.

The assumption checklist covers complete observations, observed events,
predictors, proportional hazards (global test at `alpha`), and independent
subjects (cannot be verified automatically).

## Known differences and limits

- The reference level is the first-seen level for now. There is no separate
  reference-level option yet.
- Blank group cells join `All`; there is no missing-group exclusion.
- Categorical classification is based on whether every non-blank covariate value
  parses as a finite number. A numeric level code intended as categorical must
  be stored as text.
- Strata, left truncation, robust or cluster variance, weights, penalized terms,
  and time-varying coefficients beyond the PH score test are not included.
- The PH test uses the default KM transform only. Other `cox.zph` transforms
  are not exposed.
- Rows with time `0` are excluded, matching the Kaplan-Meier slice.

## API

- `POST /api/tables/{table_id}/analyses/cox`
- Saved analysis key: `cox`
- Async job analysis key: `cox`

Backend modules: `app/stats/cox.py`, `app/stats/cox_fit.py`,
`app/stats/cox_models.py`, `app/stats/cox_checks.py`, and
`app/stats/cox_summary.py`.
