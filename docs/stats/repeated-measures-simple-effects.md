# Repeated-measures simple effects (post-hoc tests)

Repeated-measures simple-effects post-hoc tests follow up a mixed-design
repeated-measures two-way ANOVA on Grouped tables. They answer which Factor B
levels differ within each Factor A group, and which Factor A groups differ at
each Factor B level.

## Design and data preparation

- Table kind: Grouped only. Resolved group headers are **Factor A** levels
  (between subjects). Matching subcolumn titles across groups are **Factor B**
  levels (within subjects). The order is first appearance for both factors.
- Each Factor A group must contain exactly one column per Factor B level, and
  every group must contain the same Factor B levels. Every Factor A group needs
  at least one complete subject.
- Rows within each Factor A group are subjects. A subject row with a missing,
  blank, non-numeric, or non-finite cell in any Factor B condition is excluded
  listwise within that group and counted in `rows` (total and per group).
- Values are divided by a power of two before computation and rescaled on
  output (sums of squares by the square, means and confidence limits by the
  scale factor, effect sizes and tests unchanged), so very large finite values
  do not overflow. Very small absolute differences can be lost near the
  floating-point limit when raw values are extreme; this is a floating-point
  data representation limit, not a rescaling error.

## Error term option

`error_term` selects the error term for the simple main effects and pairwise
comparisons:

- `separate` (default): each Factor B simple effect and paired comparison uses
  its own Factor A group's error variance, and each Factor A simple effect and
  unpaired comparison uses the error variance at that Factor B level.
- `pooled`: uses the mixed ANOVA error terms. Factor B simple effects and paired
  comparisons use the pooled within-subject residual error term. Factor A
  simple effects and unpaired comparisons use the combined pooled within-cells
  error term (between-subjects error plus within-subject residual).

The error term is echoed in `params` and shown in the summary, checklist, and
frontend. Both options assume complete subjects and the same design checks.

## Simple main effects

### Factor B within each Factor A group

For group `g` with `n_g` complete subjects and `b` Factor B levels, let
`ȳ_g··` be the group grand mean and `ȳ_g·j` the mean at Factor B level `j`.

- `SS_B = n_g Σ_j (ȳ_g·j − ȳ_g··)²`
- `df1 = b − 1`
- `partial η² = SS_B / (SS_B + SS_error)`

With `error_term = "separate"` (default):

- `SS_error = Σ_i Σ_j (y_gij − ȳ_gi· − ȳ_g·j + ȳ_g··)²`
- `df2 = (n_g − 1)(b − 1)`
- `F = (SS_B / df1) / (SS_error / df2)`, upper F-tail p-value with `(df1, df2)`
- Matches base R `aov(y ~ condition + Error(subject))` on the group's long data.
  With `n_g < 2` the effect is unavailable (note: at least two complete
  subjects are required). If `SS_error <= 1e-12 · SS_total` for that group,
  error variance is reported as zero and F is unavailable with a note. Sums of
  squares and degrees of freedom are still returned.

With `error_term = "pooled"`:

- `SS_error = SS_within = Σ_g Σ_i Σ_j (y_gij − ȳ_gi· − ȳ_g·j + ȳ_g··)²`
- `df2 = (N − a)(b − 1)`, where `N` is the total number of complete subjects
  and `a` is the number of Factor A groups
- `F = (SS_B / df1) / (SS_within / df2)`, upper F-tail p-value with `(df1, df2)`
- The same pooled `SS_error` and `df2` are reported for every Factor A group.
  If `df2 <= 0` the effect is unavailable with a zero-degrees-of-freedom note.
  If `SS_within <= 1e-12 · SS_total`, error variance is reported as zero and F
  is unavailable. A group with one complete subject can still have a computable
  pooled-error Factor B effect because the error is pooled across groups.

### Factor A at each Factor B level

For Factor B level `j` with `a` Factor A groups and total complete subjects
`N = Σ_g n_g`, let `ȳ_g·j` be the group mean and `ȳ_··j` the grand mean.

- `SS_A = Σ_g n_g (ȳ_g·j − ȳ_··j)²`
- `df1 = a − 1`
- `partial η² = SS_A / (SS_A + SS_error)`

With `error_term = "separate"` (default):

