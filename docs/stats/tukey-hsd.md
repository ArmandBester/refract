# Tukey HSD post-hoc comparisons

All-pairs mean comparisons after an ordinary (equal-variance) one-way ANOVA for
Column and Grouped tables. Refract reports the pooled within-group mean square,
Tukey-Kramer standard errors, studentized range q statistics and p-values,
simultaneous confidence intervals, group summaries, Bartlett's homogeneity test,
an assumption checklist, and a plain-language summary.

Reference implementation: base R 4.6.2 (`aov()`, `TukeyHSD()`, `qtukey()`,
`ptukey()`) for the pooled mean square, pairwise differences, family-wise p
values, and simultaneous confidence limits; base R `shapiro.test()` and
`bartlett.test()` for the descriptive group normality and homogeneity fields.
SciPy `scipy.stats.studentized_range` supplies the studentized range
distribution in the app.

## Parameters

Every option is an explicit Pydantic field, validated by the API and echoed in
`result.params`:

| Parameter | Default | Constraints / choices | Meaning |
| --- | --- | --- | --- |
| `alpha` | `0.05` | `0 < x < 1` | Rejection threshold for each Tukey p-value and for normality/Bartlett warnings |
| `confidence_level` | `0.95` | `0 < x < 1` | Family-wise confidence level for the simultaneous confidence intervals |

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
  finite values finite. Mean differences, standard errors, confidence limits,
  and MSE are multiplied back afterwards; q statistics and p-values are
  dimensionless.

The analysis requires Column or Grouped tables and at least two resolved
groups; other table kinds or tables with one resolved group return HTTP 422
with a plain-language detail. Every group must contain at least two numeric
values and the pooled within-group mean square must be positive; otherwise all
pairwise comparisons are returned with `available = false`, null numeric
fields, and a plain-language `note`, and `anova.available = false`.

## Model and test statistic

Let there be `k` groups with sample sizes `n_i`, means `m_i`, and total
`N = sum_i n_i`. The ordinary one-way ANOVA error term is:

- `SS_within = sum_i sum_j (x_ij - m_i)^2`, with `df = N - k`
- `MSE = SS_within / df`

For each pair `(a, b)`:

- `d_ab = m_a - m_b` (group A minus group B, reported as `mean_difference`)
- `SE_ab = sqrt(MSE / 2 * (1 / n_a + 1 / n_b))` (Tukey-Kramer for unequal `n`)
- `q_ab = |d_ab| / SE_ab`
- `p_ab = P(Q_{k, df} >= q_ab)` from the studentized range distribution
- `rejected = p_ab <= alpha`
- `q_crit = Q_{k, df}(confidence_level)` (R `qtukey(confidence_level, k, df)`)
- simultaneous confidence limits: `d_ab +/- q_crit * SE_ab`

This matches base R `TukeyHSD(aov(y ~ group), conf.level = confidence_level)`,
including unequal sample sizes (Tukey-Kramer). Note that the p-values already
control the family-wise error rate across all `k (k - 1) / 2` comparisons; there
is no separate raw p-value or adjustment method.

## Unavailable cases

- Every group needs at least two numeric values. If any group has `n < 2`, all
  comparisons are unavailable with the note "Every group requires at least 2
  numeric values".
- If `MSE <= 0` (for example every group is constant), all comparisons are
  unavailable with the note "Within-group variance is zero; Tukey HSD is
  undefined". A constant group alongside varied groups is still allowed when
  the pooled `MSE` is positive.
- The ANOVA summary object reports `available`, `mse`, `df`, `q_critical`,
  `total_n`, `num_groups`, and `note`.

## Group summaries

Each `group_summaries` entry reports `group_index`, `title`,
`column_indices`, `n`, `missing`, `non_numeric`, `mean`, `sd` (`ddof = 1`
when `n >= 2`), `median`, Shapiro-Wilk normality (descriptive), and `notes`.
All numeric output is finite or `null`, so results serialize as strict JSON.

## Homogeneity of variance (Bartlett's test)

Tukey HSD assumes equal variances (the pooled MSE). Bartlett's test is computed
when every group has at least two values and nonzero finite variance, using the
same shared helper as one-way ANOVA. The result includes a `homogeneity` object
(`available`, `statistic`, `df`, `p_value`, `note`). When any group is constant,
Bartlett's test is unavailable and reported with a note.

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
- **Multiple-comparison control** — always `not_applicable`: records that
  Tukey p-values and simultaneous confidence intervals control the family-wise
  error rate across all pairwise comparisons.
