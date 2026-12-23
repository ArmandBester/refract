# Repeated-measures mixed model

Random-intercept linear mixed model for one within-subject factor, used to
handle missing repeated-measures cells. Refract fits it with maximum likelihood
using NumPy/SciPy and tests the condition effect with a likelihood-ratio test
against an intercept-only random-intercept model, matching `nlme::lme(...,
method = "ML")`.

Reference implementation: R 4.x `nlme::lme` with `method = "ML"` and
`na.action = na.omit`. Golden fixture: `backend/tests/golden/repeated_measures_mixed_model/`.

## Parameters

| Parameter | Default | Constraints | Meaning |
| --- | --- | --- | --- |
| `alpha` | `0.05` | `0 < x < 1` | Rejection threshold for the summary |

## Data preparation

- Grouped tables only; one column per condition.
- Rows are subjects; missing cells are handled by the mixed model using all
  available observations.
- Non-numeric cells are ignored.

## API

`POST /api/tables/{table_id}/analyses/repeated-measures-mixed-model`

## Diagnostics

- Residuals are computed from the fitted condition means.
- Influence checks report Cook's distance and the largest standardized residual
  for each subject. Subjects above the thresholds are flagged.
- A residual plot is built in Python and returned as a Plotly figure.

Backend modules: `app/stats/repeated_measures_mixed_model.py`,
`repeated_measures_mixed_model_models.py`,
`repeated_measures_mixed_model_checks.py`,
`repeated_measures_mixed_model_summary.py`.
