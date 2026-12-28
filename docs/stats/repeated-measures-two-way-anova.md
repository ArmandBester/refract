# Repeated-measures two-way ANOVA (mixed design)

Repeated-measures two-way ANOVA with one between-subjects factor (Factor A) and
one within-subjects factor (Factor B), measured on the same subjects. Refract
implements it for Grouped tables only. It reports the between-subjects and
within-subject F tests, partial eta squared, the full ANOVA table, Mauchly's
test of sphericity on the pooled within-group covariance, Greenhouse-Geisser
and Huynh-Feldt corrected p-values for Factor B and the A x B interaction, cell
summaries and marginal means, an assumption checklist, and a plain-language
summary.

Reference implementations: base R 4.6.2 `aov(y ~ A * B + Error(subject))` for
the between- and within-subject F tests, sums of squares, degrees of freedom,
and p-values; base R `stats::mauchly.test(lm(cbind(B1..Bb) ~ A), X = ~1)` for
Mauchly's W and p-value; and the published Greenhouse-Geisser (1959) and
Huynh-Feldt (1976) epsilon formulas for the mixed design. The golden fixture is
generated from base R.

## Parameters

Every option is an explicit Pydantic field, validated by the API and echoed in
`result.params`:

| Parameter | Default | Constraints / choices | Meaning |
| --- | --- | --- | --- |
| `alpha` | `0.05` | `0 < x < 1` | Rejection threshold for the omnibus decisions, checklist notes, and sphericity warning |

## Data layout and preparation

- **Grouped tables only.** Column, XY, and other table kinds return HTTP 422
  with a plain-language detail.
- **Factor A (between subjects):** levels come from resolved group headers, in
  first-appearance order, and are echoed in `result.factor_a_levels` and
  `result.groups`. Ungrouped columns become their own one-column groups.
- **Factor B (within subjects):** levels come from matching subcolumn titles
  across all Factor A groups, in first-appearance order, echoed in
  `result.factor_b_levels`.
- **Complete design:** every Factor A group must contain exactly one column per
  Factor B level. A group that repeats a subcolumn title or has a different set
  of titles returns HTTP 422. At least two Factor A levels and two Factor B
  levels are required.
- **Rows are subjects within each Factor A group.** Each subject is measured at
  every Factor B level. Rows with a missing or non-numeric cell in any Factor B
  condition within that group are excluded listwise and counted per group and in
  total in `result.rows`. A group with no complete subjects returns HTTP 422.
- **Parsing:** each column is parsed with the shared column parser
  (`column_data.py`): cells are trimmed, empty cells count as `missing`, and
  non-numeric/non-finite cells count as `non_numeric`; both are ignored in the
  ANOVA and counted in cell summaries.
- **Scaling:** all numeric values are divided by a power of two near the maximum
  absolute value before computation. Dividing by a power of two preserves exact
  differences and zeros while preventing overflow on extreme finite data.
  Means and SDs are multiplied back; sums of squares and mean squares are
  multiplied by the scale squared. F statistics, p-values, partial eta squared,
  and sphericity diagnostics are unchanged.

## ANOVA decomposition

Let `a` be the number of Factor A levels, `b` the number of Factor B levels,
`n_g` the number of complete subjects in Factor A group `g`, and
`N = Σ_g n_g` the total number of subjects. Let `y_gij` be the value for subject
`i` in group `g` at Factor B level `j`; `ȳ` is the grand mean, `ȳ_g··` the group
mean, `ȳ_gi·` the subject mean, `ȳ_·j` the Factor B marginal mean, and `ȳ_g·j`
the cell mean.

Between-subjects stratum:

- `SS_A = b Σ_g n_g (ȳ_g·· - ȳ)^2`, `df_A = a - 1`
- `SS_subjects(A) = b Σ_g Σ_i (ȳ_gi· - ȳ_g··)^2`, `df_subjects(A) = N - a`
- `MS_A = SS_A / df_A`, `MS_subjects(A) = SS_subjects(A) / df_subjects(A)`
- `F_A = MS_A / MS_subjects(A)`, `p_A = P(F(df_A, df_subjects(A)) ≥ F_A)`
- Partial eta squared: `SS_A / (SS_A + SS_subjects(A))`

Within-subjects stratum:

