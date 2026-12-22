# Tamhane T2 post-hoc comparisons

All-pairs mean comparisons for unequal sample sizes and unequal variances on
Column and Grouped tables. Tamhane T2 is an unequal-variance follow-up to a
one-way design (for example, after Welch ANOVA) that keeps the unpooled Welch
standard error and pair-specific Welch-Satterthwaite degrees of freedom and
uses a Dunn-Sidak adjustment over all `k (k - 1) / 2` pairs. Refract reports
unpooled Welch standard errors, pair-specific degrees of freedom, signed
Welch t statistics, Dunn-Sidak adjusted p-values, pairwise confidence
intervals with the matching Sidak critical t value, group variances, Bartlett's
homogeneity test (for reference), an assumption checklist, and a
plain-language summary.

Reference implementation: base R 4.6.2 (`var()`, `mean()`, `pt()`, `qt()`)
computed from the published formula (Tamhane, 1979). The formula and p-value
adjustment match CRAN `PMCMRplus` 1.9.12 `tamhaneT2Test(welch = TRUE)` (its
source uses the same pairwise Welch t statistics, Welch-Satterthwaite degrees
of freedom, and `min(1, 1 - (1 - p)^m)` with `m = k (k - 1) / 2`; the package
is not required to run the generator). Base R `shapiro.test()` and
`bartlett.test()` supply the descriptive normality and homogeneity fields.
SciPy `scipy.stats.t` supplies the t distribution in the app.

## Parameters

Every option is an explicit Pydantic field, validated by the API and echoed in
`result.params`:

| Parameter | Default | Constraints / choices | Meaning |
| --- | --- | --- | --- |
| `alpha` | `0.05` | `0 < x < 1` | Rejection threshold for each adjusted p-value and for normality warnings |
| `confidence_level` | `0.95` | `0 < x < 1` | Family-wise confidence level for the pairwise confidence intervals |

There is no adjustment-method parameter: Tamhane T2 always uses the Dunn-Sidak
adjustment over all `m = k (k - 1) / 2` pairs. There is no `welch` switch;
Refract implements the T2 test with Welch-Satterthwaite degrees of freedom
(`welch = TRUE` in `PMCMRplus`), not the T2' approximation
`df = n_i + n_j - 2`.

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
  confidence limits are multiplied back afterwards; t statistics, degrees of
  freedom, critical values, and p-values are dimensionless.

The analysis requires Column or Grouped tables and at least two resolved
groups; other table kinds or tables with one resolved group return HTTP 422
with a plain-language detail.

## Model and test statistic

Let there be `k` groups with sample sizes `n_i`, means `m_i`, and sample
variances `s_i^2` (`ddof = 1`). Every pair uses only the two groups being
compared (there is no pooled mean square). For pair `(a, b)` in group order:

- `d_ab = m_a - m_b` (group A minus group B, reported as `mean_difference`)
- `SE_ab = sqrt(s_a^2 / n_a + s_b^2 / n_b)` (unpooled Welch standard error)
- `df_ab = (s_a^2 / n_a + s_b^2 / n_b)^2 / ((s_a^2 / n_a)^2 / (n_a - 1) + (s_b^2 / n_b)^2 / (n_b - 1))`
  (Welch-Satterthwaite degrees of freedom for that pair)
- `t_ab = d_ab / SE_ab` (signed Welch t statistic; p-values use `|t_ab|`)
- `p_raw = 2 * P(T_{df_ab} >= |t_ab|)`
- `m = k (k - 1) / 2` (all possible pairs)
- `p_value = min(1, 1 - (1 - p_raw)^m)` (Dunn-Sidak adjusted p-value)
- `rejected = p_value <= alpha`
- `alpha_prime = 1 - confidence_level^(1 / m)` (Sidak per-comparison error)
- `t_critical = t_{df_ab, 1 - alpha_prime / 2}`
- pairwise confidence limits: `d_ab +/- t_critical * SE_ab`

With two groups (`m = 1`), the adjustment is the identity: `p_value = p_raw`
and `t_critical` is the ordinary two-sided Student t critical value at
`confidence_level`. Refract treats the intervals as pairwise intervals using
the Sidak critical t value, matching the wide sense of Tamhane's T2 and the
Sidak-interval convention in IBM SPSS-style descriptions; they are not
Games-Howell studentized-range intervals.

The `m` in the Dunn-Sidak adjustment is the total number of possible pairs
`k (k - 1) / 2`, matching `PMCMRplus::tamhaneT2Test`; unavailable pairs (for
example two constant groups) are still counted in `m`.

## Unavailable cases

- Every group needs at least two numeric values so its variance is defined. If
  any group has `n < 2`, all comparisons are unavailable with the note "Every
  group requires at least 2 numeric values".
- A comparison is unavailable when both groups have zero variance (so the
  standard error is zero) with the note "Both groups have zero variance;
  Tamhane T2 comparison is undefined". Other comparisons in the same table can
  still be available: one constant group alongside a varied group is valid
  because only the two groups in the pair enter its standard error and degrees
  of freedom. For a pair with one constant group, `df_ab` equals the varied
  group's `n - 1`.
- A defensive check marks a comparison unavailable with the note "Tamhane T2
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

