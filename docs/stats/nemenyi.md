# Nemenyi all-pairs post-hoc comparisons

Rank-based all-pairs post-hoc comparisons following Friedman's test on\nGrouped tables. Refract implements the standard Nemenyi procedure with\nwithin-block ranks and the studentized range distribution with infinite\ndegrees of freedom. It reports q statistics, p-values, mean rank\ndifferences, rejection flags, group and block summaries, an assumption\nchecklist, and a plain-language summary.

Reference implementation: base R 4.6.2 `stats::ptukey(q, nmeans = k,\ndf = Inf, lower.tail = FALSE)` for p-values. The golden fixture is\ngenerated from base R.

## Parameters

Every option is an explicit Pydantic field, validated by the API and echoed in\n`result.params`:

| Parameter | Default | Constraints | Meaning |
| --- | --- | --- | --- |
| `alpha` | `0.05` | `0 < x < 1` | Rejection threshold for each comparison |

No separate p-value adjustment parameter is used. Nemenyi p-values already\naccount for all pairs.

## Groups and data preparation

- **Grouped tables only.** Nemenyi needs repeated measures, so each resolved\ngroup must be exactly one column. A group that pools replicate columns returns\nHTTP 422. Column and XY tables are not supported.
- **Rows are blocks.** Each table row is one subject or block; treatments are\ncompared within the row.
- **Resolved groups:** groups are resolved from the whole table with the shared\nrules in `app/stats/grouping.py` and echoed in `result.groups`\n(`group_index`, `title`, `column_index`). There is no separate group-selection\nparameter; all resolved groups are compared.
- **Parsing:** each treatment column is parsed with the shared column parser\n(`column_data.py`): cells are trimmed, empty cells count as `missing`, and\nnon-numeric/non-finite cells count as `non_numeric`; both are ignored.
- **Complete blocks:** a row is used only when every treatment cell in that row\nis numeric and finite. Rows with a missing or non-numeric cell in any treatment\nare excluded listwise and counted in `result.blocks`.
- **Scaling:** all numeric values are divided by a power of two near the\nmaximum absolute value before summaries are computed. Dividing by a power of\ntwo preserves exact ties, zeros, and the rank ordering, while preventing\noverflow on extreme finite data. Treatment mean, SD, median, quartiles, and IQR\nare multiplied back afterwards; ranks, ties, and dimensionless quantities are\nunchanged.

The analysis requires a Grouped table with at least two resolved groups and at\nleast two complete rows. Other table kinds, tables with one resolved group, or\ntables with pooled replicate groups return HTTP 422.

## Statistic and p-value

Let there be `k` treatments with `n` complete blocks.

1. Within each block, rank the `k` treatment values from smallest to largest.\n   Tied values in a block receive the average of the ranks they span, matching\n   R `rank()` and SciPy `rankdata(method="average")`.
2. Let `R_j` be the sum of the ranks for treatment `j`.
3. For each pair `(a, b)`:

   `q = |R_a - R_b| / sqrt(n * k * (k + 1) / 12)`

4. The p-value is:

   `p = P(Q_{k, inf} >= q)`

   where `Q_{k, inf}` is the studentized range distribution with `k` groups and\n   infinite degrees of freedom. This matches base R\n   `ptukey(q, nmeans = k, df = Inf, lower.tail = FALSE)`.
5. A comparison is rejected when `p <= alpha`.

The standard Nemenyi formula is used without a tie correction. Ties are still reported through `ties_present`, but they do not change the\nq statistic or p-value.

## Block and treatment summaries

`result.group_summaries` reports, for each treatment:

- `group_index`, `title`, `column_index`
- `n`, `missing`, `non_numeric`
- `mean`; `sd` (sample SD, `ddof = 1`, reported when `n >= 2`; `null`\n  otherwise)
- `median`
- `rank_sum` and `mean_rank` from the within-block average ranks (`null` when\n  `n = 0`)
- `notes`: ignored non-numeric/non-finite cell counts when present

