# Survival analysis

Kaplan-Meier survival curves and the log-rank test for Survival tables.

Reference implementation: R 4.x `survival` package (`survfit` with
`conf.type = "log"` and `survdiff` with `rho = 0`). Golden fixture:
`backend/tests/golden/survival/` with `generate.R`.

The log-rank covariance solve uses the shared SVD helpers in
`app/stats/stable_linear_algebra.py`. A square covariance matrix is treated as
rank deficient when its smallest singular value is at or below
`max(rows, columns) * machine_epsilon * largest_singular_value`. Near-collinear
covariances above this threshold keep a finite statistic; this is checked by an
R golden case (`near_collinear.csv`).

## Table layout

- A Survival table has a `time` column first and an `event` column second.
- Columns after event may include at most one `group` column (optional) and
  any number of `covariate` columns. Kaplan-Meier ignores covariate columns;
  Cox regression uses them (see `docs/stats/cox.md`).
- A `group` column splits subjects into groups.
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
| `trend_scores` | `null` | Object mapping every group name to a finite number, or `null` | Group scores for the log-rank trend test; `null` uses `1, 2, ...` in first-seen group order |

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

## Log-rank trend test

The 1-degree-of-freedom trend test uses group scores `c_g`. When `trend_scores`
is `null`, the scores are `1, 2, ...` in first-seen group order. When
`trend_scores` is an object, it must name every group. The resolved scores are
echoed in `log_rank_trend.scores`.

- `U = sum_g c_g (O_g - E_g)` uses the observed and expected event counts from
the log-rank calculation.
- `Var = c^T V c` uses the log-rank covariance matrix `V`.
- `chi-square = U^2 / Var`, with `df = 1`, and the p-value comes from the
  chi-square tail with 1 degree of freedom.
- Adding a constant to all scores or scaling all scores does not change the
  statistic.
- The test is unavailable when there are fewer than two groups, no events,
  all scores are equal, or the variance term is zero or not finite.
- R `survival::survdiff` has no direct trend mode. The golden generator computes
  the same statistic in R from `survdiff` `$obs`, `$exp`, and `$var` values.

## Kaplan-Meier graph

`compute_survival_graph` builds the figure in Python from the validated survival
result. It has no separate statistical formulas: the curve points are the same
Kaplan-Meier values above, and the golden graph test compares the step
coordinates and censor marks against the R `survfit` fixture.

- Each group is one step curve. The path starts at time 0 with survival 1, then
  moves horizontally to each observed time and vertically to that time's
  survival value.
- Censor marks are short vertical ticks centered on the curve at
  `(time, S(time))` for each point with `censored > 0`. Their half-height is
  `censor_tick_size` in survival units. Ticks are clipped to the range 0 to 1.
- Censor mark traces are not shown in the legend. They have no hover text.
- Confidence bands, when enabled, reuse each Kaplan-Meier point's `ci_lower` and
  `ci_upper` limits and are drawn as a shaded step band per group.
- The at-risk table, when enabled, lists the number at risk for each group at
  each observed time.
- Median annotations, when enabled, add one text annotation above the plot that
  lists each group's `median_survival` from the analysis. A group whose median
  is not reached shows `not reached`.
- The log-rank annotation, when enabled, adds one text annotation above the plot
  with the analysis `log_rank` statistic, degrees of freedom, and p-value. When
  the test is not available, the annotation says so.
- Annotations are placed at the top left in paper coordinates. When both are
  shown, the median annotation sits above the log-rank annotation. The top
  margin grows to fit the annotation lines.
- The y axis is fixed from 0 to 1.02. The x axis starts at 0. Groups stay in
  first-seen order.
- Group colors use `series_colors` in order and repeat when there are more
  groups than colors. An empty list uses `style.color` for every group.
- Notes from the analysis (missing rows, time 0) are copied to the graph result.
  An empty table adds a note that there are no rows to plot.

Graph parameters (`SurvivalGraphParams`):

| Parameter | Default | Constraints | Meaning |
| --- | --- | --- | --- |
| `style.line_width` | `2.0` | `0.5` to `10` | Curve and censor tick line width |
| `style.censor_tick_size` | `0.02` | `> 0` to `0.2` | Half-height of a censor tick in survival units |
| `style.series_colors` | `[]` | At most 50 hex colors | Group colors in order; repeats after the list |
| `show_confidence_bands` | `false` | boolean | Draw the Kaplan-Meier confidence limits as a shaded band around each curve |
| `show_at_risk_table` | `false` | boolean | Draw an at-risk table below the plot |
| `show_median_annotations` | `false` | boolean | Add a text annotation with each group's median survival time |
| `show_log_rank_annotation` | `false` | boolean | Add a text annotation with the log-rank test statistic, df, and p-value |

Other style fields (title, axis titles, colors, font, background) follow the
shared graph style. The axis titles default to `Time` and `Survival
probability`. The graph does not expose a confidence level; confidence bands
reuse the survival analysis confidence level.

## Diagnostics and checks

- Numeric data: time values are non-negative and event values are 0 or 1.
- Complete observations: warns when rows have a missing time or event.
- Events observed: warns when no events occur.
- Groups: notes when only one group is present.
- Independent subjects: cannot be verified automatically.

## Known differences

- Rows with time `0` are excluded with a note; R `survfit` includes them.
- The Kaplan-Meier graph can show step curves, censor marks, optional confidence
  bands from the existing Kaplan-Meier confidence limits, and an optional
  at-risk table.
- The log-rank trend test uses `survdiff` observed, expected, and covariance
  values with explicit group scores; R `survdiff` has no direct trend option.
- Cox proportional hazards is a separate analysis; see `docs/stats/cox.md`.

## API

- `POST /api/tables/{table_id}/analyses/survival`
- `POST /api/tables/{table_id}/analyses/cox`
- `POST /api/tables/{table_id}/graphs/survival`
- `POST /api/tables/{table_id}/graphs/survival/export`
- `GET`, `PUT`, `DELETE /api/tables/{table_id}/graphs/survival/settings`

Backend modules: `app/stats/survival.py`, `app/stats/survival_models.py`,
`app/stats/cox.py`, `app/stats/cox_fit.py`, `app/stats/cox_models.py`,
`app/graphs/survival.py`, and `app/graphs/survival_models.py`.