- `SS_B = N Σ_j (ȳ_·j - ȳ)^2`, `df_B = b - 1`
- `SS_AB = Σ_g n_g Σ_j (ȳ_g·j - ȳ_g·· - ȳ_·j + ȳ)^2`, `df_AB = (a - 1)(b - 1)`
- `SS_error = Σ_g Σ_i Σ_j (y_gij - ȳ_gi· - ȳ_g·j + ȳ_g··)^2`,
  `df_error = (N - a)(b - 1)`
- `MS_B = SS_B / df_B`, `MS_AB = SS_AB / df_AB`, `MS_error = SS_error / df_error`
- `F_B = MS_B / MS_error`, `F_AB = MS_AB / MS_error`
- `p = P(F(df_effect, df_error) ≥ F)` for each effect
- Partial eta squared: `SS_effect / (SS_effect + SS_error)`

Total: `SS_total = Σ_g Σ_i Σ_j (y_gij - ȳ)^2`, `df_total = N b - 1`.

If the subjects-within-A error sum of squares is zero up to a relative tolerance
of `1e-12` of `SS_total`, `F_A` is reported as unavailable with an explicit note.
If the within-subject error sum of squares is zero up to the same tolerance,
`F_B` and `F_AB` are reported as unavailable with an explicit note. When
`N - a <= 0` (no subjects beyond the Factor A group means), F tests are
unavailable with a note that more complete subjects than Factor A groups are
required. Sums of squares and degrees of freedom are still reported.

For the golden fixture, the unbalanced case (8 subjects in one Factor A group,
12 in the other) matches base R `aov(y ~ A * B + Error(subject))`, which uses
the model-based sums of squares within each error stratum in the order Factor
A, Factor B, then the A x B interaction.

## Sphericity diagnostics

Sphericity applies to Factor B: all pairwise differences between Factor B levels
must have equal variance. The univariate Factor B and interaction F tests
assume sphericity. Refract uses the pooled within-group covariance matrix,
which removes between-group mean differences:

- `S_p = Σ_g (n_g - 1) S_g / (N - a)`, where `S_g` is the sample covariance
  matrix (denominator `n_g - 1`) of the Factor B columns for complete subjects
  in group `g`, using only groups with `n_g ≥ 2`.
- Let `C` be an orthonormal contrast matrix of shape `b × (b - 1)` spanning the
  subspace orthogonal to the intercept, `S_C = Cᵀ S_p C`, and `d = b - 1`.
- **Mauchly's test:** `W = det(S_C) / (tr(S_C) / d)^d`. With `n_df = N - a` and
  `ρ = 1 - (2d² + d + 2) / (6 d n_df)`, the chi-square statistic is
  `χ² = -n_df ρ ln(W)` with `df = d(d + 1) / 2 - 1`. Refract reports `W`, `df`,
  and the p-value from R's `stats::mauchly.test()`, which uses Box's
  second-order correction (a weighted combination of chi-square tail
  probabilities with `df` and `df + 4`).
- **Greenhouse-Geisser epsilon:** `ε_GG = (tr S_C)² / (d tr(S_C²))`, clamped to
  `[1 / d, 1]`. Corrected degrees of freedom are `ε_GG · df_effect` and
  `ε_GG · df_error`; the corrected p-value is the upper F tail with these
  degrees of freedom.
- **Huynh-Feldt epsilon:** `ε_HF = min(1, (N d ε_GG - 2) / (d (N - a - d ε_GG)))`,
  where `N` is the total number of subjects and `a` is the number of Factor A
  groups. With one group this reduces to the one-way repeated-measures formula.
  The same correction is applied to `df_effect` and `df_error`.

With two Factor B levels, sphericity holds automatically: Mauchly's test is
marked not applicable, both epsilons are `1`, and the corrected p-values equal
the uncorrected p-values. For three or more Factor B levels, diagnostics require
more error degrees of freedom than conditions (`N - a >= b`) and a
positive-definite contrast covariance matrix. The contrast basis uses a reduced
QR decomposition. Calculation stops with an unavailable result if the basis or
triangular diagonal is not finite, the triangular diagonal is rank deficient
(smallest entry at or below `1e-12` times the largest), or any contrast
covariance value is not finite. The symmetric eigenvalue decomposition must
succeed with finite eigenvalues. A smallest eigenvalue at or below `1e-12`
times the largest marks the matrix as singular. Near-collinear contrasts above
this rank threshold stay computable. Otherwise diagnostics are reported as
unavailable with a clear note. Mauchly's p-value is an approximation; a
non-significant result does not prove sphericity, so epsilon estimates and
corrected p-values are always reported.

## Residual normality and checklist