- `SS_error = Σ_g Σ_i (y_gij − ȳ_g·j)²`
- `df2 = N − a`
- `F = (SS_A / df1) / (SS_error / df2)`, upper F-tail p-value with `(df1, df2)`
- Matches base R `aov(y ~ A)` on the long data for that Factor B level. If
  `N − a <= 0` (for example, one subject per group), the effect is unavailable
  with a note. If `SS_error <= 1e-12 · SS_total` for that level, error variance
  is reported as zero and F is unavailable.

With `error_term = "pooled"`:

- `SS_subjects = b Σ_g Σ_i (ȳ_gi· − ȳ_g··)²` with degrees of freedom `N − a`
  is the mixed ANOVA between-subjects error term.
- `SS_error = SS_pooled = SS_subjects + SS_within = Σ_g Σ_i Σ_j (y_gij − ȳ_g·j)²`
  is the combined pooled within-cells error term.
- `df2 = b(N − a)` (`df_subjects + df_within`)
- `F = (SS_A / df1) / (SS_pooled / df2)`, upper F-tail p-value with `(df1, df2)`
- The same pooled `SS_error` and `df2` are reported for every Factor B level.
  If `df2 <= 0` the effect is unavailable with a zero-degrees-of-freedom note.
  If `SS_pooled <= 1e-12 · SS_total`, error variance is reported as zero and F
  is unavailable.

## Pairwise simple-effect comparisons

All pairs of levels are compared within each simple-effect family.

### Factor B within each Factor A group (paired comparisons)

For each Factor A group and each pair of Factor B levels `(u, v)`, use the
aligned differences `d_i = y_giu − y_giv` over the group's complete subjects
(`n = n_g` pairs). A pair requires `n >= 2` in both options.

With `error_term = "separate"` (default):

- `mean difference = mean(d)`, `t = mean(d) / (sd(d) / √n)`, `df = n − 1`
- Two-sided p-value from the t distribution with `df = n − 1`
- Confidence interval for the mean difference: `mean(d) ± t_{1−α/2, df} · sd(d)/√n`
- Effect size: paired Cohen's `d_z = mean(d) / sd(d)`, with a noncentral-t
  confidence interval. Bounds are the noncentrality parameters that solve
  `P(T_df(δ) ≤ t) = 1 − α/2` and `α/2`, divided by `√n`, matching the root
  inversion used for Hedges' g. The interval uses `confidence_level`.
