# Fisher LSD post-hoc comparisons

Analysis key: `fisher-lsd`

- Code: `backend/app/stats/fisher_lsd.py`, `fisher_lsd_models.py`,
  `fisher_lsd_checks.py`, and `fisher_lsd_summary.py`.
- API: `POST /api/tables/{table_id}/analyses/fisher-lsd` with an optional JSON
  body of explicit options; returns the full result, including echoed `params`.
- Scope: Column tables and Grouped tables. XY and other kinds return HTTP 422.
- Results are computed on demand and are not persisted or cached yet.

## Parameters

| Parameter | Default | Constraints | Meaning |
| --- | --- | --- | --- |
| `alpha` | `0.05` | `0 < x < 1` | Rejection threshold for each comparison |
| `confidence_level` | `0.95` | `0 < x < 1` | Confidence level for pairwise intervals |

## Method

Fisher LSD compares all `k (k - 1) / 2` pairs using the pooled within-group
variance from the resolved groups:

- `N = sum_i n_i`, `k` groups
- `MSE = sum_i (n_i - 1) s_i^2 / (N - k)`
- `df = N - k`
- for each pair `(i, j)`:
  - `SE_ij = sqrt(MSE * (1 / n_i + 1 / n_j))`
  - `t_ij = (m_i - m_j) / SE_ij`
  - `p_ij = 2 * P(T_df >= |t_ij|)`
  - `CI_ij = (m_i - m_j) +/- t_{alpha/2, df} * SE_ij`

Fisher LSD assumes equal variances. It does not adjust p-values or confidence
intervals for multiple comparisons.

## Groups and data preparation

- Column tables: each column is one group.
- Grouped tables: columns sharing a non-blank `group` header are pooled.
- Every group needs at least 2 numeric values; otherwise all comparisons are
  unavailable.
- Non-numeric and non-finite cells are ignored and counted.

## Assumption checklist

- Numeric data
- At least 2 numeric values per group
- Nonzero pooled variance
- Approximately normal data
- Homogeneity of variance (Bartlett's test)
- Multiple-comparison control (reports that no adjustment is applied)
- Independent observations

## Effect size

Each available comparison reports Hedges' g = J * d, where d is the mean difference
divided by the two-group pooled SD, `df = n_a + n_b - 2`, and
`J = 1 - 3 / (4 * df - 1)`. Its confidence interval uses the noncentral t
distribution on the corresponding t statistic and is converted to g by the same
factor J. Fields are `effect_size`, `effect_size_ci_lower`, and
`effect_size_ci_upper`. Unavailable pairs leave them null. Reference: Hedges
(1981), *Journal of Educational Statistics* 6(2), 107-128.

## References and validation

- Fisher, R. A. (1935). *The Design of Experiments*. Oliver and Boyd.
- Base R 4.6.2 computes the pooled variance and t distribution values.
- Golden data lives in `backend/tests/golden/fisher_lsd/`.
- Regenerate with `Rscript backend/tests/golden/fisher_lsd/generate.R`.
