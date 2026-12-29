# N-way ANOVA pairwise and simple-effect comparisons

## Endpoint

`POST /api/tables/{table_id}/analyses/n-way-anova-comparisons`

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
  in requests refer to this order.
- `requests`: non-empty list of comparison requests. Each request has:
  - `margin`: non-empty list of zero-based factor positions in increasing order
    without repeats. Pairwise comparisons are made between all unordered pairs
    of level combinations of this margin.
  - `by`: list of zero-based factor positions in increasing order without repeats,
    disjoint from `margin`. When empty, comparisons are averaged over the other
    factors. When not empty, comparisons are computed separately within each
    combination of by levels (simple effects).
  - Requests cannot repeat.
- `confidence_level`: confidence level for plain confidence intervals, default
  `0.95`.
- `weights`: weighting rule, currently only `"proportional"`. See the method
  below.
- `adjustment`: multiple-comparison p-value adjustment, currently only `"holm"`.
- `alpha` is not used because this analysis reports comparisons, p-values, and
  confidence intervals only.

All parameters are echoed in the result.

The selected requests can create at most 10,000 comparison rows. A larger request
returns HTTP 422 with a clear input error. The same 10,000 design-column limit as
N-way ANOVA also applies before fitting.

## Results

- Response column index and title.
- Factors with their column indices, level names, and level order.
- Counts of rows used and excluded.
- Residual degrees of freedom and residual mean square from the full factorial
  fit.
- One row per comparison with request index, source labels, margin and by factor
  positions, both margin level combinations and level names, by level combination
  and names, an `available` flag, difference estimate (first minus second),
  standard error, df, t statistic, raw and Holm adjusted p-values, plain
  confidence limits, and an optional note.
- Adjustment summary with method, total, available and unavailable comparison
  counts, number of families, and largest family size.
- Assumption and estimability checks, plus a plain-language summary.

## Method

The underlying model is the ordinary between-subjects N-way factorial model
with all interactions, fitted by least squares. It matches the N-way ANOVA fit
and returns the same pooled residual mean square `MS_residual` and residual
degrees of freedom `df_residual`.

For a request, let the full margin `G` be the union of `margin` and `by`.
Factors not in `G` are averaged over. Let `O` be the factors not in `G`. For
each combination `o` of `O` levels, let `N_o` be the total number of kept rows
with those `O` levels, and let `N` be the total number of kept rows. The
proportional weight is

`w_o = N_o / N`.

For a margin level combination `m` and by level combination `b`, the adjusted
mean is the weighted average of the observed cell means:

`estimate(m, b) = sum_o w_o * ybar_{(m, b, o)}`.

This matches R `emmeans(fit, ~ margin | by, weights = "proportional")`. When
`by` is empty, it matches `emmeans(fit, ~ margin, weights = "proportional")`.
For a simple effect with `margin` equal to one factor and `by` equal to another,
the means are the corresponding margin-by cells in the adjusted-means analysis.

The variance factor of an adjusted mean is

`V(m, b) = sum_o (w_o^2 / n_{(m, b, o)})`,

and its standard error is `sqrt(MS_residual * V(m, b))`.

For a comparison between two distinct margin level combinations `a` and `b`
within the same by group, the cell sets are disjoint. The contrast is

`difference = estimate(a) - estimate(b)`,

with standard error

`SE = sqrt(MS_residual * (V(a) + V(b)))`.

The t statistic is `difference / SE` with `df_residual` degrees of freedom, and
the raw two-sided p-value is `2 * P(T > |t|)`.

Holm adjusted p-values follow base R `p.adjust(..., method = "holm")` and are
computed separately within each by group. A request with empty `by` has one
family; a request with non-empty `by` has one family per by level combination.
Unavailable comparisons are reported with `available = false` and are excluded
from the adjustment family.

Confidence intervals are plain (not adjusted for multiple comparisons):

`difference +/- t(1 - (1 - confidence_level) / 2, df_residual) * SE`.

A comparison is not estimable when either adjusted mean is not estimable. For
example, a required cell with positive weight is empty, or the model has no
residual degrees of freedom. An unavailable comparison has null estimate,
standard error, df, t statistic, raw and adjusted p-values, and confidence
limits.

Values are scaled by a power of two before computation for numerical stability.
Reported estimates, standard errors, confidence limits, and `MS_residual` are
scaled back; standard errors, differences, and CI limits scale linearly.

## Reference implementation

Golden tests compare estimates, standard errors, df, t statistics, raw p-values,
Holm adjusted p-values, and plain confidence intervals with R 4.6.2 and
`emmeans` 2.0.5:

```r
fit <- lm(y ~ F1 * F2 * F3, data = long)
emm <- emmeans(fit, ~ F1 | F2, weights = "proportional")
con <- pairs(emm, adjust = "none")
summary(con, infer = c(TRUE, TRUE), level = 0.95)
```

The R generator computes Holm adjusted p-values with `p.adjust(..., "holm")`
within each by group over available comparisons. It also sets factor levels to
the table's level order. The golden fixture is
`backend/tests/golden/n_way_anova_comparisons/`.

Covered cases:

- balanced 3-way pairwise main effects and two-way interaction margin
- balanced 3-way simple effects with one and two by factors
- unbalanced 3-way pairwise and simple effects with 90% confidence
- unbalanced 3-way design in factor order C, A, B
- 3-way design with one empty cell and non-estimable comparisons
- 2-way design with missing response and factor values
- three-level 3-way design with Holm adjustment within each by group

## Graph

Optional comparison brackets on the N-way adjusted-means graph reuse this analysis
with Holm-adjusted p-values. With graph `bracket_by = []`, the request is the plotted
margin with `by = []`. With non-empty `bracket_by`, the request margin is the plotted
margin without the `bracket_by` factors and `by` is `bracket_by`, so the brackets are
simple effects within each by-group level combination. The graph maps each
comparison to plotted categories by combining margin and by level indices. See
`docs/graphs/n-way-anova-means.md`.

## Known differences and limits

- Only proportional weights are available. Equal-cell weights are not offered.
- Only Holm adjustment is available. Other adjustments are not offered in this
  slice.
- Holm adjustment ignores unavailable comparisons. R `p.adjust()` called on a
  full vector that includes `NA` values counts the `NA` positions in the family
  size; Refract excludes them instead.
- Confidence intervals are plain and are not adjusted for multiple comparisons.
- Simple effects are pairwise comparisons only. Omnibus simple main-effect F
  tests are not included.
- Empty cells and non-estimable comparisons return unavailable rows with notes;
  they do not fail the request.
- Ordinary between-subjects ANOVA only. Repeated-measures and mixed models are
  separate analyses.
- Each factor must have at least two levels. At least one complete row is required.
