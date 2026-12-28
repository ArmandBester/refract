# Repeated-measures ANOVA

One-way repeated-measures ANOVA comparing two or more conditions measured on
the same subjects. Refract implements it for Grouped tables only, with one
column per condition and one row per subject. It reports the univariate F test,
partial eta squared, the full ANOVA table, Mauchly's test of sphericity,
Greenhouse-Geisser and Huynh-Feldt corrected p-values, condition summaries, an
assumption checklist, and a plain-language summary. With two conditions, the F
test is equivalent to a paired t test.

Reference implementations: base R 4.6.2
`aov(value ~ condition + Error(subject/condition))` for the univariate F test,
degrees of freedom, and p-value; base R `stats::mauchly.test()` for Mauchly's W
and p-value; and the published Greenhouse-Geisser (1959) and Huynh-Feldt (1976)
epsilon formulas for the one-group repeated-measures design. The golden fixture
is generated from base R.

## Parameters

Every option is an explicit Pydantic field, validated by the API and echoed in
`result.params`:

| Parameter | Default | Constraints / choices | Meaning |
| --- | --- | --- | --- |
| `alpha` | `0.05` | `0 < x < 1` | Rejection threshold for the omnibus decision, checklist notes, and sphericity warning |

## Conditions and data preparation

- **Grouped tables only.** Repeated-measures ANOVA needs paired rows, so each
  resolved group must be exactly one column. A group that pools replicate
  columns returns HTTP 422 with a plain-language detail. Column, XY, and other
  table kinds are not supported.
- **Rows are subjects.** Each table row is one subject or matched block;
  conditions are compared within the row.
- **Resolved groups:** groups are resolved from the whole table with the shared
  rules in `app/stats/grouping.py` and echoed in `result.groups`
  (`group_index`, `title`, `column_index`). All resolved groups are compared;
  there is no separate group-selection parameter.
- **Parsing:** each condition column is parsed with the shared column parser
  (`column_data.py`): cells are trimmed, empty cells count as `missing`, and
  non-numeric/non-finite cells count as `non_numeric`; both are ignored.
- **Complete subjects:** a row is used only when every condition cell in that
  row is numeric and finite. Rows with a missing or non-numeric cell in any
  condition are excluded listwise and counted in `result.rows`.
- **Scaling:** all numeric values are divided by a power of two near the maximum
  absolute value before computation. Dividing by a power of two preserves exact
  differences and zeros while preventing overflow on extreme finite data.
  Condition means, SDs, medians, quartiles, and IQRs are multiplied back;
  sums of squares and mean squares are multiplied by the scale squared. F,
  p-values, partial eta squared, and sphericity diagnostics are unchanged.

The analysis requires a Grouped table with at least two resolved groups and at
least two complete subjects. Other table kinds, one group, or pooled replicate
groups return HTTP 422 with a plain-language detail.

## ANOVA decomposition

Let there be `k` conditions and `n` complete subjects, with `y_ij` the value for
subject `i` in condition `j`, `ȳ` the grand mean, `ȳ_i·` the subject mean, and
`ȳ_·j` the condition mean.

- `SS_total = Σ_i Σ_j (y_ij - ȳ)^2`, `df_total = nk - 1`
- `SS_conditions = n Σ_j (ȳ_·j - ȳ)^2`, `df_conditions = k - 1`
- `SS_subjects = k Σ_i (ȳ_i· - ȳ)^2`, `df_subjects = n - 1`
- `SS_error = Σ_i Σ_j (y_ij - ȳ_i· - ȳ_·j + ȳ)^2`,
  `df_error = (n - 1)(k - 1)`
- `MS_conditions = SS_conditions / df_conditions`
- `MS_error = SS_error / df_error`
- `F = MS_conditions / MS_error`
- `p = P(F(df_conditions, df_error) ≥ F)`
- Partial eta squared: `SS_conditions / (SS_conditions + SS_error)`

`SS_error` is the subject-by-condition interaction residual. If `SS_error` is
zero up to a relative tolerance of `1e-12` of `SS_total`, the within-subject
error variance is zero and F is reported as unavailable with an explicit note.
Fewer than two complete subjects also makes F unavailable. The ANOVA table
still reports the computable sums of squares and degrees of freedom.

## Sphericity diagnostics

Sphericity (circularity) means that all pairwise differences between conditions
have equal variance. The univariate F test assumes sphericity.

Let `S` be the sample covariance matrix of the `k` condition columns and `C` an
orthonormal contrast matrix of shape `k × (k - 1)` whose columns span the
subspace orthogonal to the intercept. Let `S_C = Cᵀ S C` and `p = k - 1`.

