# Kruskal-Wallis test

Rank-based omnibus test comparing two or more independent groups. Refract
implements the tie-corrected Kruskal-Wallis test for Column and Grouped tables,
along with group summaries, an assumption checklist, rank epsilon squared, and a
plain-language summary. Dunn post-hoc comparisons are documented in
`docs/stats/dunn.md`; Friedman's repeated-measures test is a separate slice.

Reference implementations: base R 4.6.2 `kruskal.test()` for the omnibus statistic
and p-value, base R `shapiro.test()` for the descriptive group normality field,
and SciPy `scipy.stats.kruskal()`/`rankdata()` for unit cross-checks. The golden
fixture is generated from base R.

## Parameters

Every option is an explicit Pydantic field, validated by the API and echoed in
`result.params`:

| Parameter | Default | Constraints / choices | Meaning |
| --- | --- | --- | --- |
| `alpha` | `0.05` | `0 < x < 1` | Rejection threshold for the omnibus decision and checklist notes |

## Groups and data preparation

- **Column tables:** each column is one group in column order; a blank title falls
  back to `Column N` as in descriptive statistics.
- **Grouped tables:** columns sharing a non-blank `group` header are pooled replicate
  columns of one group in first-appearance order; each ungrouped column is its own
  group. These are the shared rules used by Grouped graphs and the other group
  analyses.
- **Resolved groups:** groups are resolved from the whole table and echoed in
  `result.groups` (`group_index`, `title`, `column_indices`). There is no separate
  group-selection parameter; all resolved groups are compared.
- **Parsing:** each group's columns are parsed with the shared column parser
  (`column_data.py`): cells are trimmed, empty cells count as `missing`, and
  non-numeric/non-finite cells count as `non_numeric`; both are ignored.
- **Scaling:** all numeric values are divided by a power of two near the maximum
  absolute value before summaries are computed. Dividing by a power of two preserves
  exact ties, zeros, and the rank ordering, while preventing overflow on extreme
  finite data. Group mean, SD, median, quartiles, and IQR are multiplied back
  afterwards; rank-based and dimensionless quantities are unchanged.

The analysis requires Column or Grouped tables and at least two resolved groups;
other table kinds or tables with only one resolved group return HTTP 422 with a
plain-language detail. Every group must contain at least one numeric value for the
omnibus test to be available.

## Test statistic and tie correction

Let there be `k` groups with sample sizes `n_i` and total `N = sum_i n_i`.

1. Pool all `N` numeric observations and rank them from smallest to largest. Tied
   values receive the average of the ranks they span (R `rank()` and SciPy
   `rankdata(method="average")` convention).
2. Let `R_i` be the sum of the ranks in group `i`.
3. Compute the uncorrected statistic:

   `H_raw = 12 / (N (N + 1)) * sum_i R_i^2 / n_i - 3 (N + 1)`

4. For ties, let `t_j` be the size of each group of equal pooled values. The tie
   correction is:

   `C = 1 - sum_j (t_j^3 - t_j) / (N^3 - N)`

   and the reported statistic is `H = H_raw / C`. When there are no ties, `C = 1`.
5. Under the null hypothesis of equal distributions, `H` is referred to a
   chi-square distribution with `df = k - 1` degrees of freedom:
   `p = P(chi^2_{k-1} >= H)`.

This matches base R `kruskal.test()` and SciPy `scipy.stats.kruskal()`.

- `ties_present` is `true` when any pooled value occurs more than once.
- `tie_correction` is `C` (or `null` if `N < 2`).
- If every pooled value is tied, `C = 0` and the statistic is undefined; the result
  is returned with `available = false`, null statistic/p-value/effect size, and a
  note.
- Every group requires at least one numeric value; an empty group or `N < 2`
  likewise returns `available = false` with a note rather than non-finite values.

## Effect size

The reported effect size is **rank epsilon squared**:

`epsilon^2 = H / (N - 1)`

clamped to `[0, 1]`. It is computed from the tie-corrected `H` and is reported in
`omnibus.epsilon_squared`. This is the rank-based epsilon-squared measure described
by Tomczak and Tomczak (2014) and implemented as `rank_epsilon_squared` in the R
`effectsize` package. It is not eta squared from an ANOVA decomposition. When the
omnibus statistic is unavailable, `epsilon_squared` is `null`.

## Group summaries

Each `group_summaries` entry reports:

- `group_index`, `title`, `column_indices`
- `n`, `missing`, `non_numeric`
- `mean`; `sd` (sample SD, `ddof = 1`, reported when `n >= 2`; `null` otherwise)
- `median`, `q1`, `q3`, `iqr` using linear interpolation quartiles (NumPy
  `method="linear"`, equivalent to R `quantile(..., type = 7)`; `q1 = median = q3`
  and `iqr = 0` for a single value)
- `rank_sum` and `mean_rank` from the pooled average ranks (`null` when `n = 0`)
- `normality`: Shapiro-Wilk statistic and p-value when `n >= 3` and the sample is not
  constant, otherwise `available = false` with a note. This is descriptive context;
  Kruskal-Wallis does not assume normality.
