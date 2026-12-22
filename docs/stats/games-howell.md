# Games-Howell post-hoc comparisons

All-pairs mean comparisons for unequal sample sizes and unequal variances on
Column and Grouped tables. Games-Howell is the unequal-variance follow-up to a
one-way design (for example, after Welch ANOVA). Refract reports unpooled Welch
standard errors, pair-specific Welch-Satterthwaite degrees of freedom,
studentized range q statistics and p-values, simultaneous confidence intervals,
group variances, Bartlett's homogeneity test (for reference), an assumption
checklist, and a plain-language summary.

Reference implementation: base R 4.6.2 (`var()`, `ptukey()`, `qtukey()`) for
the pairwise differences, standard errors, Welch-Satterthwaite degrees of
freedom, family-wise p-values, and simultaneous confidence limits; base R
`shapiro.test()` and `bartlett.test()` for the descriptive group normality and
homogeneity fields. SciPy `scipy.stats.studentized_range` supplies the
studentized range distribution in the app.

## Parameters

Every option is an explicit Pydantic field, validated by the API and echoed in
`result.params`:

| Parameter | Default | Constraints / choices | Meaning |
| --- | --- | --- | --- |
| `alpha` | `0.05` | `0 < x < 1` | Rejection threshold for each Games-Howell p-value and for normality warnings |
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
  finite values finite. Mean differences, standard errors, variances, and
  confidence limits are multiplied back afterwards; q statistics, degrees of
  freedom, and p-values are dimensionless.

The analysis requires Column or Grouped tables and at least two resolved
groups; other table kinds or tables with one resolved group return HTTP 422
with a plain-language detail.

## Model and test statistic

Let there be `k` groups with sample sizes `n_i`, means `m_i`, and sample
variances `s_i^2` (`ddof = 1`). Unlike Tukey HSD, there is no pooled mean
square: every pair uses only the two groups being compared. For pair `(a, b)`:

- `d_ab = m_a - m_b` (group A minus group B, reported as `mean_difference`)
- `SE_ab = sqrt(s_a^2 / n_a + s_b^2 / n_b)` (unpooled Welch standard error)
- `df_ab = (s_a^2 / n_a + s_b^2 / n_b)^2 / ((s_a^2 / n_a)^2 / (n_a - 1) + (s_b^2 / n_b)^2 / (n_b - 1))`
  (Welch-Satterthwaite degrees of freedom for that pair)
- `q_ab = sqrt(2) * |d_ab| / SE_ab`
- `p_ab = P(Q_{k, df_ab} >= q_ab)` from the studentized range distribution
- `rejected = p_ab <= alpha`
- `q_crit_ab = Q_{k, df_ab}(confidence_level)` (R `qtukey(confidence_level, k, df_ab)`)
- simultaneous confidence limits: `d_ab +/- q_crit_ab * SE_ab / sqrt(2)`

This is the Games-Howell procedure (Games & Howell, 1976; Howell, 2010) as
implemented by R packages such as `rstatix::games_howell_test()` and base R
`ptukey()` / `qtukey()`. The p-values already control the family-wise error
rate across all `k (k - 1) / 2` comparisons; there is no separate raw p-value
or adjustment method. The total number of groups `k` enters the studentized
range distribution even though each pair has its own degrees of freedom.

## Unavailable cases

- Every group needs at least two numeric values so its variance is defined. If
  any group has `n < 2`, all comparisons are unavailable with the note "Every
  group requires at least 2 numeric values".
- A comparison is unavailable when both groups have zero variance (so the
  standard error is zero) with the note "Both groups have zero variance;
  Games-Howell comparison is undefined". Other comparisons in the same table
  can still be available: one constant group alongside a varied group is valid
  because only the two groups in the pair enter its standard error and degrees
  of freedom. For a pair with one constant group, `df_ab` equals the varied
  group's `n - 1`.
- A defensive check marks a comparison unavailable with the note "Games-Howell
  comparison is not computable for these data" if a pair's statistic, degrees
  of freedom, or critical value is not finite and positive.
- Unavailable comparisons have `available = false`, null numeric fields, and a
  plain-language `note`.

## Group summaries

Each `group_summaries` entry reports `group_index`, `title`,
`column_indices`, `n`, `missing`, `non_numeric`, `mean`, `sd` (`ddof = 1`
when `n >= 2`), `variance` (`ddof = 1` when `n >= 2`), `median`, Shapiro-Wilk
normality (descriptive), and `notes`. All numeric output is finite or `null`,
so results serialize as strict JSON.

## Homogeneity of variance (Bartlett's test, reference only)

Games-Howell does not assume equal variances. Bartlett's test is still
computed when every group has at least two values and nonzero finite variance,
using the same shared helper as one-way ANOVA and Tukey HSD. The result
includes a `homogeneity` object (`available`, `statistic`, `df`, `p_value`,
`note`); when any group is constant it is unavailable and reported with a note.
The checklist marks homogeneity `not_applicable` and reports Bartlett's
p-value for reference.

## Assumption checklist

Every result includes `checks` with statuses `passed`, `warning`, `failed`, or
`not_applicable` and a plain-language detail:

- **Numeric data** — warning when any group has ignored non-numeric/non-finite
  cells, listing the affected groups and counts.
- **At least 2 numeric values per group** — failed when a group has `n = 0`,
  warning when any group has `n = 1`, passed otherwise.
