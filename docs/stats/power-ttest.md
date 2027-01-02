# Power and sample size: t tests

Endpoint: `POST /api/projects/{project_id}/power/t-test`

Implements R 4.6.2 `power.t.test` for one-sample, paired, and two-sample t tests.

Parameters:
- `test_type`: `one_sample`, `paired`, or `two_sample`.
- `alternative`: `two_sided`, `less`, or `greater`.
- `alpha`: significance level.
- `effect_size`: Cohen's d.
- `n`: number of observations (per group for two-sample). Provide either `n` or `power`.
- `power`: target power. Provide either `n` or `power`.
- `strict`: strict two-sided interpretation.

Reference: R `stats::power.t.test`.
