# Multiple t tests with multiple-comparison adjustment

Analysis key: `multiple-t-tests`

- Code: `backend/app/stats/multiple_t.py` (group resolution, scaling, comparisons, and
  orchestration), shared `p_adjust.py` (Bonferroni, Benjamini-Hochberg, and
  Benjamini-Krieger-Yekutieli adjustments alongside Holm), `multiple_t_models.py` (Pydantic models),
  `multiple_t_checks.py` (assumption checklist), and `multiple_t_summary.py`
  (plain-language summary). Group resolution and pooled parsing reuse
  `backend/app/stats/grouping.py`; each comparison uses the validated `unpaired_t`
  engine in `two_group_tests.py`.
- API: `POST /api/tables/{table_id}/analyses/multiple-t-tests` with an optional JSON
  body of explicit options; returns the full result, including echoed `params`. See
  ADR 0004.
- Scope: Column tables and Grouped tables. XY and other kinds return HTTP 422. Paired
  tests and ANOVA post-hoc comparisons are not part of this analysis. Results are
  computed on demand and are not persisted or cached yet.

## Parameters

Every option is an explicit Pydantic field, validated by the API and echoed in
`result.params`:

| Parameter | Default | Constraints / choices | Meaning |
| --- | --- | --- | --- |
| `test` | `"student_t"` | `"student_t"`, `"welch_t"` | Equal-variance (Student) or Welch two-sample t test |
| `comparison_mode` | `"all_pairs"` | `"all_pairs"`, `"vs_control"` | Compare every pair of groups or every group against one control |
| `control_group` | `0` | integer `>= 0`; must index an existing group when `comparison_mode = "vs_control"` | Zero-based index of the control group |
| `alternative` | `"two-sided"` | `"two-sided"`, `"less"`, `"greater"` | Alternative hypothesis for `group_a - group_b` |
| `confidence_level` | `0.95` | `0 < x < 1` | Confidence level for unadjusted mean-difference intervals |
| `alpha` | `0.05` | `0 < x < 1` | Rejection threshold for raw and adjusted p-values and Shapiro-Wilk warnings |
| `adjustment` | `"benjamini_hochberg"` | `"benjamini_hochberg"`, `"benjamini_krieger_yekutieli"`, `"bonferroni"` | Multiple-comparison p-value adjustment |

`control_group` is always validated against the resolved group count; an out-of-range
value returns HTTP 422 with a plain-language detail. It is echoed even when
`comparison_mode = "all_pairs"` so results are fully reproducible.

## Groups and comparison order

- **Column tables:** each column is one group in column order; a blank title falls
  back to `Column N` as in descriptive statistics.
- **Grouped tables:** columns sharing a non-blank `group` header are pooled replicate
  columns of one group in first-appearance order; each ungrouped column is its own
  group. These are the same rules used by Grouped graphs and two-group comparisons.
- **Comparison order:** `all_pairs` emits pairs `(i, j)` with `i < j` in group order.
  `vs_control` emits `(j, control)` for every group index `j != control` in group
  order: `group_a` is the comparison group and `group_b` is the control group, so a
  positive estimate means the comparison group's mean is larger than the control's.

## Data preparation and scaling

Each group's columns are parsed with the shared column parser (`column_data.py`):
cells are trimmed, empty cells count as `missing`, and non-numeric/non-finite cells
count as `non_numeric`; both are ignored. Group summaries report `n`, missing and
non-numeric counts, mean, sample SD (`ddof = 1`), median, Shapiro-Wilk normality, and
notes. As in other unpaired analyses, all numeric values are divided by a power of two
near the maximum absolute value before computation, preserving ties and exact zeros
while keeping extreme finite values finite. Location estimates and interval bounds are
multiplied back afterwards; dimensionless statistics, p-values, and effect sizes are
unchanged. Every numeric output is finite or `null`, so results serialize as strict
JSON.

## Per-comparison statistics

For comparison `A - B`, `n_a`, `n_b >= 2`, means `m_a`, `m_b`, and sample SDs `s_a`,
`s_b`:

- **Student t (`student_t`):** `d = m_a - m_b`, `df = n_a + n_b - 2`,
  `s_p^2 = ((n_a - 1) s_a^2 + (n_b - 1) s_b^2) / df`,
  `SE = sqrt(s_p^2 (1/n_a + 1/n_b))`, `t = d / SE`.
