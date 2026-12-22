# Post-test for trend

Linear trend test after an ordinary (equal-variance) one-way ANOVA for Column
and Grouped tables. Groups are ordered as resolved and assigned equally spaced
scores `0, 1, ..., k - 1`. Refract reports the pooled within-group mean square,
the weighted linear slope with its confidence interval, R squared, a deviation
from linearity test when at least three groups are available, group summaries,
Bartlett's homogeneity test, an assumption checklist, and a plain-language
summary.

Reference implementation: base R 4.6.2 (`var()`, `mean()`, `pt()`, `qt()`,
`pf()`) computed directly from the weighted linear trend formulas. Base R
`shapiro.test()` and `bartlett.test()` supply the descriptive normality and
homogeneity fields. SciPy `scipy.stats.t` and `scipy.stats.f` supply the t and F
distributions in the app.

## Parameters

Every option is an explicit Pydantic field, validated by the API and echoed in
`result.params`:

| Parameter | Default | Constraints / choices | Meaning |
| --- | --- | --- | --- |
| `alpha` | `0.05` | `0 < x < 1` | Rejection threshold for the trend and linearity tests and for normality/Bartlett warnings |
| `confidence_level` | `0.95` | `0 < x < 1` | Confidence level for the slope confidence interval |

Group scores are not a parameter: the resolved group order defines equally
spaced scores starting at 0.

## Groups and data preparation

- **Column tables:** each column is one group in column order; a blank title
  falls back to `Column N` as in the other group analyses.
- **Grouped tables:** columns sharing a non-blank `group` header are pooled
  replicate columns of one group in first-appearance order; each ungrouped
  column is its own group. These are the shared rules from
  `app/stats/grouping.py` used by Grouped graphs and the other group analyses.
- **Resolved groups:** groups are resolved from the whole table and echoed in
  `result.groups` (`group_index`, `title`, `column_indices`).
- **Parsing and scaling:** each group's columns are parsed with the shared
  column parser: cells are trimmed, empty cells count as `missing`, and
  non-numeric/non-finite cells count as `non_numeric`; both are ignored. All
  numeric values are divided by a power of two near the maximum absolute value
  before computation, preserving ties and exact zeros while keeping extreme
  finite values finite. Slopes, standard errors, confidence limits, MSE, and
  sums of squares are multiplied back afterwards; t, F, p-values, and R squared
  are dimensionless.

The analysis requires Column or Grouped tables and at least two resolved
groups; other table kinds or tables with one resolved group return HTTP 422
with a plain-language detail. Every group must contain at least two numeric
values and the pooled within-group mean square must be positive; otherwise all
trend results are returned with `available = false`, null numeric fields, and a
plain-language `note`.

## Model and test statistic

Let there be `k` groups in resolved order with scores `x_i = i - 1`, sample
sizes `n_i`, means `m_i`, and total `N = sum_i n_i`. The ordinary one-way ANOVA
error term is:

- `SS_within = sum_i sum_j (x_ij - m_i)^2`, with `df = N - k`
- `MSE = SS_within / df`

For the linear trend, with weights `w_i = n_i`:

- `xbar = sum_i w_i x_i / N`, `ybar = sum_i w_i m_i / N`
- `Sxx = sum_i w_i (x_i - xbar)^2`
- `Sxy = sum_i w_i (x_i - xbar)(m_i - ybar)`
- `slope = Sxy / Sxx`
- `SE_slope = sqrt(MSE / Sxx)`
- `t = slope / SE_slope`, with `df = N - k`
- `p_value = 2 * P(T_df >= |t|)`
- `rejected = p_value <= alpha`
- `CI = slope +/- t_{1 - (1 - confidence_level)/2, df} * SE_slope`
- `SS_between = sum_i w_i (m_i - ybar)^2`
- `SS_linear = Sxy^2 / Sxx`
- `R squared = SS_linear / SS_between`

Deviation from linearity uses the remaining between-group sum of squares:

- `SS_nonlinear = max(0, SS_between - SS_linear)`, with `df = k - 2`
- `F = (SS_nonlinear / (k - 2)) / MSE`
- `p_value = P(F_{k-2, N-k} >= F)`
- `rejected = p_value <= alpha`

