# Nemenyi all-pairs post-hoc comparisons

Rank-based all-pairs post-hoc comparisons following Friedman's test on
Grouped tables. Refract implements the standard Nemenyi procedure with
within-block ranks and the studentized range distribution with infinite
degrees of freedom. It reports q statistics, p-values, mean rank differences,
simultaneous confidence intervals for mean rank differences, rejection flags,
group and block summaries, an assumption checklist, and a plain-language
summary.

Reference implementation: base R 4.6.2 `stats::ptukey(q, nmeans = k,
df = Inf, lower.tail = FALSE)` for p-values. The golden fixture is
generated from base R.

## Parameters

Every option is an explicit Pydantic field, validated by the API and echoed in
`result.params`:

| Parameter | Default | Constraints | Meaning |
| --- | --- | --- | --- |
| `alpha` | `0.05` | `0 < x < 1` | Rejection threshold for each comparison |
| `confidence_level` | `0.95` | `0 < x < 1` | Simultaneous confidence level for mean rank-difference intervals |

No separate p-value adjustment parameter is used. Nemenyi p-values already
account for all pairs.

## Groups and data preparation

- **Grouped tables only.** Nemenyi needs repeated measures, so each resolved
group must be exactly one column. A group that pools replicate columns returns
HTTP 422. Column and XY tables are not supported.
- **Rows are blocks.** Each table row is one subject or block; treatments are
compared within the row.
- **Resolved groups:** groups are resolved from the whole table with the shared
rules in `app/stats/grouping.py` and echoed in `result.groups`
(`group_index`, `title`, `column_index`). There is no separate group-selection
parameter; all resolved groups are compared.
- **Parsing:** each treatment column is parsed with the shared column parser
(`column_data.py`): cells are trimmed, empty cells count as `missing`, and
non-numeric/non-finite cells count as `non_numeric`; both are ignored.
- **Complete blocks:** a row is used only when every treatment cell in that row
is numeric and finite. Rows with a missing or non-numeric cell in any treatment
are excluded listwise and counted in `result.blocks`.
- **Scaling:** all numeric values are divided by a power of two near the
maximum absolute value before summaries are computed. Dividing by a power of
two preserves exact ties, zeros, and the rank ordering, while preventing
overflow on extreme finite data. Treatment mean, SD, median, quartiles, and IQR
are multiplied back afterwards; ranks, ties, and dimensionless quantities are
unchanged.

The analysis requires a Grouped table with at least two resolved groups and at
least two complete rows. Other table kinds, tables with one resolved group, or
tables with pooled replicate groups return HTTP 422.

## Statistic and p-value

Let there be `k` treatments with `n` complete blocks.

1. Within each block, rank the `k` treatment values from smallest to largest.
   Tied values in a block receive the average of the ranks they span, matching
   R `rank()` and SciPy `rankdata(method="average")`.
2. Let `R_j` be the sum of the ranks for treatment `j`.
3. For each pair `(a, b)`:

   `q = |R_a - R_b| / sqrt(n * k * (k + 1) / 12)`

4. The p-value is:

   `p = P(Q_{k, inf} >= q)`

   where `Q_{k, inf}` is the studentized range distribution with `k` groups and
   infinite degrees of freedom. This matches base R
   `ptukey(q, nmeans = k, df = Inf, lower.tail = FALSE)`.
5. A comparison is rejected when `p <= alpha`.

The standard Nemenyi formula is used without a tie correction. Ties are still reported through `ties_present`, but they do not change the
q statistic or p-value.

## Block and treatment summaries

`result.group_summaries` reports, for each treatment:

- `group_index`, `title`, `column_index`
- `n`, `missing`, `non_numeric`
- `mean`; `sd` (sample SD, `ddof = 1`, reported when `n >= 2`; `null`
  otherwise)
- `median`
- `rank_sum` and `mean_rank` from the within-block average ranks (`null` when
  `n = 0`)
- `notes`: ignored non-numeric/non-finite cell counts when present

`result.blocks` reports `total_rows`, `blocks_used`, `excluded_rows`,
`excluded_missing_cells`, and `excluded_non_numeric_cells`.