- **Welch t (`welch_t`):** `SE^2 = s_a^2/n_a + s_b^2/n_b`,
  `df = SE^4 / ((s_a^2/n_a)^2/(n_a - 1) + (s_b^2/n_b)^2/(n_b - 1))`, `t = d / SE`.
  Cohen's d still uses the pooled sample SD `sqrt(s_p^2)`.
- **P-values:** Student's t distribution with `df` and the requested `alternative`
  (`two-sided`: `2 * sf(|t|)`, `greater`: `sf(t)`, `less`: `cdf(t)`), clamped to
  `[0, 1]`. These match base R `t.test(..., var.equal = TRUE/FALSE)`.
- **Estimate and interval:** `estimate = d`. At `confidence_level`, two-sided intervals
  are `d ± t_{1 - (1 - confidence_level)/2, df} SE`; `greater` reports only the lower
  bound `d - t_{confidence_level, df} SE`; `less` reports only the upper bound
  `d + t_{confidence_level, df} SE`. **All reported confidence intervals are
  unadjusted for multiple comparisons**, and the result summary/checklist says so.
- **Effect size:** Cohen's `d = d / s_p`.
- **Unavailable comparisons:** if either group has `n < 2`, or the standard error (or
  Welch degrees of freedom) is zero/not computable, the comparison is reported with
  `available = false`, numeric fields `null`, and a plain-language `note`. Unavailable
  comparisons have `raw_rejected = null` and `rejected = null`, and are **excluded
  from the multiple-comparison adjustment family**.

## Multiple-comparison adjustments

Adjustment runs only over the available comparisons (`m` = `family_size`). Adjusted
p-values are returned in comparison order; all are in `[0, 1]`. The result echoes
`method`, `total_comparisons`, `family_size`, `raw_rejections` (`p <= alpha`), and
`adjusted_rejections` (`adjusted_p <= alpha`).

- **Bonferroni (`bonferroni`):** `p_adj_i = min(1, m * p_i)`.
- **Benjamini-Hochberg (`benjamini_hochberg`):** with p-values sorted ascending and
  rank `k = 1..m`, `p_adj_(k) = min(1, p_(k) * m / k)`; enforce monotonicity by taking
  the cumulative minimum from the largest rank downward. This matches base R
  `p.adjust(p, method = "BH")`. Tied p-values receive tied adjusted p-values.
- **Benjamini-Krieger-Yekutieli (`benjamini_krieger_yekutieli`):** the two-stage
  adaptive Benjamini-Hochberg procedure (Benjamini, Krieger & Yekutieli, 2006). For a
  candidate FDR level `q`:
  1. compute the BH adjusted p-values `bh_i` for the `m` raw p-values;
  2. set `q' = q / (1 + q)` and count stage-one rejections `r1 = #{i : bh_i <= q'}`;
  3. estimate the number of true nulls `m0 = max(1, m - r1)` and set
     `q'' = q' * m / m0`;
  4. reject comparison `i` when `bh_i <= q''`.

  The reported adjusted p-value for comparison `i` is the smallest `q` in `[0, 1]`
  for which stage 4 rejects it, found by 70 bisection iterations. Because the adaptive
  procedure's threshold depends on `q`, an adjusted p-value can be smaller than its
  raw p-value; that is a property of this definition, and the golden fixture exercises
  it.

Raw and adjusted rejection flags use `p <= alpha` / `adjusted_p <= alpha`, matching
the golden R reference. The checklist marks the multiple-comparison control step as
informational and records the method, family size, excluded comparison count, and the
fact that intervals are unadjusted.

## Assumption checklist

Every result includes `checks` with statuses `passed`, `warning`, `failed`, or
`not_applicable` and a plain-language detail:

- **Numeric data** — warning when any group has ignored non-numeric/non-finite cells,
  listing the affected groups and counts.
- **At least 2 numeric values per group** — failed when a group has `n = 0`, warning
  when any group has `n = 1`; comparisons involving those groups are unavailable.
- **Nonzero variability** — warning when any comparison was unavailable, with the
  distinct notes and the number excluded from the adjustment family.
- **Approximately normal data** — Shapiro-Wilk per group (`n >= 3` and non-constant);
  warning when any testable group rejects normality at `alpha`, suggesting a
  rank-based or distribution-free approach.