- `notes`: ignored non-numeric/non-finite cell counts when present

All numeric output is finite or `null`, so results serialize as strict JSON.

## Assumption checklist

Every result includes `checks` with statuses `passed`, `warning`, `failed`, or
`not_applicable` and a plain-language detail:

- **Numeric data** — warning when any group has ignored non-numeric/non-finite cells,
  listing the affected groups and counts.
- **At least 1 numeric value per group** — failed when a group has `n = 0`, warning
  when any group has `n = 1`, passed otherwise.
- **Nonzero rank variability** — passed when the omnibus statistic is computable;
  warning with the omnibus note when it is unavailable (for example all values tied
  or an empty group).
- **Distribution shape** — always `not_applicable`: Kruskal-Wallis is rank-based and
  does not require normality. The detail notes that distribution shapes should be
  similar when interpreting the result as a test of equal medians.
- **Asymptotic chi-square approximation** — passed when the omnibus statistic is
  available and every group has at least 5 values; warning when any group has fewer
  than 5 values or the omnibus test is unavailable.
- **Independent observations** — always `not_applicable`, with guidance to verify the
  design; repeated-measures designs require Friedman's test.

The plain-language `summary` reports group medians/IQRs/mean ranks, the `H` statistic
with `df`, p-value, alpha, and omnibus decision, rank epsilon squared with its
formula, tie-correction information, and ignored non-numeric cell counts.

## Validation

Golden data lives in `backend/tests/golden/kruskal_wallis/`:

- `input.csv` has 15 columns covering separated groups, tied values, negative values,
  mixed/missing/non-numeric cells, a single-value column, blank columns, constant
  columns, and an all-constant column.
- `generate.R` uses base R 4.6.2 (`kruskal.test`, `shapiro.test`) for the test and
  normality values, and base R `mean`, `sd`, `median`, `quantile(type = 7)`, and
  `IQR`-style `q3 - q1` for summaries. Rank epsilon squared is computed from the
  R test statistic. Committed `expected.json` has 13 cases spanning:
  - two-, three-, and grouped-pooled groups on Column and Grouped tables;
  - no ties and tied values, including negative data and mixed cells;
  - `alpha` values 0.01 and 0.05;
  - single-value groups, empty groups, constant groups with different values, and
    all-tied unavailable groups.

Regenerate with:

```sh
Rscript backend/tests/golden/kruskal_wallis/generate.R
```

`backend/tests/golden/test_kruskal_wallis_golden.py` compares resolved groups,
group summaries, quartiles, normality, every omnibus field, and checklist/summary
presence against R with tolerance `rel = 1e-7`, `abs = 1e-9` (exact for counts,
booleans, titles, and availability).
`backend/tests/unit/test_kruskal_wallis.py` covers defaults, known hand-calculated
values, SciPy and R agreement, tie corrections, Grouped pooling, blank titles, wrong
kinds, unavailable branches, alpha effects on decisions, scale/translation/group-order
invariance, extreme/tiny values, group quartiles, and Hypothesis finite/JSON
properties. `backend/tests/api/test_analyses.py` covers defaults/echo, validation
errors, wrong kinds, too-few-groups, grouped pooling, recomputation after edits, and
owner scoping.

## References

- Kruskal, W. H., & Wallis, W. A. (1952). "Use of ranks in one-criterion variance
  analysis." *Journal of the American Statistical Association* 47(260), 583–621.
- Tomczak, M., & Tomczak, E. (2014). "The need to report effect size estimates
  revisited. An overview of some recommended measures of effect size." *Trends in
  Sport Sciences* 21(1), 19–25.
- SciPy `scipy.stats.kruskal` and `scipy.stats.rankdata` (cross-check reference).
- R `stats::kruskal.test`, `stats::shapiro.test`, and `stats::quantile`
  (base R 4.6.2 validation reference).

### Known differences and conventions

- **Minimum group size:** Kruskal-Wallis requires at least one numeric value per
  group (unlike ordinary/Welch one-way ANOVA, which requires two). A single-value
  group uses the asymptotic chi-square p-value and triggers the small-group
  approximation warning; spread fields (`sd`) are null for that group.
- **All-tied data:** when every pooled value is tied, the tie correction is zero and
  the statistic is undefined; the result returns `available = false` with a note.
- **Asymptotic p-value:** Refract always uses the chi-square approximation with
  `df = k - 1`, matching base R and SciPy. No exact small-sample Kruskal-Wallis
  p-value is computed, and tables with any group `n < 5` receive a warning.
- **Effect-size convention:** `epsilon_squared = clamp(H / (N - 1), 0, 1)` uses the
  tie-corrected `H`. It is rank epsilon squared, not ANOVA eta squared.
- **Shapiro-Wilk field:** group Shapiro-Wilk results are reported descriptively for
  consistency with the other group analyses; a small p-value does not invalidate
  Kruskal-Wallis.
- **Deferred:** Dunn or other post-hoc pairwise comparisons and joint significance
  brackets on graphs are separate slices. Friedman's repeated-measures test is
  documented in `docs/stats/friedman.md`.
