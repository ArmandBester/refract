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

The first slice implements ordinary between-subjects two-way ANOVA with Type I
sequential sums of squares. It matches base R `aov(y ~ A * B)` for the same
factor order. Repeated-measures and mixed-model handling are not included yet.

Let `a` be the number of Factor A levels, `b` the number of Factor B levels,
and `N` the number of numeric observations. Build the long-format design
matrices:

- `M0`: intercept only.
- `MA`: intercept plus Factor A dummy columns.
- `MAB`: intercept plus Factor A and Factor B dummy columns.
- `MABI`: intercept plus Factor A, Factor B, and A x B dummy columns.

For a model matrix `X`, let `SSE(X)` be the residual sum of squares from the
least-squares fit of the response vector `y` on `X`. Using the Moore-Penrose
pseudoinverse for rank-deficient designs:

- `SS_A = SSE(M0) - SSE(MA)`
- `SS_B = SSE(MA) - SSE(MAB)`
- `SS_AB = SSE(MAB) - SSE(MABI)`
- `SS_residual = SSE(MABI)`
- `SS_total = SSE(M0)`

Degrees of freedom are rank differences between the nested models:

- `df_A = rank(X_MA) - rank(X_M0)`
- `df_B = rank(X_MAB) - rank(X_MA)`
- `df_AB = rank(X_MABI) - rank(X_MAB)`
- `df_residual = N - rank(X_MABI)`
- `df_total = N - 1`

For a complete design with every cell non-empty, these reduce to `a - 1`,
`b - 1`, and `(a - 1)(b - 1)`.

Mean squares are `MS = SS / df`. For each effect:

- `F = MS_effect / MS_residual`
- `p = S_F(F, df_effect, df_residual)` using the upper-tail F distribution.
- `partial eta squared = SS_effect / (SS_effect + SS_residual)`.

Values are scaled by a power of two before computation for numerical
stability. Reported sums of squares are scaled back; F statistics, p-values,
and effect sizes are unaffected.

## Reference implementation

Golden tests compare sums of squares and degrees of freedom with base R
`aov`:

```r
fit <- aov(y ~ A * B, data = long)
summary(fit)
```

Here `long` has one row per numeric observation, and `A` and `B` are factors.
R's `aov` uses Type I sequential sums of squares in the order `A`, `B`, `A:B`.
The golden generator sets factor levels to match the table's level order,
because Type I sums of squares can depend on factor order when cell sizes are
unequal.

Golden fixture: `backend/tests/golden/two_way_anova/`.

Covered cases:

- balanced 2x2 design
- unbalanced 2x2 design
- 2x2 design with one empty cell

## Known differences and limits

### Unbalanced designs

- Type I sums of squares depend on the order in which terms enter the model.
  Refract fixes the order to Factor A, Factor B, then the A x B interaction.
  This matches R `aov(y ~ A * B)` with the same factor order.
- Type II and Type III sums of squares can give different results for
  unbalanced data. They are not available in this slice.
- Factor marginal means are simple means over all observations at each factor
  level. Cell sizes therefore affect these means.
- Changing factor order is not exposed as a parameter in this slice.

### Missing cells and missing observations

- Empty, non-numeric, and non-finite cells are dropped before the model is
  fit. They are counted in cell summaries.
- If a cell has no observations, the full design matrix is rank deficient.
  The A x B interaction can then have `df = 0` and `F` and `p` values of null.
  Refract still returns an interaction row with `df = 0`; base R
  `summary(aov(...))` omits that row when it has zero degrees of freedom.
- Empty cells make main-effect tests depend on the specified model. With an
  empty cell, the interaction term is not estimable. Refract and R `aov` both
  reduce to the additive model in that case.
- Bartlett's homogeneity test uses only non-empty cells.
- Shapiro-Wilk residual normality uses the residuals from the fitted model
  and requires enough residuals to run.

### Other limits

- Ordinary between-subjects ANOVA only. The mixed design with one
  between-subjects factor and one within-subjects repeated-measures factor is
  implemented separately in
  [repeated-measures-two-way-anova.md](repeated-measures-two-way-anova.md).
- At least two Factor A levels, two Factor B levels, and positive residual
  degrees of freedom are required for a usable result.
- Within each Factor A group, columns with the same title are pooled into one
  Factor B cell.