- Matches base R `t.test(x, y, paired = TRUE, conf.level = ...)`.
- Available only when `n >= 2` and the differences are not all identical
  (`sd(d) > 0`). Otherwise the comparison is unavailable with a note ("Requires
  at least 2 complete pairs" or "All paired differences are identical; the t
  statistic is undefined"); no p-value, interval, or effect size is reported.

With `error_term = "pooled"`:

- `mean difference = ȳ_gu − ȳ_gv`
- `SE = √(2 · MS_within / n_g)` with `MS_within = SS_within / ((N − a)(b − 1))`
- `t = mean difference / SE`, `df = (N − a)(b − 1)`
- Two-sided p-value from the t distribution with that `df`
- Confidence interval: `mean difference ± t_{1−α/2, df} · SE`
- Effect size: pooled standardized mean difference
  `d = mean difference / √(2 · MS_within)`, with a noncentral-t confidence
  interval using the t statistic and `df`, divided by `√n_g`. Frontend labels
  this `d (pooled)` instead of `d_z`.
- Matches `emmeans::contrast(emmeans(fit, ~ B | A, df = df_within), "pairwise")`
  for the split-plot model `aov(y ~ A * B + Error(subject))`.
- Available only when `n >= 2` and the pooled within-subject error term has
  positive degrees of freedom and positive error variance. Otherwise unavailable
  with a note and no p-value, interval, or effect size.

### Factor A at each Factor B level (unpaired comparisons)

For each Factor B level and each pair of Factor A groups `(A, B)` with `n_a`
and `n_b` complete subjects:

With `error_term = "separate"` (default):

- Equal-variance (Student) t test: pooled variance
  `s²_p = ((n_a − 1)s²_a + (n_b − 1)s²_b) / (n_a + n_b − 2)`,
  `SE = s_p √(1/n_a + 1/n_b)`, `t = (mean_a − mean_b) / SE`, `df = n_a + n_b − 2`.
- Two-sided p-value from the t distribution with `df = n_a + n_b − 2`.
- Confidence interval for the mean difference: `(mean_a − mean_b) ± t_{1−α/2, df} · SE`.
- Effect size: Hedges' `g = d · (1 − 3 / (4 df − 1))` with
  `d = (mean_a − mean_b) / s_p`, and a noncentral-t confidence interval using
  `n_eff = n_a n_b / (n_a + n_b)`, `t = d √n_eff`, and the same noncentral-t
  bounds as the mean-comparison post-hoc tests. Reported as `effect_size`,
  `effect_size_ci_lower`, `effect_size_ci_upper`.
- Matches base R `t.test(x, y, var.equal = TRUE, conf.level = ...)`.
- Available only when `n_a >= 2` and `n_b >= 2` and the pooled standard error is
  positive. Otherwise the comparison is unavailable with a note ("Requires at
  least 2 complete subjects in each Factor A group" or "Pooled standard error is
  zero; the t statistic is undefined").

With `error_term = "pooled"`:

- `SE = √(MS_pooled · (1/n_a + 1/n_b))` with
  `MS_pooled = SS_pooled / (b(N − a))`
- `t = (mean_a − mean_b) / SE`, `df = b(N − a)`
- Two-sided p-value from the t distribution with that `df`
- Confidence interval: `(mean_a − mean_b) ± t_{1−α/2, df} · SE`
- Effect size: Hedges' `g = d · J(df)` with `d = (mean_a − mean_b) / √MS_pooled`
  and `J(df) = 1 − 3 / (4 df − 1)`. The noncentral-t confidence interval uses
  the t statistic and `df`, divided by `√n_eff` and multiplied by `J(df)`, where
  `n_eff = n_a n_b / (n_a + n_b)`.
- Matches `emmeans::contrast(emmeans(fit, ~ A | B, df = df_pooled), "pairwise")`
  for the split-plot model, with effect sizes from the same pooled-error
  formulas.
- Available whenever the pooled error term has positive degrees of freedom and
  positive error variance. Because the error is pooled, a group with one
  complete subject can still take part in between-group comparisons under
  `pooled` (unlike `separate`).

The comparisons are ordered by Factor A group then Factor B level pairs for
the paired tests, and by Factor B level then Factor A group pairs for the
unpaired tests.

## Multiple-comparison adjustment

Adjustment is applied **within each simple-effect family**:

- One family per Factor A group for the paired Factor B comparisons.
- One family per Factor B level for the unpaired Factor A comparisons.

This is the same for both `error_term` options. Unavailable comparisons are
excluded from their family. Methods are `holm` (default), `bonferroni`,
`benjamini_hochberg`, `benjamini_krieger_yekutieli`, and `none` (no adjustment).
Adjusted methods reuse the shared `adjust_p_values` implementation (see
[multiple-t-tests.md](multiple-t-tests.md)). Each comparison reports the raw
`p_value` and `p_adjusted`; with `none`, no adjustment is applied and
`p_adjusted` equals `p_value`. `rejected` is `p_adjusted <= alpha` for available
comparisons and `null` for unavailable ones. The omnibus simple-effect F tests
are not included in these adjustment families. Confidence intervals are
pointwise and not adjusted for multiple comparisons.

## Parameters and outputs

- `adjustment` (`holm` default, `bonferroni`, `benjamini_hochberg`,
  `benjamini_krieger_yekutieli`, `none`), `error_term` (`separate` default,
  `pooled`), `alpha` (`0 < alpha < 1`, default `0.05`), and `confidence_level`
  (`0 < confidence_level < 1`, default `0.95`). All are echoed in `params`.
- Lists: `simple_effects_b`, `simple_effects_a`, `within_comparisons`,
  `between_comparisons`; plus `factor_a_levels`, `factor_b_levels`, `groups`,
  `rows`, `checks`, and a plain-language `summary`.

## Assumption checklist

The checklist covers numeric data, complete subjects, complete design, whether
all simple effects are computable, multiple-comparison control (method, family
definition, and unavailable comparisons excluded from adjustment), sphericity,
equal variances, and the independent/paired design. Sphericity and equal
variances are assumption reminders, not tests: within-subject simple effects
and paired comparisons assume sphericity for three or more Factor B levels
(pooled diagnostics are in the repeated-measures two-way ANOVA panel), and
between-subjects simple effects and unpaired comparisons assume equal variances
across Factor A groups (not tested here). With `error_term = "pooled"`, the
checklist also notes that the pooled within-subject error assumes equal error
variance across Factor A groups. The design check cannot be tested
automatically.

## API and frontend

- Endpoint: `POST /api/tables/{table_id}/analyses/repeated-measures-simple-effects`
  with an optional JSON body containing `adjustment`, `error_term`, `alpha`, and
  `confidence_level`.
- Backend modules: `app/stats/repeated_measures_simple_effects.py`,
  `repeated_measures_simple_effects_models.py`,
  `repeated_measures_simple_effects_comparisons.py`,
  `repeated_measures_simple_effects_pooled.py`,
  `repeated_measures_simple_effects_checks.py`, and
  `repeated_measures_simple_effects_summary.py`; `noncentral_t_interval` was
  factored out of `app/stats/posthoc.py` and reused.
- Frontend: `RepeatedMeasuresSimpleEffectsPanel.tsx` (error-term, adjustment,
  alpha, and confidence-level controls) and
  `RepeatedMeasuresSimpleEffectsResultView.tsx` render on Grouped table pages
  after the two-way repeated-measures panel. The frontend only displays backend
  values.

## Validation

- Golden fixture: `backend/tests/golden/repeated_measures_simple_effects/` with
  `input.csv`, R `generate.R`, committed `expected.json`, and
  `test_repeated_measures_simple_effects_golden.py` (run the generator from the
  repository root with `Rscript
  backend/tests/golden/repeated_measures_simple_effects/generate.R`). The
  generator requires R 4.6.2 and the `emmeans` package (tested with 2.0.5) for
  the pooled-error cases. Fifteen cases cover the 11 separate-error cases
  (balanced 2x3 with Holm, unbalanced 2x3, 3x3 with Benjamini-Hochberg, 3x2
  with Bonferroni, BKY,
  no adjustment, alpha 0.01 with confidence level 0.90, missing/mixed rows,
  negative values, zero within error in one group only, and a single subject in
  one group) and four pooled-error cases (balanced 2x3 with Holm, unbalanced 2x3
  with Bonferroni, 3x3 with Benjamini-Hochberg, and missing/mixed rows with no
  adjustment).
- The separate-error reference uses base R: `aov(y ~ condition + Error(subject))`
  for Factor B simple main effects, `aov(y ~ A)` for Factor A simple main
  effects, `t.test(..., paired = TRUE)` and `t.test(..., var.equal = TRUE)` for
  pairwise comparisons, `p.adjust`/the ported BKY two-stage procedure for
  adjustment, and `uniroot` on `pt(..., ncp = )` for the noncentral-t intervals.
  The pooled-error reference fits `aov(y ~ A * B + Error(subject))`, uses
  `emmeans::emmeans`, `joint_tests`, and `contrast(..., "pairwise")` with the
  explicit pooled degrees of freedom for comparisons and F tests (checking the
  emmeans F ratio against the exact mixed-ANOVA sums-of-squares F), and uses the
  same noncentral-t formulas for pooled effect sizes.
- Unit and Hypothesis tests:
  `backend/tests/unit/test_repeated_measures_simple_effects.py` cover defaults,
  adjustment families, unavailable comparisons excluded from families, design
  input errors, scale/translation/row-order invariance, unavailable simple
  effects and comparisons, mixed-cell counts, alpha/confidence echo and effects,
  extreme-value JSON safety, bounded p-values, pooled simple effects and
  comparisons, pooled unavailable edges, and pooled handling of zero separate
  error in one group. API tests in `backend/tests/api/test_analyses.py` cover
  defaults, validation, recomputation after edits, pooled recomputation, and
  owner scoping.

## Known differences and limitations

- Complete subjects only; missing cells are not handled by a mixed model yet.
- No sphericity correction or sphericity test is recomputed inside this slice:
  within-subject simple-effect F tests and paired comparisons assume sphericity.
  See [repeated-measures-two-way-anova.md](repeated-measures-two-way-anova.md)
  for Mauchly, Greenhouse-Geisser, and Huynh-Feldt diagnostics.
- Between-subjects simple effects and unpaired comparisons support separate
  errors per Factor B level (default) or the pooled mixed-ANOVA error term, and
  assume equal variances; no Welch/Games-Howell option is offered for this
  slice.
- No studentized-range (Tukey-style) or simultaneous confidence-interval option;
  intervals are pointwise per comparison.
- One between-subjects factor and one within-subjects factor only.