## Assumption checklist

Every result includes `checks` with statuses `passed`, `warning`, `failed`, or
`not_applicable` and a plain-language detail:

- **Numeric data** — warning when any treatment has ignored non-numeric or
  non-finite cells, listing the affected treatments and counts.
- **Complete blocks** — failed when fewer than two complete rows are available;
  warning when rows were excluded; passed otherwise.
- **Nemenyi computability** — passed when at least one comparison is computable;
  warning otherwise.
- **Studentized range approximation** — passed; p-values use the studentized
  range distribution with infinite degrees of freedom.
- **Independent blocks** — always `not_applicable`: rows must be independent
  blocks and each treatment must be one column.

The plain-language `summary` reports group mean ranks, q statistics, p-values,
alpha, rejection flags, excluded rows, and ignored non-numeric cell counts.

## Confidence intervals

The `confidence_level` parameter (default 0.95) controls a simultaneous interval for
the mean rank difference: `mean_rank_difference ± q(confidence_level, k, Inf) *
sqrt(k (k + 1) / (12 * blocks))`, using the studentized range critical value.
Fields are `ci_lower` and `ci_upper` on each comparison. Grouped
`rank-interval` graphs plot these simultaneous intervals against a zero
reference line.

## Validation

Golden data lives in `backend/tests/golden/nemenyi/`:

- `input.csv` covers separated treatments, tied values within blocks, missing and
  mixed cells, negative values, all-tied blocks, a single complete block,
  ungrouped columns, and a blank title.
- `generate.R` uses base R 4.6.2 `ptukey()` for p-values and base R summary
  functions. Committed `expected.json` has 10 cases spanning two, three, and four
treatments on Grouped tables, ties, missing and mixed cells, negative values,
all-tied blocks, a single complete block, ungrouped columns, and a blank title
fallback.
- Regenerate with:

```sh
Rscript backend/tests/golden/nemenyi/generate.R
```

`backend/tests/golden/test_nemenyi_golden.py` compares resolved groups, block
summaries, group summaries, comparisons, and checklist/summary presence against
R with tolerance `rel = 1e-7`, `abs = 1e-9` (exact for counts, booleans,
titles, and availability). `backend/tests/golden/test_effect_sizes_golden.py`
checks Nemenyi mean-rank confidence intervals against base R. `backend/tests/unit/test_nemenyi.py` covers defaults,
SciPy agreement, grouped replicate rejection, wrong kinds, unavailable branches,
alpha effects on decisions, scale/translation/block-order invariance, extreme
and tiny values, and Hypothesis finite/JSON properties.
`backend/tests/api/test_analyses.py` covers defaults/echo, validation errors,
wrong kinds, pooled groups, recomputation after edits, and owner scoping.

## References

- Nemenyi, P. B. (1963). "Distribution-free multiple comparisons."
  *Psychometrika* 28(3), 221-232.
- Demšar, J. (2006). "Statistical comparisons of classifiers over multiple
  data sets." *Journal of Machine Learning Research* 7, 1-30.
- R `stats::ptukey` (base R 4.6.2 validation reference).
- SciPy `scipy.stats.studentized_range` (cross-check reference).

### Known differences and conventions

- **Grouped tables only:** Nemenyi requires repeated measures, so pooled
  replicate groups are rejected with HTTP 422. Use one column per treatment.
- **Minimum design:** at least two groups and at least two complete rows.
  Fewer than two complete rows returns comparisons with `available = false` and a
  note.
- **No tie correction:** the standard Nemenyi formula is used without a tie
  correction. Ties are still reported through `ties_present`, but they do not change q or p.
- **All-pairs only:** Nemenyi compares every pair of treatments. There is no
  control-group or vs-control mode.
- **No separate adjustment parameter:** Nemenyi p-values already account for all
  pairs.
- **Studentized range approximation:** p-values use the studentized range
distribution with infinite degrees of freedom, matching base R `ptukey`.
- **Deferred:** Brown-Forsythe ANOVA and two-way ANOVA remain separate work.
