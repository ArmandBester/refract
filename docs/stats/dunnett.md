# Dunnett post-hoc comparisons against a control group

Treatment-versus-control mean comparisons after an ordinary (equal-variance)
one-way ANOVA for Column and Grouped tables. Dunnett's test compares every
treatment group with one control group and controls the family-wise error rate
across those comparisons. Refract reports the pooled within-group mean square,
treatment-minus-control differences, pooled standard errors,
Dunnett single-step two-sided p-values, simultaneous confidence intervals,
group summaries, Bartlett's homogeneity test, an assumption checklist, and a
plain-language summary.

Reference implementation: R 4.6.2 with CRAN `multcomp` 1.4-32
(`glht(..., linfct = mcp(g = "Dunnett"))`, with `summary()` for adjusted
p-values and `confint()` for simultaneous confidence limits), plus base R
`aov()`, `shapiro.test()`, and `bartlett.test()` for the pooled ANOVA variance
and descriptive fields. In the app, Dunnett probabilities and the critical
value are evaluated with deterministic quadrature (see below), not SciPy's
randomized `scipy.stats.dunnett` integration.

## Parameters

Every option is an explicit Pydantic field, validated by the API and echoed in
`result.params`:

| Parameter | Default | Constraints / choices | Meaning |
| --- | --- | --- | --- |
| `alpha` | `0.05` | `0 < x < 1` | Rejection threshold for each Dunnett p-value and for normality/Bartlett warnings |
| `confidence_level` | `0.95` | `0 < x < 1` | Family-wise confidence level for the simultaneous confidence intervals |
| `control_group_index` | `0` | `>= 0`; must be a resolved group index | Zero-based index of the control group in `result.groups` |

`control_group_index` is checked against the resolved groups. A negative value
returns HTTP 422 validation error; an index at or above the number of resolved
groups returns HTTP 422 with the detail "Control group index N is out of range
for M groups."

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
  and MSE are multiplied back afterwards; t statistics, critical values, and
  p-values are dimensionless.

The analysis requires Column or Grouped tables and at least two resolved
groups; other table kinds or tables with one resolved group return HTTP 422
with a plain-language detail.

## Model and test statistic

Let there be `k` groups with sample sizes `n_i`, means `m_i`, and total
`N = sum_i n_i`. The ordinary one-way ANOVA error term is:

- `SS_within = sum_i sum_j (x_ij - m_i)^2`, with `df = N - k`
- `MSE = SS_within / df`

Let group `c` be the control group and let `m = k - 1` treatment groups be
indexed by `i`. Each comparison is treatment minus control, in group order:

- `d_i = m_i - m_c` (reported as `mean_difference`)
- `SE_i = sqrt(MSE * (1 / n_i + 1 / n_c))`
- `t_i = d_i / SE_i`
- The vector of `t` statistics follows a multivariate t distribution with
  `df` degrees of freedom and correlation
  `rho_ij = (1 / n_c) / sqrt((1 / n_i + 1 / n_c) * (1 / n_j + 1 / n_c))`
  for `i != j` (one from the shared control group; `rho_ii = 1`).
- `p_i = P(max_j |T_j| >= |t_i|)` (two-sided Dunnett single-step adjusted
  p-value; R `summary(glht(...))$test$pvalues`)
- `rejected = p_i <= alpha`
- `d_crit = Q(confidence_level)` solves `P(max_j |T_j| <= d_crit) = confidence_level`
  (R `confint(glht(...))$confint` attribute `calpha`)
- simultaneous confidence limits: `d_i +/- d_crit * SE_i`

With one treatment group (`k = 2`, `m = 1`), the Dunnett distribution reduces
to Student's t: `p = 2 * sf(|t|, df)` and
`d_crit = t_{df, 1 - (1 - confidence_level) / 2}`. The p-values already
control the family-wise error rate across all `k - 1` comparisons; there is no
separate raw p-value or adjustment-method parameter. This matches
`multcomp::glht(aov(y ~ group), linfct = mcp(group = "Dunnett"))`.

### Deterministic probability evaluation

SciPy's `scipy.stats.dunnett` uses randomized quasi-Monte Carlo integration
(`rng` parameter), so its far-tail p-values vary between calls and do not
reliably match R. Refract instead evaluates the two-sided Dunnett probability
deterministically:

