# N-way ANOVA adjusted means

## Endpoint

`POST /api/tables/{table_id}/analyses/n-way-anova-means`

## Data layout

This analysis uses the same Multiple variables table layout as N-way ANOVA.

- Choose one response column and 2 to 5 ordered factor columns.
- The response column cannot also be a factor column. Factor columns cannot repeat.
- Rows with a blank, non-numeric, or non-finite response are dropped.
- Rows with a blank factor value are dropped.
- Factor levels are trimmed text values, in first-appearance order among the kept rows.
- Each factor must have at least two levels.
- Rows are independent observations.

## Parameters

- `response_column`: zero-based response column index.
- `factor_columns`: ordered list of 2 to 5 factor column indices. Factor positions
  in margins refer to this order.
- `margins`: non-empty list of margins. Each margin is a list of zero-based
  factor positions in increasing order without repeats. Margins cannot repeat.
  For example, `[[0], [0, 1]]` asks for the first factor main effect and the
  first-by-second factor interaction. Main effects and interactions are allowed.
- `confidence_level`: confidence level for plain confidence intervals, default
  `0.95`.
- `weights`: weighting rule, currently only `"proportional"`. See the method
  below.
- `alpha` is not used because this analysis reports adjusted means and
  confidence intervals only.

All parameters are echoed in the result.

## Results

- Response column index and title.
- Factors with their column indices, level names, and level order.
- Counts of rows used and excluded.
- Residual degrees of freedom and residual mean square from the full factorial
  fit.
- One row per level combination of every requested margin. Each row contains
  the margin index and source label, factor positions, level indices, level
  names, an `available` flag, adjusted mean, standard error, df, confidence
  limits, and an optional note.
- Assumption and estimability checks, plus a plain-language summary.

## Method

The underlying model is the ordinary between-subjects N-way factorial model
with all interactions, fitted by least squares. It matches the N-way ANOVA fit
and returns the same pooled residual mean square `MS_residual` and residual
degrees of freedom `df_residual`.

Let `N` be the number of kept rows. For every observed cell `c`, let `n_c` be
its sample count and `ybar_c` its observed mean. The full factorial model is
saturated at the cell means, so observed cell means are independent estimates
with variance `sigma^2 / n_c`, where `sigma^2` is estimated by `MS_residual`.

For a requested margin `M`, fix a combination `m` of margin levels. Let `O` be
the factors not in `M`. For each combination `o` of `O` levels, let `N_o` be
the total number of kept rows with those `O` levels. The proportional weight is

`w_{m,o} = N_o / N`.

The adjusted mean is the weighted average of the observed cell means:

`estimate(m) = sum_o w_{m,o} * ybar_{(m,o)}`.

The standard error is

`SE(m) = sqrt(MS_residual * sum_o (w_{m,o}^2 / n_{(m,o)}))`.

The plain confidence interval is

`estimate(m) +/- t(1 - (1 - confidence_level) / 2, df_residual) * SE(m)`.

A margin combination is not estimable when any required cell with positive
weight is empty. For example, in a design with an empty cell, the affected
margin rows and their parent margins report `available = false` with a note.
An unavailable row has null estimate, standard error, df, and confidence
limits. If the model has no residual degrees of freedom, all adjusted means
are unavailable with a note because confidence intervals cannot be computed.

Values are scaled by a power of two before computation for numerical stability.
Reported estimates, standard errors, confidence limits, and `MS_residual` are
scaled back; standard errors and CI limits scale linearly.

The full design matrix has one column per combination of factor levels,
including the intercept. If the selected factors create more than 10,000 design
columns, the analysis returns HTTP 422 with a clear input error before building
the design matrix.

## Reference implementation

Golden tests compare estimates, standard errors, residual df, residual mean
square, and confidence intervals with R 4.6.2 and `emmeans` 2.0.5:

```r
fit <- lm(y ~ F1 * F2 * F3, data = long)
emm <- emmeans(fit, ~ F1, weights = "proportional")
summary(emm, level = 0.95)
```

The R generator sets factor levels to the table's level order. The golden
fixture is `backend/tests/golden/n_way_anova_means/`.

Covered cases:

- balanced 3-way design with main effects, two-way interaction, and three-way interaction
- unbalanced 3-way design with proportional weights and a 90% confidence level
- unbalanced 3-way design in factor order C, A, B
- 3-way design with one empty cell and non-estimable means
- 2-way design with missing response and factor values

## Graph

An adjusted-means graph with plain confidence intervals and optional Holm comparison
brackets for the plotted margin is available through
`POST /api/tables/{table_id}/graphs/n-way-anova-means`, with export and saved
settings. See `docs/graphs/n-way-anova-means.md`.

## Known differences and limits

- Only proportional weights are available. Equal-cell weights are not offered.
  Proportional weights differ from observed marginal means when cell counts are
  unequal.
- Adjusted means are model-adjusted level means. They are not the observed
  marginal means reported by the N-way ANOVA result.
- Confidence intervals are plain, not simultaneous, and are not adjusted for
  multiple comparisons. Pairwise and simple-effect comparisons with explicit
  multiple-comparison adjustment are in `n-way-anova-comparisons`; see
  `docs/stats/n-way-anova-comparisons.md`.
- Empty cells and non-estimable means return unavailable rows with notes; they
  do not fail the request.
- Ordinary between-subjects ANOVA only. Repeated-measures and mixed models are
  separate analyses.
- Each factor must have at least two levels. At least one complete row is required.
