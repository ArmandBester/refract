# Two-way ANOVA

## Endpoint

`POST /api/tables/{table_id}/analyses/two-way-anova`

## Data layout

Two-way ANOVA is supported for Grouped tables only.

- Factor A levels come from resolved group headers.
- Factor B levels come from matching subcolumn titles across all Factor A groups.
- Every Factor A group must contain the same set of Factor B levels.
- Rows are replicate observations.

If a group pools columns, matching titles are pooled into the same cell.

## Parameters

- `alpha`: significance level, default `0.05`.

## Results

- Factor A, Factor B, and A x B interaction sums of squares, degrees of freedom, mean squares, F statistics, p-values, and partial eta squared.
- Residual and total rows.
- Cell summaries with counts, means, and standard deviations.
- Factor marginal means.
- Residual normality and Bartlett homogeneity results.
- Assumption checks and a plain-language summary.

## Method

The first slice implements ordinary between-subjects two-way ANOVA with Type I sequential sums of squares, matching base R `aov(y ~ A * B)`. Repeated-measures and mixed-model handling are not included yet.

## Notes

- Requires at least two Factor A levels, two Factor B levels, and residual degrees of freedom.
- Missing or non-numeric cells are ignored.
- Values are scaled by a power of two before computation for numerical stability; reported statistics are unaffected.
PY