`result.blocks` reports `total_rows`, `blocks_used`, `excluded_rows`,\n`excluded_missing_cells`, and `excluded_non_numeric_cells`.

## Assumption checklist

Every result includes `checks` with statuses `passed`, `warning`, `failed`, or\n`not_applicable` and a plain-language detail:

- **Numeric data** — warning when any treatment has ignored non-numeric or\n  non-finite cells, listing the affected treatments and counts.
- **Complete blocks** — failed when fewer than two complete rows are available;\n  warning when rows were excluded; passed otherwise.
- **Nemenyi computability** — passed when at least one comparison is computable;\n  warning otherwise.
- **Studentized range approximation** — passed; p-values use the studentized\n  range distribution with infinite degrees of freedom.
- **Independent blocks** — always `not_applicable`: rows must be independent\n  blocks and each treatment must be one column.

The plain-language `summary` reports group mean ranks, q statistics, p-values,\nalpha, rejection flags, excluded rows, and ignored non-numeric cell counts.

## Validation

Golden data lives in `backend/tests/golden/nemenyi/`:

- `input.csv` covers separated treatments, tied values within blocks, missing and\n  mixed cells, negative values, all-tied blocks, a single complete block,\n  ungrouped columns, and a blank title.
- `generate.R` uses base R 4.6.2 `ptukey()` for p-values and base R summary\n  functions. Committed `expected.json` has 10 cases spanning two, three, and four\ntreatments on Grouped tables, ties, missing and mixed cells, negative values,\nall-tied blocks, a single complete block, ungrouped columns, and a blank title\nfallback.
- Regenerate with:

```sh
Rscript backend/tests/golden/nemenyi/generate.R
```

`backend/tests/golden/test_nemenyi_golden.py` compares resolved groups, block\nsummaries, group summaries, comparisons, and checklist/summary presence against\nR with tolerance `rel = 1e-7`, `abs = 1e-9` (exact for counts, booleans,\ntitles, and availability). `backend/tests/unit/test_nemenyi.py` covers defaults,\nSciPy agreement, grouped replicate rejection, wrong kinds, unavailable branches,\nalpha effects on decisions, scale/translation/block-order invariance, extreme\nand tiny values, and Hypothesis finite/JSON properties.\n`backend/tests/api/test_analyses.py` covers defaults/echo, validation errors,\nwrong kinds, pooled groups, recomputation after edits, and owner scoping.

## References

- Nemenyi, P. B. (1963). \"Distribution-free multiple comparisons.\"\n  *Psychometrika* 28(3), 221-232.\n- Demšar, J. (2006). \"Statistical comparisons of classifiers over multiple\n  data sets.\" *Journal of Machine Learning Research* 7, 1-30.\n- R `stats::ptukey` (base R 4.6.2 validation reference).\n- SciPy `scipy.stats.studentized_range` (cross-check reference).

### Known differences and conventions

- **Grouped tables only:** Nemenyi requires repeated measures, so pooled\n  replicate groups are rejected with HTTP 422. Use one column per treatment.\n- **Minimum design:** at least two groups and at least two complete rows.\n  Fewer than two complete rows returns comparisons with `available = false` and a\n  note.\n- **No tie correction:** the standard Nemenyi formula is used without a tie\n  correction. Ties are still reported through `ties_present`, but they do not change q or p.\n- **All-pairs only:** Nemenyi compares every pair of treatments. There is no\n  control-group or vs-control mode.\n- **No separate adjustment parameter:** Nemenyi p-values already account for all\n  pairs.\n- **Studentized range approximation:** p-values use the studentized range\ndistribution with infinite degrees of freedom, matching base R `ptukey`.\n- **Deferred:** Brown-Forsythe ANOVA, Dunnett T3 and other post-hoc\n  comparisons, two-way ANOVA, and joint significance brackets on graphs are\n  separate slices.\n