- **Multiple-comparison control** — informational detail naming the adjustment,
  family size, excluded comparisons, and unadjusted confidence intervals.
- **Independent observations** — always `not_applicable`, with guidance to verify the
  design; this analysis only supports unpaired tests.

The plain-language `summary` reports group summaries, the comparison mode and control
group, requested vs defined comparisons, raw and adjusted rejection counts, the
comparison with the smallest adjusted p-value, unavailable-comparison notes, and any
Shapiro-Wilk normality warning.

## References and validation

- Student, W. S. (1908). "The probable error of a mean." *Biometrika* 6(1), 1–25.
- Welch, B. L. (1947). "The generalization of 'Student's' problem when several
  different population variances are involved." *Biometrika* 34(1/2), 28–35.
- Cohen, J. (1988). *Statistical Power Analysis for the Behavioral Sciences* (2nd ed.).
- Bonferroni, C. E. (1936). "Teoria statistica delle classi e calcolo delle
  probabilità." *Pubblicazioni del R Istituto Superiore di Scienze Economiche e
  Commerciali di Firenze* 8, 3–62.
- Benjamini, Y., & Hochberg, Y. (1995). "Controlling the false discovery rate: a
  practical and powerful approach to multiple testing." *Journal of the Royal
  Statistical Society: Series B* 57(1), 289–300.
- Benjamini, Y., Krieger, A. M., & Yekutieli, D. (2006). "Adaptive linear step-up
  procedures that control the false discovery rate." *Biometrika* 93(3), 491–507.

Golden data lives in `backend/tests/golden/multiple_t/`: `input.csv` has 8 columns
covering mixed/missing/non-numeric cells, a single-value column, and constant columns. `generate.R` uses base R 4.6.2 (`t.test`,
`shapiro.test`, `p.adjust` for Bonferroni/BH) and implements the published two-stage
BKY procedure with a 70-iteration bisection for its adjusted p-values. Committed
`expected.json` has 10 cases spanning:

- all pairs and vs-control modes, Student and Welch tests, all three adjustments, all
  three alternatives, confidence levels 0.90/0.95/0.99, alpha 0.01/0.05;
- Column and Grouped tables (replicate pooling), two-group and multi-group tables;
- unavailable comparisons from `n = 1` and constant/zero-variance pairs, confirming
  they are excluded from `family_size` (for example `total_comparisons = 28`,
  `family_size = 20`; and `family_size = 0` when every comparison is unavailable).

Regenerate with:

```sh
Rscript backend/tests/golden/multiple_t/generate.R
```

`backend/tests/golden/test_multiple_t_golden.py` compares group metadata, group
summaries, normality tests, every comparison field, adjusted p-values, rejection
counts, and adjustment metadata against R with tolerance `rel = 1e-7`,
`abs = 1e-9` (exact for counts, booleans, indexes, titles, and availability).
`backend/tests/unit/test_multiple_t.py` covers defaults, comparison ordering,
vs-control validation, Grouped pooling, blank titles, unavailable-comparison
exclusion, known adjustment values, Hypothesis properties (bounds, ordering, ties,
permutation equivariance), scale/sign properties, extreme values, strict JSON, and
summary/checklist content. `backend/tests/api/test_analyses.py` covers defaults and
echo, validation errors, wrong kinds, grouped flows, recomputation after edits, and
owner scoping.

### Known differences and conventions

- **Unadjusted intervals:** confidence intervals are per-comparison intervals at the
  requested `confidence_level`; they are not simultaneous or adjusted for multiplicity.
- **BKY adjusted p-values:** defined as the smallest `q` at which the two-stage
  procedure rejects each comparison, using the stage-one BH values internally; because
  `m0` depends on `q`, adjusted p-values need not be `>=` the raw p-value. The
  bisection tolerance is `2^-70` on `[0, 1]`.
- **Unavailable comparisons:** kept in `comparisons` with a note and `null` fields,
  but excluded from the adjustment family (`family_size` counts only available
  comparisons), matching the golden generator.
- **Non-parametric alternatives:** rank-based many-group comparisons and ANOVA
  post-hoc tests are separate analyses and not included here.
- **Extreme values:** power-of-two scaling keeps computations finite; a true estimate
  or interval bound outside double-precision range becomes `null` rather than
  non-finite JSON.
