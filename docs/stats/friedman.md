# Friedman test

Rank-based repeated-measures test comparing two or more treatments measured on
the same blocks (rows). Refract implements Friedman's test for Grouped tables
only, with one column per treatment and one row per block. It reports the
tie-corrected Friedman chi-squared statistic, Kendall's W, treatment and block
summaries, an assumption checklist, and a plain-language summary. With two
treatments the test is equivalent to a sign test on the paired differences.

Reference implementations: base R 4.6.2 `friedman.test()` for the tie-corrected
statistic and p-value, and base R `shapiro.test()` for the descriptive treatment
normality field. The golden fixture is generated from base R.

## Parameters

Every option is an explicit Pydantic field, validated by the API and echoed in
`result.params`:

| Parameter | Default | Constraints / choices | Meaning |
| --- | --- | --- | --- |
| `alpha` | `0.05` | `0 < x < 1` | Rejection threshold for the omnibus decision and checklist notes |

## Groups and data preparation

- **Grouped tables only.** Friedman's test needs repeated measures, so each
  resolved group must be exactly one column. A group that pools replicate
  columns returns HTTP 422 with a plain-language detail. Column and XY tables
  are not supported.
- **Rows are blocks.** Each table row is one subject or block; treatments are
  compared within the row. Rows are not pooled across treatments.
- **Resolved groups:** groups are resolved from the whole table with the shared
  rules in `app/stats/grouping.py` and echoed in `result.groups`
  (`group_index`, `title`, `column_index`). There is no separate
  group-selection parameter; all resolved groups are compared.
- **Parsing:** each treatment column is parsed with the shared column parser
  (`column_data.py`): cells are trimmed, empty cells count as `missing`, and
  non-numeric/non-finite cells count as `non_numeric`; both are ignored.
- **Complete blocks:** a row is used only when every treatment cell in that row
  is numeric and finite. Rows with a missing or non-numeric cell in any
  treatment are excluded listwise and counted in `result.blocks`.
- **Scaling:** all numeric values are divided by a power of two near the maximum
  absolute value before summaries are computed. Dividing by a power of two
  preserves exact ties, zeros, and the rank ordering, while preventing overflow
  on extreme finite data. Treatment mean, SD, median, quartiles, and IQR are
  multiplied back afterwards; ranks, ties, and dimensionless quantities are
  unchanged.

The analysis requires a Grouped table with at least two resolved groups and at
least two complete rows. Other table kinds, tables with one resolved group, or
tables with pooled replicate groups return HTTP 422 with a plain-language
detail.

## Test statistic and tie correction

Let there be `k` treatments with `n` complete blocks.

1. Within each block, rank the `k` treatment values from smallest to largest.
   Tied values in a block receive the average of the ranks they span, matching
   R `rank()` and SciPy `rankdata(method="average")`.
2. Let `R_j` be the sum of the ranks for treatment `j`.
3. Compute the uncorrected statistic:

   `chi2_raw = 12 / (n k (k + 1)) * sum_j R_j^2 - 3 n (k + 1)`

4. For ties within blocks, let `t_{ij}` be the size of each group of equal
   values in block `i`. The tie term is `sum_{i,j} (t_{ij}^3 - t_{ij})`.
   The tie correction is:

   `C = 1 - tie_term / (n (k^3 - k))`

   and the reported statistic is `chi2 = chi2_raw / C`. When there are no ties
   within blocks, `C = 1`.
5. Under the null hypothesis of no treatment effect, `chi2` is referred to a
   chi-square distribution with `df = k - 1` degrees of freedom:
   `p = P(chi^2_{k-1} >= chi2)`.

This matches base R `friedman.test()`.

- `ties_present` is `true` when any block contains tied values.
- `tie_correction` is `C`. It is `1` when there are no ties.
- If every block is fully tied, `C = 0` and the statistic is undefined; the
  result is returned with `available = false`, null statistic/p-value/effect
  size, and a note.
- If fewer than two complete blocks are available, the result is returned with
  `available = false` and a note rather than non-finite values.

## Effect size

The reported effect size is **Kendall's W**:

`W = chi2 / (n (k - 1))`

clamped to `[0, 1]`. It is computed from the tie-corrected `chi2` and reported
in `omnibus.kendall_w`. When the omnibus statistic is unavailable,
`kendall_w` is `null`.

## Block and treatment summaries

`result.block_summaries` reports, for each complete block:

- `row_index` (0-based original row)
- `ranks`: the per-treatment ranks in that block
- `tied`: whether that block contained tied values

Each `group_summaries` (treatment) entry reports:

- `group_index`, `title`, `column_index`
- `n`, `missing`, `non_numeric`
- `mean`; `sd` (sample SD, `ddof = 1`, reported when `n >= 2`; `null`
  otherwise)
- `median`, `q1`, `q3`, `iqr` using linear interpolation quartiles (NumPy
  `method="linear"`, equivalent to R `quantile(..., type = 7)`; `q1 = median =
  q3` and `iqr = 0` for a single value)
- `rank_sum` and `mean_rank` from the within-block average ranks (`null` when
  `n = 0`)
- `normality`: Shapiro-Wilk statistic and p-value when `n >= 3` and the sample
  is not constant, otherwise `available = false` with a note. This is
  descriptive context; Friedman's test does not assume normality.
