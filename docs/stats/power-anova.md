# Power and sample size: one-way ANOVA

Endpoint: `POST /api/projects/{project_id}/power/anova`

Implements R `stats::power.anova.test` for balanced one-way ANOVA.

Parameters:
- `groups`: number of groups (at least 2).
- `effect_size`: Cohen's f.
- `alpha`: significance level.
- `n`: observations per group. Provide either `n` or `power`.
- `power`: target power. Provide either `n` or `power`.

Reference: R `stats::power.anova.test`.