Tamhane T2 does not assume equal variances. Bartlett's test is still computed
when every group has at least two values and nonzero finite variance, using the
same shared helper as one-way ANOVA, Tukey HSD, and Games-Howell. The result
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
- **Homogeneity of variance** — always `not_applicable` because Tamhane T2
  does not assume equal variances; reports Bartlett's test p-value for
  reference when available.
- **Multiple-comparison control** — always `not_applicable`: records that
  Tamhane T2 p-values and pairwise confidence intervals control the family-wise
  error rate using the Dunn-Sidak adjustment.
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

- Tamhane, A. C. (1979). "A comparison of procedures for multiple comparisons
  of means with unequal variances." *Journal of the American Statistical
  Association* 74(366), 471–480.
- Sidak, Z. (1967). "Rectangular confidence regions for the means of
  multivariate normal distributions." *Journal of the American Statistical
  Association* 62(318), 626–633.
- Welch, B. L. (1951). "On the comparison of several mean values: an
  alternative approach." *Biometrika* 38(3/4), 330–336.
- Pohlert, T. (2024). *PMCMRplus: Calculate Pairwise Multiple Comparisons of
  Mean Rank Sums Extended* (R package version 1.9.12).
  `tamhaneT2Test(welch = TRUE)`.
- Bartlett, M. S. (1937). "Properties of sufficiency and statistical tests."
  *Proceedings of the Royal Society A* 160(901), 268–282.

Golden data lives in `backend/tests/golden/tamhane_t2/`: `input.csv` has 23
columns and 12 rows covering separated means, unequal sample sizes via missing
cells, heterogeneous variances, wide-variance data, negative values, ties,
mixed/missing/non-numeric cells, a single-value column, an all-blank column,
constant columns, and unequal-size/unequal-variance triples. `generate.R` uses
base R 4.6.2 with the explicit Tamhane T2 formula (`var()`, `mean()`, `pt()`,
`qt()`, and an `expm1`/`log1p` stable Dunn-Sidak adjustment), plus
`shapiro.test()` and `bartlett.test()`; no R package is required. The committed
`expected.json` has 16 cases spanning:

- Column tables with two, three, and four groups, unequal `n`, heterogeneous
  variances, and `alpha`/`confidence_level` pairs `(0.05, 0.95)`,
  `(0.01, 0.99)`, and `(0.001, 0.999)`;
- Grouped tables with replicate pooling and mixed cells;
- unavailable cases: single-value group, empty column, all-constant groups,
  and a grouped table with an empty pooled group;
- constant plus varied groups (available, with Welch df equal to the varied
  group's `n - 1`);
- mixed availability when two constant groups sit beside a varied group (the
  constant-constant pair is unavailable, the other two pairs are available,
  and the Dunn-Sidak family still has `m = 3`).

Regenerate with:

```sh
Rscript backend/tests/golden/tamhane_t2/generate.R
```

`backend/tests/golden/test_tamhane_t2_golden.py` compares resolved groups,
group summaries (including variance), normality tests, Bartlett's test, and
every comparison field (difference, SE, Welch df, signed t, critical t,
adjusted p-value, confidence limits, rejection) against R. Default tolerance is
`rel = 1e-7`, `abs = 1e-9`; p-values use `rel = 1e-6`, `abs = 1e-8`.
`backend/tests/unit/test_tamhane_t2.py` covers defaults, hand-checked values,
the two-group identity, unequal sizes and variances with pair-specific Welch
df, alpha/confidence independence, scale/shift invariance, Grouped pooling and
direction reversal, input errors, unavailable branches and mixed pair
availability, mixed cells and warnings, extreme/tiny values, and Hypothesis
property tests. `backend/tests/api/test_analyses.py` covers defaults/echo,
validation errors, wrong kinds, too-few-groups, Grouped pooling, recomputation
after edits, and owner scoping.

### Known differences and conventions

- **Not Games-Howell:** Tamhane T2 uses the Welch t distribution with
  Dunn-Sidak adjustment, not the studentized range distribution; its intervals
  are pairwise Sidak-t intervals rather than Games-Howell simultaneous
  intervals. With two groups both procedures give the same two-sided Welch t
  test, and their critical values agree at the same confidence level.
- **Signed t statistics:** `t_statistic` keeps the sign of group A minus group
  B, matching `PMCMRplus::tamhaneT2Test`; p-values and rejection use its
  absolute value. Reversing group order flips the sign and confidence limits
  but leaves df, critical t, and p-values unchanged.
- **Family size:** the Dunn-Sidak adjustment and pairwise confidence intervals
  use `m = k (k - 1) / 2` for all resolved groups, including unavailable pairs,
  matching `PMCMRplus::tamhaneT2Test`. The sample size warning and zero-pair
  variance handling follow the shared Refract post-hoc conventions.
- **No raw p-values:** `p_value` is already Dunn-Sidak adjusted; there is no
  unadjusted p-value or adjustment-method parameter.
- **Related methods:** Games-Howell is documented in
  `docs/stats/games-howell.md`, Dunnett in `docs/stats/dunnett.md`, Tukey HSD
  in `docs/stats/tukey-hsd.md`, and Dunn in `docs/stats/dunn.md`.
- **Effect-size graphs:** Hedges' g interval plots are available as the
  `effect-size` graph type for Column and Grouped tables.