- `notes`: ignored non-numeric/non-finite cell counts when present

All numeric output is finite or `null`, so results serialize as strict JSON.

`result.blocks` reports `total_rows`, `blocks_used`, `excluded_rows`,
`excluded_missing_cells`, and `excluded_non_numeric_cells`. Excluded counts are
taken from rows that were not complete; a row with a numeric cell in one
treatment and a missing cell in another counts the missing cell but not the
numeric one.

## Assumption checklist

Every result includes `checks` with statuses `passed`, `warning`, `failed`, or
`not_applicable` and a plain-language detail:

- **Numeric data** — warning when any treatment has ignored non-numeric or
  non-finite cells, listing the affected treatments and counts.
- **Complete blocks** — failed when fewer than two complete rows are available;
  warning when rows were excluded; passed otherwise.
- **Nonzero rank variability** — passed when the omnibus statistic is
  computable; warning with the omnibus note when it is unavailable (for example
  all blocks fully tied or too few complete rows).
- **Distribution shape** — always `not_applicable`: Friedman's test is
  rank-based and does not require normality.
- **Asymptotic chi-square approximation** — warning when the omnibus test is
  unavailable or fewer than five complete blocks were used; passed otherwise.
- **Independent blocks** — always `not_applicable`: rows must be independent
  blocks (for example subjects) and each treatment must be one column. With two
  groups the test is equivalent to a sign test on paired differences.

The plain-language `summary` reports treatment medians, IQRs, and mean ranks,
the chi-squared statistic with `df`, p-value, alpha, and omnibus decision,
Kendall's W with its formula, tie-correction information, excluded rows, and
ignored non-numeric cell counts.

## Validation

Golden data lives in `backend/tests/golden/friedman/`:

- `input.csv` has 23 columns covering separated treatments, tied values within
  blocks, missing and mixed cells, negative values, all-tied blocks, a
  single complete block, ungrouped columns, and a blank title.
- `generate.R` uses base R 4.6.2 (`friedman.test`, `shapiro.test`) for the test
  and normality values, and base R `mean`, `sd`, `median`,
  `quantile(type = 7)`, and `q3 - q1` for summaries. Kendall's W is computed
  from the R test statistic. Committed `expected.json` has 10 cases spanning:
  - two, three, and four treatments on Grouped tables;
  - no ties and tied values, including negative data and mixed cells;
  - `alpha` values 0.01 and 0.05;
  - single complete block, all-tied blocks, ungrouped columns, and a blank
    title fallback.
- Regenerate with:

```sh
Rscript backend/tests/golden/friedman/generate.R
```

`backend/tests/golden/test_friedman_golden.py` compares resolved groups, block
summaries, group summaries, quartiles, normality, every omnibus field, and
checklist/summary presence against R with tolerance `rel = 1e-7`,
`abs = 1e-9` (exact for counts, booleans, titles, and availability).
`backend/tests/unit/test_friedman.py` covers defaults, SciPy agreement, tie
corrections, grouped replicate rejection, wrong kinds, unavailable branches,
alpha effects on decisions, scale/translation/block-order invariance, extreme
and tiny values, and Hypothesis finite/JSON properties.
`backend/tests/api/test_analyses.py` covers defaults/echo, validation errors,
wrong kinds, pooled groups, recomputation after edits, and owner scoping.

## References

- Friedman, M. (1937). "The use of ranks to avoid the assumption of normality
  implicit in the analysis of variance." *Journal of the American Statistical
  Association* 32(200), 675-701.
- Kendall, M. G., & Babington Smith, B. (1939). "The problem of m rankings."
  *Annals of Mathematical Statistics* 10(3), 275-287.
- R `stats::friedman.test`, `stats::shapiro.test`, and `stats::quantile`
  (base R 4.6.2 validation reference).
- SciPy `scipy.stats.friedmanchisquare` and `scipy.stats.rankdata`
  (cross-check reference).

### Known differences and conventions

- **Grouped tables only:** Friedman's test requires repeated measures, so
  pooled replicate groups are rejected with HTTP 422. Use one column per
  treatment.
- **Minimum design:** at least two groups and at least two complete rows.
  A single complete row returns `available = false` with a note.
- **All-tied blocks:** when every block is fully tied, the tie correction is
  zero and the statistic is undefined; the result returns `available = false`
  with a note.
- **Asymptotic p-value:** Refract always uses the chi-square approximation
  with `df = k - 1`, matching base R. No exact small-sample Friedman p-value
  is computed, and tables with fewer than five complete blocks receive a
  warning.
- **Effect-size convention:** `kendall_w = clamp(chi2 / (n * (k - 1)), 0, 1)`
  uses the tie-corrected `chi2`. It is Kendall's W, not rank epsilon squared.
- **Shapiro-Wilk field:** treatment Shapiro-Wilk results are reported
  descriptively for consistency with the other group analyses; a small p-value
  does not invalidate Friedman's test.
- **Two-group equivalence:** with two treatments, Friedman's test is equivalent
  to a sign test on the paired differences. No separate sign-test panel is
  provided.
- **Deferred:** Brown-Forsythe ANOVA, Dunnett T3 and other post-hoc
  comparisons, two-way ANOVA, and joint significance brackets on graphs are
  separate slices. Nemenyi all-pairs post-hoc comparisons are available in
  `docs/stats/nemenyi.md`.
