# Repeated-measures mixed model

Random-intercept linear mixed model for one within-subject factor, used to
handle missing repeated-measures cells. Refract fits it with maximum likelihood
using NumPy/SciPy and tests the condition effect with a likelihood-ratio test
against an intercept-only random-intercept model, matching `nlme::lme(...,
method = "ML")`.

Reference implementation: R 4.x `nlme::lme` with `method = "ML"` and
`na.action = na.omit`. Estimated marginal means and pairwise contrasts are
computed from `fixef()` and `vcov()` with the same formulas used by the golden
generator. Golden fixture: `backend/tests/golden/repeated_measures_mixed_model/`.

## Numerical method

The per-subject covariance inverse, the fixed-effect gram solve and inverse, and
the residual and Cook-distance solves use the shared SVD helpers in
`app/stats/stable_linear_algebra.py`. A square matrix is treated as rank
deficient when its smallest singular value is at or below
`max(rows, columns) * machine_epsilon * largest_singular_value`. Near-collinear
fits above this threshold keep finite standard errors; this is checked by an R
golden case (`near_collinear.csv`).

The profile likelihood is optimized with an analytic gradient for the variance
components. The R golden generator extracts full-precision variance components
from `lme` because `VarCorr()` rounds to 7 significant digits. Golden comparisons
cover group summaries, log-likelihoods, AIC/BIC, omnibus, variance components,
fixed effects, contrasts, residuals, influence, subject random effects, residual
normality and homogeneity, and missingness summaries.

## Parameters

| Parameter | Default | Constraints | Meaning |
| --- | --- | --- | --- |
| `alpha` | `0.05` | `0 < x < 1` | Rejection threshold for the summary and tests |
| `adjustment` | `"holm"` | `"holm"` or `"bonferroni"` | Multiple-comparison correction for pairwise contrasts |

All options are echoed in the result.

## Data preparation

- Grouped tables only; one column per condition.
- Rows are subjects; missing cells are handled by the mixed model using all
  available observations.
- Non-numeric cells are ignored.
- Fits that are numerically degenerate (exact zero-variance fit, constant
  data, or too few observations for the design) are reported as unavailable.
  The likelihood-ratio test is never reported with a negative statistic.

## Results

- Likelihood-ratio test for the condition effect against an intercept-only
  random-intercept model, with degrees of freedom `conditions - 1`. The fitted and
  null log-likelihoods, plus `AIC` and `BIC` for the full model, are reported in the
  original data units (the internal power-of-two scaling shifts the scaled
  log-likelihood back by `N * log(scale)`).
- Subject random-intercept variance and residual variance, with standard deviations
  and variance-component rows.
- Estimated marginal means (EMMs) per condition, with standard error, degrees of
  freedom, t statistic, and two-sided p-value.
- Pairwise contrasts between EMMs, with estimate, standard error, t statistic,
  raw p-value, adjusted p-value, confidence interval, and rejection flag.
  `df = observations - subjects - conditions + 1`, matching the `nlme` fixed-effect
  degrees of freedom for this design.
- The `holm` method uses unadjusted confidence limits. The `bonferroni` method
  widens confidence limits by the number of comparisons.

## Diagnostics

- Residuals are computed from the fitted condition means. Each residual also has
  a standardized value, `residual / residual_sd`.
- Conditional residuals remove the subject random effect (BLUP) from each
  residual. Subject random effects are reported per subject.
- Residual normality is checked with Shapiro-Wilk.
- Residual variance by condition is checked with Bartlett's test.
- Missing data patterns are reported by subject and by condition, including the
  number of subjects with each pattern of missing conditions.
- Influence checks report Cook's distance and the largest standardized residual
  for each subject. A subject is flagged when Cook's distance exceeds
  `4 / subjects` or the largest standardized residual exceeds `2`.
- A residual plot (residual against fitted value, grouped by condition) is built
  in Python as a Plotly figure.

## Known differences

- Zero, constant, and single-row inputs report the mixed model as unavailable
  instead of returning a negative or misleading likelihood-ratio test; trial
  fits with overflowing or singular covariance matrices are rejected.

- Uses maximum likelihood, not restricted maximum likelihood (REML).
- Supports only a random intercept and one within-subject factor.
- Pairwise inference uses the `nlme`-style fixed-effect degrees of freedom rather
  than Satterthwaite or Kenward-Roger degrees of freedom.

## API

`POST /api/tables/{table_id}/analyses/repeated-measures-mixed-model`

Backend modules: `app/stats/repeated_measures_mixed_model.py`,
`repeated_measures_mixed_model_models.py`,
`repeated_measures_mixed_model_checks.py`,
`repeated_measures_mixed_model_summary.py`, and
`app/graphs/mixed_model_diagnostics.py`.