- Condition on the shared control-group standard normal variate `z` and the
  pooled chi-square variance `W ~ chi-square(df)`. For treatment `i`, with
  `a_i = sqrt(n_c / (n_i + n_c))` and `b_i = sqrt(n_i / (n_i + n_c))`, the
  standardized contrast is `B_i = a_i Z_i - b_i z`, so given `(z, W)` the
  treatment contrasts are independent and the probability that treatment `i`
  exceeds critical value `c` is
  `q_i = Phi(-(c * sqrt(W / df) + b_i z) / a_i) + Phi((b_i z - c * sqrt(W / df)) / a_i)`.
  The union probability is `1 - product_i (1 - q_i)`.
- The expectation over `z ~ N(0, 1)` and `W ~ chi-square(df)` uses fixed
  Gauss-Hermite and generalized Gauss-Laguerre quadrature with 160 nodes each.
- `d_crit` is found by bracketing and Brent root finding on the same
  probability function.

This agrees with high-accuracy adaptive 2D numerical integration to about
`1e-10` relative, and with R `multcomp` within its numerical integration
tolerance (see known differences). For `m = 1` the exact Student t formulas
are used directly.

## Unavailable cases

Every group needs at least two numeric values and the pooled within-group mean
square must be positive; otherwise all pairwise comparisons are returned with
`available = false`, null numeric fields, and a plain-language `note`, and
`anova.available = false`.

- If any group has `n < 2`, all comparisons are unavailable with the note
  "Every group requires at least 2 numeric values".
- If `MSE <= 0` (for example every group is constant), all comparisons are
  unavailable with the note "Within-group variance is zero; Dunnett's test is
  undefined". A constant group alongside varied groups is still allowed when
  the pooled `MSE` is positive; this includes a constant control group.
- If the Dunnett critical value cannot be bracketed or is not positive and
  finite (for example an extreme confidence level), all comparisons are
  unavailable with the note "Dunnett critical value is not computable for
  these data".
- The ANOVA summary object reports `available`, `mse`, `df`, `d_critical`,
  `total_n`, `num_groups`, and `note`.

## Group summaries

Each `group_summaries` entry reports `group_index`, `title`,
`column_indices`, `n`, `missing`, `non_numeric`, `mean`, `sd` (`ddof = 1`
when `n >= 2`), `median`, Shapiro-Wilk normality (descriptive), and `notes`.
All numeric output is finite or `null`, so results serialize as strict JSON.

## Homogeneity of variance (Bartlett's test)

Dunnett's test assumes equal variances (the pooled MSE). Bartlett's test is
computed when every group has at least two values and nonzero finite variance,
using the same shared helper as one-way ANOVA, Tukey HSD, and Games-Howell. The
result includes a `homogeneity` object (`available`, `statistic`, `df`,
`p_value`, `note`). When any group is constant, Bartlett's test is unavailable
and reported with a note.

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
  Dunnett p-values and simultaneous confidence intervals control the
  family-wise error rate across all treatment comparisons against the control.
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

- Dunnett, C. W. (1955). "A multiple comparison procedure for comparing
  several treatments with a control." *Journal of the American Statistical
  Association* 50(272), 1096–1121.
- Dunnett, C. W. (1964). "New tables for multiple comparisons with a control."
  *Biometrics* 20(3), 482–491.
- Hothorn, T., Bretz, F., & Westfall, P. (2008). "Simultaneous inference in
  general parametric models." *Biometrical Journal* 50(3), 346–363.
  (`multcomp` package; `mvtnorm` supplies multivariate t probabilities.)
- Genz, A., & Bretz, F. (2009). *Computation of Multivariate Normal and t
  Probabilities*. Lecture Notes in Statistics 195. Springer.
- Bartlett, M. S. (1937). "Properties of sufficiency and statistical tests."
  *Proceedings of the Royal Society A* 160(901), 268–282.

