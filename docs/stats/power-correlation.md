# Power and sample size: correlation

Endpoint: `POST /api/projects/{project_id}/power/correlation`

Implements R `pwr::pwr.r.test` for Pearson correlation power using the arctanh transformation.

Parameters:
- `effect_size`: correlation r.
- `alternative`: `two_sided`, `less`, or `greater`.
- `alpha`: significance level.
- `n`: number of observations. Provide either `n` or `power`.
- `power`: target power. Provide either `n` or `power`.

Reference: R `pwr::pwr.r.test`.
"""