# Survival analysis

Kaplan-Meier survival curves and the log-rank test for Survival tables.

Reference implementation: R 4.x `survival` package (`survfit` with
`conf.type = "log"` and `survdiff` with `rho = 0`). Golden fixture:
`backend/tests/golden/survival/` with `generate.R`.

## Table layout

- A Survival table has a `time` column first and an `event` column second.
- An optional third `group` column splits subjects into groups.
- Time must be a non-negative number. Event must be `1` (event) or `0`
  (censored).
- Cells that are blank are allowed. A row with a blank time or blank event is
  ignored and counted as a missing row.
- A blank group cell joins one group named `All`. Groups appear in first-seen
  order.
- Rows with time `0` are accepted and excluded from the analysis, with a note.
  R `survfit` keeps them; this is a known difference.

## Parameters

| Parameter | Default | Constraints | Meaning |
| --- | --- | --- | --- |
| `alpha` | `0.05` | `0 < x < 1` | Rejection threshold for the log-rank summary |
| `confidence_level` | `0.95` | `0 < x < 1` | Confidence level for survival and median intervals |

All options are echoed in the result.

## Kaplan-Meier

For each group at each distinct observed time `t`:

- `n_at_risk` is the number of subjects with time `>= t`.
- `events` counts subjects with time `= t` and event `1`.
- `censored` counts subjects with time `= t` and event `0`.
- `S(t) = S(t-) * (1 - events / n_at_risk)` when `events > 0`.
- Greenwood standard error: `se(S) = S * sqrt(sum(events / (n_at_risk * (n_at_risk - events))))`.
- Log confidence interval (`conf.type = "log"`):
  `S * exp(-z * se / S)` to `min(1, S * exp(z * se / S))`.
- When `S = 0`, or when the last event removes everyone at risk, the standard
  error and interval are `null`.
- Median survival is the first time where `S <= 0.5`. When `S` is exactly `0.5`,
  it is averaged with the next time where `S < 0.5`, matching
  `survival:::survmean`.
- Median confidence limits use the first time where the lower and upper bounds
  reach `0.5`; a limit is `null` when the bound never reaches `0.5`.
- Restricted mean survival time (RMST) is the area under the curve from `0` to
  the largest observed time across all groups (`tau`), keeping the last
  survival value when a group has no later observation. This matches the
  `rmean` column of `summary(survfit, rmean = tau)`.

## Log-rank test

At each distinct event time across all groups:

- `n` is the total number at risk and `d` is the total number of events.
- `p_g = n_g / n` is the at-risk proportion for group `g`.
- Expected events add `d * p_g`.
- The covariance matrix adds `d * (n - d) / (n - 1) * (diag(p) - p p^T)` when
  `n > 1`.

The test statistic is `(O - E) V^{-1} (O - E)` on the first `g - 1` groups,
with `g - 1` degrees of freedom and a chi-square p-value. The test is
unavailable when there is only one group, when no events occur, or when the
covariance matrix is singular. It never reports a negative statistic.

## Diagnostics and checks

- Numeric data: time values are non-negative and event values are 0 or 1.
- Complete observations: warns when rows have a missing time or event.
- Events observed: warns when no events occur.
- Groups: notes when only one group is present.
- Independent subjects: cannot be verified automatically.

## Known differences

- Rows with time `0` are excluded with a note; R `survfit` includes them.
- Survival curves are returned as tables only. A Kaplan-Meier graph with censor
  marks is a follow-up slice.
- The log-rank test for trend (`survdiff` trend form) is a follow-up slice.
- Cox proportional hazards is not included yet.

## API

`POST /api/tables/{table_id}/analyses/survival`

Backend modules: `app/stats/survival.py` and `app/stats/survival_models.py`.
