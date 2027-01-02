# Power and sample size: chi-square tests

Endpoint: `POST /api/projects/{project_id}/power/chi-square`

Implements chi-square power using the noncentral chi-square distribution.

Parameters:
- `effect_size`: Cohen's w.
- `df`: degrees of freedom.
- `alpha`: significance level.
- `n`: total sample size. Provide either `n` or `power`.
- `power`: target power. Provide either `n` or `power`.

Reference: R `stats::pchisq`/`qchisq` noncentral chi-square.