Golden data lives in `backend/tests/golden/dunnett/`: `input.csv` has 23
columns and 12 rows covering separated means, unequal sample sizes via missing
cells, heterogeneous variances, wide-variance data, negative values, ties,
mixed/missing/non-numeric cells, a single-value column, an all-blank column,
constant columns, and unequal-size/unequal-variance triples. `generate.R` uses
R 4.6.2 with CRAN `multcomp` 1.4-32 (it stops with an error if `multcomp` is
not installed), plus `aov()`, `shapiro.test()`, and `bartlett.test()`. The
committed `expected.json` has 16 cases spanning:

- control choices: first, middle, and last group (including a two-group table
  with the control second);
- Column tables with two, three, and four groups, unequal `n`, heterogeneous
  variances, and `alpha`/`confidence_level` pairs `(0.05, 0.95)`,
  `(0.01, 0.99)`, and `(0.001, 0.999)`;
- Grouped tables with replicate pooling and mixed cells, with the control as
  the first or second pooled group;
- unavailable cases: single-value group, empty column, all-constant groups,
  and a grouped table with an empty pooled group;
- a constant control group alongside varied groups (available, pooled MSE
  positive).

Regenerate with:

```sh
Rscript backend/tests/golden/dunnett/generate.R
```

Install the R dependency once with `install.packages("multcomp")` (it pulls in
`mvtnorm`, `TH.data`, `sandwich`, and `zoo`). The generator sets
`set.seed(18)` because `multcomp`/`mvtnorm` integration uses random numbers.

`backend/tests/golden/test_dunnett_golden.py` compares resolved groups, group
summaries, normality tests, ANOVA fields, Bartlett's test, and every comparison
field (difference, SE, t statistic, p-value, confidence limits, rejection)
against R. Default tolerance is `rel = 1e-7`, `abs = 1e-9`; p-values use
`rel = 5e-4`, `abs = 3e-5`; critical value and confidence limits use
`rel = 2e-3`, `abs = 2e-4` (see known differences).
`backend/tests/unit/test_dunnett.py` covers defaults, hand-checked values,
control selection and validation, the two-group Student t reduction,
alpha/confidence independence, scale/shift invariance, Grouped pooling and
direction reversal, input errors, unavailable branches and constant controls,
mixed cells and warnings, extreme/tiny values, and Hypothesis property tests
(including that adjusted p-values lie between the unadjusted t p-value and the
Bonferroni bound). `backend/tests/api/test_analyses.py` covers defaults/echo,
validation errors, out-of-range control, wrong kinds, too-few-groups, Grouped
pooling, recomputation after edits, and owner scoping.

### Known differences and conventions

- **R `multcomp` integration tolerance:** R's Dunnett p-values and critical
  value come from `mvtnorm`'s randomized Genz-Bretz integration with its
  default absolute tolerance. Far-tail p-values and simultaneous critical
  values/confidence limits therefore differ slightly from Refract's
  deterministic quadrature. For example, in a four-group equal-variance case
  the R critical value is about `2.6806` while high-accuracy deterministic
  integration gives `2.6829` (about `8e-4` relative); small p-values can differ
  by roughly `1e-5` absolute. Refract matches high-accuracy adaptive numerical
  integration to about `1e-10` relative. Golden p-values therefore use
  `rel = 5e-4`, `abs = 3e-5`, and critical values/confidence limits use
  `rel = 2e-3`, `abs = 2e-4`.
- **Why not SciPy `dunnett`:** `scipy.stats.dunnett` uses randomized
  quasi-Monte Carlo integration, so its results are not deterministic and its
  far-tail p-values can differ from R by a factor of several. Refract computes
  the same Dunnett distribution deterministically instead.
- **Direction and control:** comparisons are always treatment minus control in
  the original group order excluding the control. `control_group_index` is
  zero-based and explicit in params and results; changing it changes the
  comparison set and the correlation matrix.
- **Minimum group size:** every group must have at least two numeric values;
  otherwise all comparisons return `available = false` with a note.
- **No raw p-values:** Dunnett p-values are already family-wise adjusted; there
  is no unadjusted p-value or adjustment-method parameter.
- **Related methods:** Tamhane T2 comparisons are documented in
  `docs/stats/tamhane-t2.md`.
- **Effect-size graphs:** Hedges' g interval plots are available as the
  `effect-size` graph type for Column and Grouped tables.
- **Deferred:** One-sided Dunnett alternatives remain separate work.