- **Nonzero variance in each comparison** — passed when every pairwise
  comparison has a positive standard error and positive Welch-Satterthwaite
  degrees of freedom; warning with the unavailable comparison notes otherwise.
- **Approximately normal data** — Shapiro-Wilk per group (`n >= 3` and
  non-constant); warning when any testable group rejects normality at `alpha`,
  passed otherwise, `not_applicable` when no group can be tested.
- **Homogeneity of variance** — always `not_applicable` because Games-Howell
  does not assume equal variances; reports Bartlett's test p-value for
  reference when available.
- **Multiple-comparison control** — always `not_applicable`: records that
  Games-Howell p-values and simultaneous confidence intervals control the
  family-wise error rate across all pairwise comparisons.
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

- Games, P. A., & Howell, J. F. (1976). "Pairwise multiple comparison
  procedures with unequal n's and/or variances: A Monte Carlo study." *Journal
  of Educational Statistics* 1(2), 113–125.
- Howell, D. C. (2010). *Statistical Methods for Psychology* (7th ed.).
  Wadsworth Cengage Learning.
- Welch, B. L. (1951). "On the comparison of several mean values: an
  alternative approach." *Biometrika* 38(3/4), 330–336.
- Bartlett, M. S. (1937). "Properties of sufficiency and statistical tests."
  *Proceedings of the Royal Society A* 160(901), 268–282.

Golden data lives in `backend/tests/golden/games_howell/`: `input.csv` has 23
columns covering separated means, unequal sample sizes via missing cells,
heterogeneous variances, wide-variance data, negative values, ties,
mixed/missing/non-numeric cells, a single-value column, an all-blank column,
constant columns, and unequal-size/unequal-variance triples. `generate.R` uses
base R 4.6.2: Games-Howell is computed directly from the published formula
with `var()`, `ptukey()`, and `qtukey()` (no R package is required), plus
`shapiro.test()` and `bartlett.test()`. Committed `expected.json` has 16 cases
spanning:

- Column tables with two, three, and four groups, unequal `n`, heterogeneous
  variances, and `alpha`/`confidence_level` pairs `(0.05, 0.95)`,
  `(0.01, 0.99)`, and `(0.001, 0.999)`;
- Grouped tables with replicate pooling and mixed cells;
- unavailable cases: single-value group, empty column, all-constant groups,
  and a grouped table with an empty pooled group;
- constant plus varied groups (available, with Welch df equal to the varied
  group's `n - 1`);
- mixed availability when two constant groups sit beside a varied group (the
  constant-constant pair is unavailable, the other two pairs are available).

Regenerate with:

```sh
Rscript backend/tests/golden/games_howell/generate.R
```

`backend/tests/golden/test_games_howell_golden.py` compares resolved groups,
group summaries (including variance), normality tests, Bartlett's test, and
every comparison field (difference, SE, Welch df, q, critical q, p-value,
confidence limits, rejection) against R. Default tolerance is `rel = 1e-7`,
`abs = 1e-9`; critical q and confidence limits use `rel = 5e-4`, `abs = 1e-4`;
p-values use `rel = 1e-5`, `abs = 1e-7` (see known differences).
`backend/tests/unit/test_games_howell.py` covers defaults, hand-checked values,
unequal sizes and variances with pair-specific Welch df, alpha/confidence
independence, scale/shift invariance, Grouped pooling and direction reversal,
input errors, unavailable branches and mixed pair availability, mixed cells
and warnings, extreme/tiny values, and Hypothesis property tests.
`backend/tests/api/test_analyses.py` covers defaults/echo, validation errors,
wrong kinds, too-few-groups, Grouped pooling, recomputation after edits, and
owner scoping.

### Known differences and conventions

- **Studentized range precision:** R `ptukey()`/`qtukey()` and SciPy
  `scipy.stats.studentized_range` agree closely for integer degrees of freedom
  at 95% confidence, but differ more for fractional degrees of freedom and high
  confidence levels. In the golden fixture the largest quantile difference is
  about `1.7e-4` relative (at `df ≈ 3`, 99% confidence: R `qtukey` gives
  `10.613601` and SciPy gives `10.611749`), which shifts confidence limits by
  about `2e-4` relative. p-values differ by up to about `1e-7` absolute.
  R `qtukey()` is the golden reference; golden critical values and confidence
  limits therefore use `rel = 5e-4`, `abs = 1e-4`, and p-values use
  `rel = 1e-5`, `abs = 1e-7`. Differences, standard errors, Welch df, and q
  statistics match within `rel = 1e-7`.
- **Zero variance detection:** constant groups have exactly zero sample
  variance computed directly from scaled values. A pair with two constant
  groups is unavailable; a pair with one constant group uses the varied
  group's `n - 1` degrees of freedom.
- **Minimum group size:** every group must have at least two numeric values;
  otherwise all comparisons return `available = false` with a note.
- **No raw p-values:** Games-Howell p-values are already family-wise adjusted;
  there is no unadjusted p-value or adjustment-method parameter.
- **Related methods:** Dunnett comparisons against a control group are
  documented in `docs/stats/dunnett.md`; Tamhane T2 comparisons are documented
  in `docs/stats/tamhane-t2.md`.
- **Effect-size graphs:** Hedges' g interval plots are available as the
  `effect-size` graph type for Column and Grouped tables.