Shapiro-Wilk is run descriptively on the within-subject residuals
`y_gij - ȳ_gi· - ȳ_g·j + ȳ_g··`. The assumption checklist covers numeric data,
complete subjects, complete design, between-subjects error variance,
within-subject error variance, approximately normal residuals, sphericity, and
the independent-subjects design. The design check cannot be tested
automatically; it reminds the user that rows within each Factor A group are
independent subjects and each subject is measured at every Factor B level.

## API and frontend

Simple main effects and pairwise post-hoc tests for this design are a separate
endpoint; see
[repeated-measures-simple-effects.md](repeated-measures-simple-effects.md).

- Endpoint: `POST /api/tables/{table_id}/analyses/repeated-measures-two-way-anova`
  with an optional JSON body containing `alpha`.
- Backend modules: `app/stats/repeated_measures_two_way_anova.py`,
  `repeated_measures_two_way_anova_models.py`,
  `repeated_measures_two_way_anova_checks.py`, and
  `repeated_measures_two_way_anova_summary.py`.
- Frontend: `RepeatedMeasuresTwoWayAnovaPanel.tsx` and
  `RepeatedMeasuresTwoWayAnovaResultView.tsx` render on Grouped table pages. The
  frontend only displays backend values.

## Validation

- Golden fixture: `backend/tests/golden/repeated_measures_two_way_anova/` with
  `input.csv`, base R `generate.R`, committed `expected.json`, and
  `test_repeated_measures_two_way_anova_golden.py`. Cases cover a balanced 2x3
  design, an unbalanced 2x2 design, the same design with alpha 0.01, a 2x4
  sphericity violation, missing and non-numeric rows, negative values, zero
  within error variance, zero between error variance, a single subject per
  group, three Factor A groups with two Factor B levels, and a near-collinear
  sphericity case (one Factor B condition almost an exact linear combination
  of the other three, smallest-to-largest contrast eigenvalue ratio about
  `2.7e-7`).
- The R generator computes F, df, and p from base R
  `aov(y ~ A * B + Error(subject))`; Mauchly's W and p-value from base R
  `stats::mauchly.test(lm(cbind(B1..Bb) ~ A), X = ~1)`; and Greenhouse-Geisser
  and Huynh-Feldt epsilons and corrected p-values from the published formulas
  with `pf()`.
- Unit and Hypothesis tests:
  `backend/tests/unit/test_repeated_measures_two_way_anova.py` cover known
  values, design input errors, scale/translation/row-order invariance, automatic
  sphericity with two Factor B levels, sphericity violation detection and
  corrections, zero error variances, a single subject per group, mixed-cell
  counts, alpha echo, extreme-value JSON safety, and bounded p-values and effect
  sizes. API tests in `backend/tests/api/test_analyses.py` cover defaults,
  validation, recomputation after edits, and owner scoping.

## Known differences and limitations

- Only complete subjects within each Factor A group are analyzed; missing cells
  are not handled by a mixed model yet.
- One between-subjects factor and one within-subjects factor only. Two
  within-subjects factors, more than two factors, and between-subject covariates
  are not implemented.
- The Huynh-Feldt formula is the mixed-design version using total subjects and
  the number of between-subject groups; one-way repeated-measures ANOVA uses the
  one-group version.
- Mauchly's test uses the pooled within-group covariance matrix, matching base R
  `mauchly.test(lm(cbind(...) ~ A))` and common software.
- Mauchly's p-value follows R's Box second-order approximation rather than the
  simpler first-order chi-square approximation.
- Unbalanced Factor A group sizes are supported with model-based sums of squares
  matching base R `aov`; Type II/Type III sums of squares are not offered.
- No corrected confidence intervals or repeated-measures post-hoc comparisons
  are included in this slice.

## References

- Greenhouse, S. W., & Geisser, S. (1959). On methods in the analysis of profile
  data. *Psychometrika*, 24(2), 95-112.
- Huynh, H., & Feldt, L. S. (1976). Estimation of the Box correction for degrees
  of freedom from sample data in randomized block and split-plot designs.
  *Journal of Educational Statistics*, 1(1), 69-82.
- Mauchly, J. W. (1940). Significance test for sphericity of a normal
  n-variate distribution. *Annals of Mathematical Statistics*, 11(2), 204-209.
- Box, G. E. P. (1954). Some theorems on quadratic forms applied in the study of
  analysis of variance problems, I. *Annals of Mathematical Statistics*, 25(2),
  290-302.
- R Core Team. `stats::aov`, `stats::mauchly.test`, `stats::pf` (R 4.6.2).