The deviation from linearity test requires at least three groups; with two
groups it is unavailable.

## Unavailable cases

- Every group needs at least two numeric values. If any group has `n < 2`, the
  trend and linearity results are unavailable with the note "Every group
  requires at least 2 numeric values".
- If `MSE <= 0` (for example every group is constant), the trend and linearity
  results are unavailable with the note "Within-group variance is zero; trend
  test is undefined". A constant group alongside varied groups is still allowed
  when the pooled `MSE` is positive.
- The ANOVA summary object reports `available`, `mse`, `df`, `total_n`,
  `num_groups`, and `note`.

## Group summaries

Each `group_summaries` entry reports `group_index`, `title`,
`column_indices`, `n`, `missing`, `non_numeric`, `mean`, `sd` (`ddof = 1`
when `n >= 2`), `median`, Shapiro-Wilk normality (descriptive), and `notes`.
All numeric output is finite or `null`, so results serialize as strict JSON.

## Homogeneity of variance (Bartlett's test)

The trend test assumes equal variances (the pooled MSE). Bartlett's test is
computed when every group has at least two values and nonzero finite variance,
using the same shared helper as one-way ANOVA. The result includes a
`homogeneity` object (`available`, `statistic`, `df`, `p_value`, `note`). When
any group is constant, Bartlett's test is unavailable and reported with a note.

## Assumption checklist

Every result includes `checks` with statuses `passed`, `warning`, `failed`, or
`not_applicable` and a plain-language detail:

- **Numeric data** — warning when any group has ignored non-numeric/non-finite
  cells, listing the affected groups and counts.
- **At least 2 numeric values per group** — failed when a group has `n = 0`,
  warning when any group has `n = 1`, passed otherwise.
- **Nonzero variability** — passed when the pooled mean square is positive;
  warning with the ANOVA note otherwise.
- **Approximately normal data** — Shapiro-Wilk per group (`n >= 3` and
  non-constant); warning when any testable group rejects normality at `alpha`,
  passed otherwise, `not_applicable` when no group can be tested.
- **Homogeneity of variance** — passed/warning from Bartlett's test at `alpha`,
  suggesting Welch ANOVA and Games-Howell when equal variances are rejected;
  `not_applicable` when Bartlett's test is unavailable.
- **Linear trend model** — always `not_applicable`: records the equally spaced
  group scores and the trend and linearity settings.
- **Independent observations** — always `not_applicable`: cannot be tested
  automatically; verify it matches the experimental design.

## References and validation

- Snedecor, G. W., and Cochran, W. G. (1989). *Statistical Methods*, 8th ed.
  Iowa State University Press. Linear and nonlinear contrasts in one-way
  layouts.
- Bartlett, M. S. (1937). "Properties of sufficiency and statistical tests."
  *Proceedings of the Royal Society A* 160(901), 268–282.

Golden data lives in `backend/tests/golden/trend_test/`: `input.csv` has 20
columns covering separated means, unequal sample sizes via missing cells,
wide-variance data, negative values, ties, mixed/missing/non-numeric cells, a
single-value column, an all-blank column, and constant columns.
`generate.R` uses base R 4.6.2 (`pt`, `qt`, `pf`, `shapiro.test`,
`bartlett.test`). Committed `expected.json` has 15 cases spanning:

- Column tables with two, three, and four groups, unequal `n`, and
  `alpha`/`confidence_level` pairs `(0.05, 0.95)`, `(0.01, 0.99)`, and
  `(0.001, 0.999)`;
- Grouped tables with replicate pooling and mixed cells;
- unavailable cases: single-value group, empty column, all-constant groups,
  and a grouped table with an empty pooled group;
- two-group cases where the deviation-from-linearity test is unavailable;
- a constant group alongside varied groups (MSE positive, available).

Regenerate with:

```sh
Rscript backend/tests/golden/trend_test/generate.R
```

`backend/tests/golden/test_trend_test_golden.py` compares resolved groups, group
summaries, normality tests, ANOVA fields, Bartlett's test, trend and linearity
fields against R. `backend/tests/api/test_analyses.py` covers defaults, echo,
validation, Grouped pooling, recomputation, and owner scoping.