- **Independent observations** — always `not_applicable`: cannot be tested
  automatically; verify it matches the experimental design.

## Effect size

Each available comparison reports Hedges' g = J * d, where d is the mean difference
divided by the two-group pooled SD, `df = n_a + n_b - 2`, and
`J = 1 - 3 / (4 * df - 1)`. Its confidence interval uses the noncentral t
distribution on the corresponding t statistic and is converted to g by the same
factor J. Fields are `effect_size`, `effect_size_ci_lower`, and
`effect_size_ci_upper`. Unavailable pairs leave them null. Reference: Hedges
(1981), *Journal of Educational Statistics* 6(2), 107-128.

## References and validation

- Tukey, J. W. (1949). "Comparing individual means in the analysis of
  variance." *Biometrics* 5(2), 99–114.
- Kramer, C. Y. (1956). "Extension of multiple range tests to group means with
  unequal numbers of replications." *Biometrics* 12(3), 307–310.
- Dunnett, C. W. (1980). "Pairwise multiple comparisons in the homogeneous
  variance, unequal sample size case." *Journal of the American Statistical
  Association* 75(372), 789–795.
- Bartlett, M. S. (1937). "Properties of sufficiency and statistical tests."
  *Proceedings of the Royal Society A* 160(901), 268–282.

Golden data lives in `backend/tests/golden/tukey_hsd/`: `input.csv` has 20
columns covering separated means, unequal sample sizes via missing cells,
wide-variance data, negative values, ties, mixed/missing/non-numeric cells, a
single-value column, an all-blank column, and constant columns.
`generate.R` uses base R 4.6.2 (`aov`, `TukeyHSD`, `qtukey`, `shapiro.test`,
`bartlett.test`). Committed `expected.json` has 15 cases spanning:

- Column tables with two, three, and four groups, unequal `n`, and
  `alpha`/`confidence_level` pairs `(0.05, 0.95)`, `(0.01, 0.99)`, and
  `(0.001, 0.999)`;
- Grouped tables with replicate pooling and mixed cells;
- unavailable cases: single-value group, empty column, all-constant groups,
  and a grouped table with an empty pooled group;
- a constant group alongside varied groups (MSE positive, available).

Regenerate with:

```sh
Rscript backend/tests/golden/tukey_hsd/generate.R
```

`backend/tests/golden/test_tukey_hsd_golden.py` compares resolved groups, group
summaries, normality tests, ANOVA fields, Bartlett's test, and every comparison
field (difference, SE, q, p-value, confidence limits, rejection) against R with
tolerance `rel = 1e-7`, `abs = 1e-9` (CI bounds use `rel = 1e-6`, `abs = 1e-7`;
see known differences). `backend/tests/unit/test_tukey_hsd.py` covers defaults,
hand-checked values, unequal-sample-size SciPy `studentized_range` agreement,
alpha/confidence independence, scale/shift invariance, Grouped pooling and
direction reversal, input errors, unavailable branches, mixed cells and
warnings, extreme/tiny values, and Hypothesis property tests.
`backend/tests/api/test_analyses.py` covers defaults/echo, validation errors,
wrong kinds, too-few-groups, Grouped pooling, recomputation after edits, and
owner scoping.

### Known differences and conventions

- **Quantile precision:** base R `qtukey()` and SciPy
  `scipy.stats.studentized_range` differ by about `5e-8` relative. This is
  visible in confidence limits near zero (for example `-0.18410362` vs
  `-0.18410357`), so golden CI comparisons use `rel = 1e-6`, `abs = 1e-7`.
  q statistics, MSE, and p-values match within `rel = 1e-7`.
- **Zero variance detection:** constant groups are detected by computing the
  within-group sum of squares directly from group means. Base R `aov()`
  residuals carry floating-point noise of order `1e-16`, so the R generator
  uses the same direct formula to classify the constant case as unavailable.
- **Minimum group size:** every group must have at least two numeric values,
  matching ordinary one-way ANOVA; such cases return `available = false` with
  a note.
- **No raw p-values:** Tukey HSD p-values are already family-wise adjusted;
  there is no unadjusted p-value or adjustment-method parameter.
- **Related methods:** Games-Howell post-hoc comparisons are documented in
  `docs/stats/games-howell.md`, Tamhane T2 in `docs/stats/tamhane-t2.md`, and
  Dunnett comparisons against a control group in `docs/stats/dunnett.md`.
- **Effect-size graphs:** Hedges' g interval plots are available as the
  `effect-size` graph type for Column and Grouped tables.
