# N-way ANOVA

## Endpoint

`POST /api/tables/{table_id}/analyses/n-way-anova`

## Data layout

N-way ANOVA is supported for Multiple variables tables only.

- Choose one response column and 2 to 5 factor columns.
- The response column cannot also be a factor column. Factor columns cannot repeat.
- Rows with a blank, non-numeric, or non-finite response are dropped.
- Rows with a blank factor value are dropped.
- Factor levels are trimmed text values, in first-appearance order among the kept rows.
- Each factor must have at least two levels.
- Rows are independent observations.

## Parameters

- `response_column`: zero-based response column index.
- `factor_columns`: ordered list of 2 to 5 factor column indices. This order sets
  the factor order used for Type I sums of squares.
- `alpha`: significance level, default `0.05`.

## Results

- Response column index and title.
- Factors with their column indices, level names, and marginal means.
- Counts of rows used and excluded.
- Observed cell summaries with level indices, level names, n, mean, and SD.
- Effect rows for every main effect and interaction, plus Residual and Total, with
  sums of squares, degrees of freedom, mean squares, F statistics, p-values, and
  partial eta squared.
- Residual normality and Bartlett homogeneity results.
- Assumption checks and a plain-language summary.

## Method

The model is ordinary between-subjects N-way factorial ANOVA with all interactions.
It matches base R `aov(y ~ A * B * ...)` using Type I sequential sums of squares
in the selected factor order. For `k` factors, terms enter in this order: all main
effects in factor order, then all 2-way interactions in factor order, then all
3-way interactions, and so on to the full `k`-way interaction.

Let `N` be the number of kept rows, `y` the response vector, and `X` the dummy
design matrix. The intercept column is first. For each term, append dummy columns
for every combination of non-reference factor levels in that term. Let `X_t` be
the design matrix prefix through term `t`, and let `SSE(X)` be the residual sum of
squares from the least-squares fit of `y` on `X` using the Moore-Penrose
pseudoinverse for rank-deficient designs.

- `SS_term = SSE(X_t-1) - SSE(X_t)`
- `df_term = rank(X_t) - rank(X_t-1)`
- `SS_residual = SSE(X_full)`
- `df_residual = N - rank(X_full)`
- `SS_total = SSE(intercept)`
- `df_total = N - 1`

Mean squares are `MS = SS / df`. For each effect term:

- `F = MS_effect / MS_residual`
- `p = S_F(F, df_effect, df_residual)` using the upper-tail F distribution.
- `partial eta squared = SS_effect / (SS_effect + SS_residual)`.

Values are scaled by a power of two before computation for numerical stability.
Reported sums of squares are scaled back; F statistics, p-values, and effect sizes
are unaffected.

## Reference implementation

Golden tests compare the effects, cells, factor means, residual normality,
homogeneity, and summary with base R `aov`:

```r
fit <- lm(y ~ F1 * F2 * F3, data = long)
anova(fit)
```

The golden generator sets factor levels to the table's level order because Type I
sums of squares depend on factor order when cell sizes are unequal.

Golden fixture: `backend/tests/golden/n_way_anova/`.

Covered cases:

- balanced 3-way 2x2x2 design
- unbalanced 3-way design in factor order A, B, C
- unbalanced 3-way design in factor order C, A, B
- 3-way design with one empty cell
- 2-way design with missing response and factor values

## Known differences and limits

### Type I order

- Type I sums of squares depend on factor order. Refract uses the order of
  `factor_columns`; the frontend exposes the order with move controls.
- Type II and Type III sums of squares are not available in this slice.
- Partial eta squared is reported for each effect. Model-adjusted means with
  confidence intervals are in the separate `n-way-anova-means` analysis. Pairwise
  and simple-effect comparisons with Holm adjustment are in the separate
  `n-way-anova-comparisons` analysis.

### Missing data and empty cells

- Rows with a missing or non-numeric response, or a missing factor value, are
  dropped before the fit and counted in `n_rows_excluded`.
- Empty cells make the design rank deficient following the two-way ANOVA rules.
  Affected terms can have `df = 0` and null F and p-values. Refract still returns
  those rows; base R `anova` omits zero-df rows.
- Bartlett's homogeneity test uses only observed non-empty cells.
- Shapiro-Wilk residual normality uses the residuals from the fitted model and
  requires enough residuals to run.

### Other limits

- Model-adjusted means are computed by `n-way-anova-means`. See
  `docs/stats/n-way-anova-means.md`. Pairwise and simple-effect comparisons are
  computed by `n-way-anova-comparisons`. See `docs/stats/n-way-anova-comparisons.md`.
- Ordinary between-subjects ANOVA only. Repeated-measures and mixed models are
  separate analyses.
- Each factor must have at least two levels. At least one complete row is required.
- The full design matrix has one column per combination of factor levels,
  including the intercept (the product of the selected factor level counts). If
  that count is over 10,000, the analysis returns HTTP 422 with a clear input
  error before the design matrix is built. Select fewer factors or reduce the
  number of factor levels.