- **Mauchly's test:** `W = det(S_C) / (tr(S_C) / p)^p`. With `n_df = n - 1` and
  `ρ = 1 - (2p² + p + 2) / (6 p n_df)`, the chi-square statistic is
  `χ² = -n_df ρ ln(W)` with `df = p(p + 1) / 2 - 1`. Refract reports `W`, `df`,
  and the p-value from R's `stats::mauchly.test()`, which uses Box's
  second-order correction (a weighted combination of chi-square tail
  probabilities with `df` and `df + 4`).
- **Greenhouse-Geisser epsilon:** `ε_GG = (tr S_C)² / (p tr(S_C²))`, clamped to
  the valid interval `[1 / p, 1]`. Corrected degrees of freedom are
  `ε_GG · (k - 1)` and `ε_GG · (n - 1)(k - 1)`; the corrected p-value is the
  upper F tail with these degrees of freedom.
- **Huynh-Feldt epsilon:** `ε_HF = min(1, (n p ε_GG - 2) / (p (n - 1 - p ε_GG)))`,
  with the same correction applied to both degrees of freedom.

With two conditions, sphericity holds automatically: Mauchly's test is marked
not applicable, both epsilons are `1`, and the corrected p-values equal the
uncorrected p-value. For three or more conditions, diagnostics require more
subjects than conditions (`n > k`) and a positive-definite contrast covariance
matrix. The contrast basis uses a reduced QR decomposition; calculation stops
with an unavailable result if the QR decomposition fails, the triangular
diagonal is rank deficient (smallest entry at or below `1e-12` times the
largest), or any basis value is not finite. The contrast covariance matrix must
be finite and its symmetric eigenvalue decomposition must succeed with finite
eigenvalues. A smallest eigenvalue at or below `1e-12` times the largest marks
the matrix as singular. Near-collinear contrasts above this rank threshold stay
computable. Otherwise diagnostics are reported as unavailable with a clear
note. Mauchly's p-value is an approximation; a non-significant result does not
prove sphericity, so epsilon estimates and corrected p-values are always
reported.

## Residual normality and checklist

Shapiro-Wilk is run descriptively on the subject-by-condition interaction
residuals. The assumption checklist covers numeric data, complete subjects,
positive error variance, approximately normal residuals, sphericity, and the
independent-subjects design. The design check cannot be tested automatically;
it reminds the user that rows must be independent subjects and each condition
must be one column.

## API and frontend

- Endpoint: `POST /api/tables/{table_id}/analyses/repeated-measures-anova`
  with an optional JSON body containing `alpha`.
- Backend modules: `app/stats/repeated_measures_anova.py`,
  `repeated_measures_anova_models.py`, `repeated_measures_anova_checks.py`, and
  `repeated_measures_anova_summary.py`.
- Frontend: `RepeatedMeasuresAnovaPanel.tsx` and
  `RepeatedMeasuresAnovaResultView.tsx` render on Grouped table pages. The
  frontend only displays backend values.

## Validation

- Golden fixture: `backend/tests/golden/repeated_measures_anova/` with
  `input.csv`, base R `generate.R`, committed `expected.json`, and
  `test_repeated_measures_anova_golden.py`. Cases cover three and four
  conditions, two conditions, a sphericity violation, missing and non-numeric
  rows, negative values, zero error variance, a single complete subject,
  ungrouped columns, blank-title fallback, insufficient subjects for
  sphericity, and a near-collinear contrast case (one condition almost an exact
  linear combination of the other three, smallest-to-largest contrast eigenvalue
  ratio about `2.8e-7`).
- The R generator computes F, df, and p from base R `aov()`; Mauchly's W and
  p-value from base R `stats::mauchly.test()`; and Greenhouse-Geisser and
  Huynh-Feldt epsilons and corrected p-values from the published formulas.
- Unit and Hypothesis tests: `backend/tests/unit/test_repeated_measures_anova.py`
  cover paired-t equivalence for two conditions, scale/translation/row-order
  invariance, sphericity violation detection, input errors, missing-cell
  counting, zero error variance, insufficient subjects, strict JSON safety, and
  finite bounds. API tests in `backend/tests/api/test_analyses.py` cover
  defaults, validation, recomputation after edits, and owner scoping.

## Known differences and limitations

- Only complete rows are analyzed; there is no mixed-model handling of missing
  cells yet.
- One within-subject factor only. The mixed design with one between-subjects
  factor and one within-subjects factor is implemented separately in
  [repeated-measures-two-way-anova.md](repeated-measures-two-way-anova.md).
  Two within-subject factors and between-subject covariates are not implemented.
- The Huynh-Feldt formula is the one-group repeated-measures version used by
  common software for designs without between-subject factors.
- Mauchly's p-value follows R's `stats::mauchly.test()` Box second-order
  approximation rather than the simpler first-order chi-square approximation.
- No corrected confidence intervals are included in this slice. Pairwise
  repeated-measures post-hoc comparisons are provided by the separate
  [repeated-measures-posthoc.md](repeated-measures-posthoc.md) analysis.
