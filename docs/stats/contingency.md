# Contingency table analysis

Contingency tables hold non-negative whole-number counts in a grid of rows and
columns. Refract runs Pearson chi-square for all table sizes, plus Fisher exact
(two-sided), odds ratio, and relative risk for 2 by 2 tables.

Reference implementations: base R 4.6.2 `chisq.test()` for Pearson chi-square
(with optional Yates continuity correction), base R `fisher.test()` with
`alternative = "two.sided"` for the Fisher exact p-value, and base R `qnorm()`
for the Woolf log confidence intervals. The golden fixture is generated from
base R in `backend/tests/golden/contingency/generate.R`.

## Table kind and parameters

Contingency tables use table kind `contingency`:

- The first column has role `label` and holds row labels. A blank row label falls
  back to `Row N` in results.
- Every other column has role `value` and holds counts. There must be at least
  two count columns. A blank count cell counts as zero in the analysis.
- Count cells must be non-negative whole numbers (digits only after trimming).
  Negative, decimal, or non-numeric cells are rejected with HTTP 422 on table
  create/update, cell updates, and CSV import.
- A blank column title falls back to `Column N` in results.
- New tables default to a `Row` label column and two count columns (`Column 1`,
  `Column 2`) with two rows.
- CSV import treats the first column as row labels and all other columns as
  counts.

Every option is an explicit Pydantic field, validated by the API and echoed in
`result.params`:

| Parameter | Default | Constraints / choices | Meaning |
| --- | --- | --- | --- |
| `alpha` | `0.05` | `0 < x < 1` | Rejection threshold for the chi-square decision |
| `yates_correction` | `false` | boolean | Apply Yates continuity correction (2 by 2 chi-square only) |
| `confidence_level` | `0.95` | `0 < x < 1` | Confidence level for Woolf log intervals |

## Counts, totals, and expected counts

For a table with `r` rows and `c` count columns, let `O_ij` be the count in row
`i`, column `j`. Row totals are `R_i = sum_j O_ij`, column totals are
`C_j = sum_i O_ij`, and the grand total is `N = sum_i R_i`.

When every row total and every column total is positive, the expected count is:

`E_ij = R_i * C_j / N`

If `N = 0` or any row or column total is zero, expected counts are `null`, and
chi-square, Fisher exact, odds ratio, and relative risk are unavailable with
plain-language notes. The same applies when the table has fewer than two rows or
fewer than two count columns (chi-square degrees of freedom would be zero).

When expected counts are available, the Pearson residual for each cell is:

`r_ij = (O_ij - E_ij) / sqrt(E_ij)`

These residuals match base R `residuals(chisq.test(counts), type = "pearson")`
and are checked against R in the golden fixture
(`backend/tests/golden/contingency/expected.json`). The contingency count graph
can show expected counts and Pearson residuals in hover text when
`show_expected_residuals` is true (`docs/graphs/contingency.md`).

## Pearson chi-square

The statistic is:

`X^2 = sum_i sum_j (O_ij - E_ij)^2 / E_ij`

with `df = (r - 1)(c - 1)` and p-value `P(chi^2_df >= X^2)`.

With `yates_correction = true`, the 2 by 2 table uses the Yates continuity
correction, matching base R `chisq.test(correct = TRUE)`:

`X^2_Y = sum_i sum_j (max(0, |O_ij - E_ij| - 0.5))^2 / E_ij`

The correction is applied only to 2 by 2 tables. For larger tables the option is
echoed in `chi_square.yates_correction` but does not change the statistic,
matching base R. The summary also calls the chi-square test `uncorrected` on
larger tables, even when `yates_correction` is true.

## Fisher exact test

For 2 by 2 tables, Fisher exact is the two-sided test of independence from the
hypergeometric distribution, matching base R `fisher.test(..., alternative =
"two.sided")` p-values. Fisher exact is unavailable for larger tables with a
note. The conditional odds-ratio estimate from `fisher.test()` is not reported;
odds ratio uses the sample estimate described below.

## Odds ratio and relative risk (2 by 2 only)

For a 2 by 2 table written as:

| | Column 1 | Column 2 |
| --- | --- | --- |
| Row 1 | `a` | `b` |
| Row 2 | `c` | `d` |

Sample odds ratio: `OR = (a * d) / (b * c)`.

Sample relative risk (column 1 risk relative to column 2 risk, treating Row 1 as
the exposed group and Row 2 as the unexposed group): `RR = (a / (a + b)) / (c /
(c + d))`.

Confidence intervals use the Woolf log method:

- `SE(ln OR) = sqrt(1/a + 1/b + 1/c + 1/d)`
- `SE(ln RR) = sqrt(1/a - 1/(a + b) + 1/c - 1/(c + d))`
- `CI = exp(ln(estimate) +/- z * SE)`, where `z = qnorm(1 - (1 -
  confidence_level) / 2)`.

If any of the four cells is zero, odds ratio and relative risk are unavailable
with notes. No Haldane-Anscombe continuity correction is applied. Chi-square and
Fisher exact still follow their own rules. Larger tables likewise make both
effect sizes unavailable with notes.

## Assumption checks and summary

Checks cover valid count cells, expected counts (warning when any expected count
is below 5), and whether the table is 2 by 2. The plain-language summary reports
the chi-square decision at `alpha`, the Fisher exact p-value when available, and
the effect estimates with confidence intervals or the reason they are
unavailable. The summary names Yates correction only for a 2 by 2 table with
`yates_correction = true`; on larger tables it reports the chi-square test as
uncorrected.

## Frontend

`ContingencyPanel.tsx` shows the **Yates correction** checkbox only for tables
with 2 rows and 2 count columns. For larger tables it hides the checkbox and
shows the note `Yates continuity correction is off because this table is not 2
by 2.` The panel submits `yates_correction = false` for those tables. The table
page passes the current row count and count-column count into the panel, so
structure edits update the checkbox at once. `ContingencyResultView.tsx` shows
`Yates correction on` in **Options used** and `Yates correction: yes` in the
chi-square grid only for a 2 by 2 table with correction on; a saved or
requested `yates_correction = true` on a larger table is echoed in the result
but shown as off/no, matching the uncorrected statistic.

## Limits

- Counts are parsed as whole numbers; very large counts may lose precision in
  downstream floating-point calculations.
- The contingency count graph is documented in `docs/graphs/contingency.md`; it
  plots raw table counts (grouped or stacked) or percentages (100% stacked
  bars, `100 * count / row_total` or `100 * count / column_total` selected by
  `percent_base`), optionally shows expected counts and Pearson residuals in
  hover text, and runs no statistical test.
