# Two-group comparisons

Analysis key: `two-group`

- Code: `backend/app/stats/two_group.py` (group resolution, alignment, scaling, and
  orchestration), `two_group_tests.py` (Student/Welch/paired t and paired Wilcoxon),
  `two_group_nonparametric.py` (Mann-Whitney and Kolmogorov-Smirnov),
  `two_group_models.py` (Pydantic models), `two_group_checks.py` (assumption checklist),
  `two_group_summary.py` (plain-language summary). Shared Grouped-table grouping rules
  live in `grouping.py` and are also used by Grouped graphs; paired Wilcoxon reuses the
  R-matched signed-rank engine in `one_sample_wilcoxon.py`.
- API: `POST /api/tables/{table_id}/analyses/two-group` with an optional JSON body of
  explicit options; returns the full result, including echoed `params`. See ADR 0004.
- Scope: Column tables and Grouped tables. XY and other kinds return HTTP 422. Results
  are computed on demand and are not persisted or cached yet.

## Parameters

Every option is an explicit Pydantic field, validated by the API and echoed in
`result.params`:

| Parameter | Default | Constraints / choices | Meaning |
| --- | --- | --- | --- |
| `test` | `"student_t"` | `"student_t"`, `"welch_t"`, `"paired_t"`, `"mann_whitney"`, `"wilcoxon"`, `"ks"` | Which two-group test to run |
| `group_a` | `0` | integer `>= 0` | Zero-based index of the first resolved group |
| `group_b` | `1` | integer `>= 0`, different from `group_a` | Zero-based index of the second resolved group |
| `alternative` | `"two-sided"` | `"two-sided"`, `"less"`, `"greater"` | Alternative hypothesis |
| `confidence_level` | `0.95` | `0 < x < 1` | Confidence level for intervals where defined |
| `alpha` | `0.05` | `0 < x < 1` | Shapiro-Wilk assumption flag threshold (echoed in every result) |
| `continuity_correction` | `true` | boolean | Continuity correction for normal-approximation Mann-Whitney and Wilcoxon p-values and CIs |

Out-of-range group indices are rejected with 422. The exact Wilcoxon p-value does not use
a continuity correction; setting `continuity_correction` to `false` affects only
normal-approximation branches.

## Groups and data preparation

- **Column tables:** each column is one group in column order; a blank title falls back
  to `Column N` as in descriptive statistics.
- **Grouped tables:** columns sharing a non-blank `group` header are pooled replicate
  columns of one group in first-appearance order; each ungrouped column is its own group.
  These rules match Grouped graphs.
- **Unpaired tests** (`student_t`, `welch_t`, `mann_whitney`, `ks`) parse each selected
  group's columns independently, pooling replicate columns of a Grouped group in column
  order. Cells are trimmed; empty cells count as `missing`, non-numeric/non-finite cells
  count as `non_numeric`, and both are ignored. Group summaries report the pooled `n`,
  mean, sample SD (`ddof = 1`), median, and Shapiro-Wilk normality.
- **Paired tests** (`paired_t`, `wilcoxon`) require each selected group to resolve to
  exactly one column; a pooled multi-column group is rejected with a 422 explaining that
  paired tests need a single column per group. Pairs are aligned by table row. Only rows
  with numeric values in both selected columns are used. `paired` reports
  `total_rows`, `pairs_used`, `excluded_rows`, and counts of excluded missing and
  non-numeric cells (cell counts, not row counts). Group summaries on paired results use
  only the complete pairs for `n`, mean, SD, median, and normality, while `missing` and
  `non_numeric` retain the full-column counts; group notes state this.
- **Scaling:** all numeric values for a comparison are divided by a power of two near
  the maximum absolute value before computation. Power-of-two scaling is exact, so ties,
  sign patterns, and exact zeros are preserved, while extreme finite values stay finite.
  Location estimates and interval bounds are multiplied back afterwards; dimensionless
  statistics (test statistics, z, p-values, effect sizes) are unchanged. Every numeric
  output is finite or `null`, so results serialize as strict JSON.

## Parametric t tests

Let `n_a`, `n_b >= 2` be numeric counts, `m_a`, `m_b` means, and `s_a`, `s_b` sample SDs.
All t tests are unavailable with a note when `n < 2` or the standard error is zero, and
compute p-values from Student's t distribution with the requested alternative.

- **Student two-sample t (`student_t`)**: mean difference `d = m_a - m_b`,
  `df = n_a + n_b - 2`,
  `s_p^2 = ((n_a - 1) s_a^2 + (n_b - 1) s_b^2) / df`,
  `SE = sqrt(s_p^2 (1/n_a + 1/n_b))`, `t = d / SE`.
- **Welch two-sample t (`welch_t`)**: `d` as above,
  `SE = sqrt(s_a^2/n_a + s_b^2/n_b)`,
  `df = SE^4 / ((s_a^2/n_a)^2/(n_a - 1) + (s_b^2/n_b)^2/(n_b - 1))`, `t = d / SE`.
- **Paired t (`paired_t`)**: computed on the aligned differences `d_i = x_i - y_i`
  with `n` complete pairs; `mean(d)`, `sd(d)`, `SE = sd(d)/sqrt(n)`, `df = n - 1`.
  It is equivalent to a one-sample t test of the differences against zero.
- **Mean-difference intervals** at `confidence_level`: two-sided
  `d ± t_{1-alpha_ci/2, df} SE`; `greater` reports only the lower bound
  `d - t_{1-alpha_ci, df} SE`; `less` reports only the upper bound
  `d + t_{1-alpha_ci, df} SE`, where `alpha_ci = 1 - confidence_level`.
- **Effect size:** Cohen's `d = d / s_p` using the pooled sample SD for unpaired tests
  and `mean(d) / sd(d)` for the paired test.

The golden generator calls base R `t.test(..., var.equal = TRUE/FALSE)` and
`t.test(x, y, paired = TRUE)` and computes the same pooled-SD effect size.

## Mann-Whitney U test

Follows base R `wilcox.test(x, y, exact = NULL, correct = ..., conf.int = TRUE)` with
R's method choice `exact = (n_a < 50) && (n_b < 50)`.

- Pool observations and rank with average mid-ranks. The reported statistic is R's
  first-sample U: `U = sum(ranks of group A) - n_a (n_a + 1) / 2`.
- **Exact path (`n_a < 50` and `n_b < 50`):** the null distribution is the conditional
  subset-sum distribution over the observed pooled mid-ranks, formed by an integer
  dynamic program over tied-rank blocks (half-integer mid-ranks are doubled). This
  matches R's exact conditional p-value even when ties are present. Two-sided p-values
  use `min(1, 2 * min(lower, upper))`. `method = "exact"`, and `z` is `null`.
- **Normal-approximation path (otherwise):** `mean = n_a n_b / 2`,
  `sigma^2 = (n_a n_b / 12) * ((N + 1) - sum(t_j^3 - t_j) / (N (N - 1)))` over pooled
  tie groups `t_j`. The continuity correction is `+0.5` for `greater`, `-0.5` for
  `less`, and `sign(U - mean) * 0.5` for two-sided (zero at the mean). Then
  `z = (U - mean - correction) / sigma`, and p-values come from the standard normal
  distribution. `method = "normal_approximation"`; `z` is reported; a tie correction is
  included.
- **Hodges-Lehmann estimate:** median of all `n_a * n_b` pairwise differences
  `x_i - y_j`.
- **Effect size:** rank-biserial correlation `r = (2 U - n_a n_b) / (n_a n_b)`.
- **Confidence interval for the location shift:**
  - On the exact path with no pooled ties, the interval is R's exact distribution-free
    order-statistic interval on the sorted pairwise differences using the exact
    quantiles of the U distribution; `ci_method = "exact"` and
    `achieved_confidence_level` is reported (it can exceed the requested level).
  - With ties on the exact path, or on the normal-approximation path, the interval is
    obtained by inverting the tie-corrected normal approximation with the requested
    continuity correction (`brentq` over `min(x) - max(y)` to `max(x) - min(y)`),
    matching R's `exact = FALSE, tol.root = 1e-12` helper; `ci_method =
    "normal_approximation"` and the requested confidence level is echoed. Notes record
    the tie/CI convention. Bounds are `null` with a note when non-computable (for
    example all values tied).

## Paired Wilcoxon signed-rank test

`wilcoxon` applies the one-sample signed-rank engine
(`docs/stats/one-sample.md`) to the aligned paired differences `x_i - y_i` with null
location zero. It reports `V`, R-compatible exact (`n < 50`) or normal-approximation
(`n >= 50`) p-values, continuity/tie handling, zero-difference counts, ties,
Hodges-Lehmann pseudo-median, achieved confidence level, exact or normal-approximation
CI, and rank-biserial `r`. `n_used` is the number of nonzero differences and `zeros` is
the number of discarded zero differences. The same conventions and differences
documented for one-sample Wilcoxon apply.

## Two-sample Kolmogorov-Smirnov test

- `D` is the maximum absolute difference between the two empirical CDFs (SciPy
  `ks_2samp` statistic); `alternative` selects the two-sided, `greater`, or `less`
  definition.
- The exact path is used only when there are no pooled ties and
  `n_a * n_b < 10000`, using `scipy.stats.ks_2samp(..., method="exact")` and
  `method = "exact"`.
- Otherwise `method = "asymptotic"`: with `lambda = D * sqrt(n_a n_b / (n_a + n_b))`,
  the two-sided p-value is the Smirnov limiting distribution
  `P(K >= lambda) = stats.kstwobign.sf(lambda)` and one-sided p-values are
  `exp(-2 lambda^2)` (clamped to `[0, 1]`). This matches R `ks.test(..., exact = FALSE)`.
  Ties add a note explaining the continuous-distribution assumption; samples with
  `n_a * n_b >= 10000` also add a large-sample note.
- No estimate, interval, or effect size is defined; those fields are `null`.
  `ties` and `n_used = n_a + n_b` are always echoed.

## Assumption checklist

Every result includes `checks` with statuses `passed`, `warning`, `failed`, or
`not_applicable` and a plain-language detail:

- **Numeric data** — warning when either group has ignored non-numeric/non-finite cells.
- **Sample size** — for unpaired t tests, failed if either group has `n = 0` and warning
  if either has `n = 1` (at least 2 required per group); for unpaired nonparametric/KS
  tests, failed if either group has `n = 0`; for paired tests, failed when there are no
  complete pairs and warning when `paired_t` has fewer than 2 complete pairs.
- **Variability / configuration** — nonzero pooled standard error for t tests; nonzero
  paired-difference SD for paired t; nonzero paired differences for Wilcoxon (warning
  when all differences are zero); rank variability/ties handling for Mann-Whitney
  (warns when the test is unavailable); ties warning for Kolmogorov-Smirnov (exact null
  assumes continuous data without ties).
- **Distribution shape** — unpaired t tests run Shapiro-Wilk per group and warn when
  either rejects at `alpha` (suggesting Mann-Whitney); paired t runs Shapiro-Wilk on the
  differences and warns when it rejects at `alpha`; nonparametric tests mark the
  relevant shape assumption `not_applicable` with guidance because it is not testable
  automatically.
- **Independent observations** — always `not_applicable` with guidance to verify the
  design; paired results note that pairing is taken from row order.

The plain-language `summary` reports both group summaries, paired-row exclusions for
paired tests, the test statistic/df/p-value where defined, estimates and intervals,
effect sizes, method flags, ties/zeros, and notes.

## Validation

Golden data lives in `backend/tests/golden/two_group/`: `input.csv` (16 columns), committed
`generate.R` (base R 4.6.2: `t.test`, `wilcox.test`, `ks.test`, `shapiro.test`), and
committed `expected.json` with 28 cases. The fixture covers normal, tied, wide-variance,
constant, large-sample (`n > 50`), paired/mixed-cell, paired-large, and grouped pooled
data. Cases span all six tests, all three alternatives, confidence levels 0.90/0.95/0.99,
alpha 0.01/0.05, continuity correction on/off, unpaired exact paths with and without
ties, Mann-Whitney exact/equal-size and large asymptotic paths, paired Wilcoxon exact
and asymptotic paths, KS exact (no ties) and asymptotic (ties/large/constant) paths, and
a Grouped table pooling replicate columns. Regenerate with:

```sh
Rscript backend/tests/golden/two_group/generate.R
```

`backend/tests/golden/test_two_group_golden.py` compares group summaries, Shapiro-Wilk,
paired alignment counts, and every test field against R with tolerance `rel = 1e-7`,
`abs = 1e-9` (exact for counts, booleans, method fields, and availability).
`backend/tests/unit/test_two_group.py` adds edge-case and Hypothesis property tests for
group resolution, paired rejection, permutation invariance, power-of-two scale
equivariance, p-value bounds, CI ordering, extreme finite values, JSON safety, and
low-level test helpers; `backend/tests/api/test_analyses.py` covers defaults/echo,
validation, wrong kinds, grouped/paired API flows, recomputation after edits, and owner
scoping.

### Known differences and conventions

- **Mann-Whitney exact distribution:** Refract implements R's conditional subset-sum
  distribution over observed mid-ranks directly rather than SciPy's `mannwhitneyu`;
  this matches R 4.6.2 including ties. With pooled ties, the exact p-value is paired
  with R's normal-approximation CI (`exact = FALSE`, tie/continuity corrected) and a
  note, rather than an exact order-statistic interval.
- **Wilcoxon:** all exact/asymptotic conventions, ties/zero handling, Hodges-Lehmann
  definition, and tiny-sample CI behavior are shared with `one-sample`; see
  `docs/stats/one-sample.md`.
- **Kolmogorov-Smirnov:** exact p-values come from SciPy's exact algorithm (used only
  without ties and when `n_a n_b < 10000`); tied/large-sample asymptotic p-values use
  the R-matching Smirnov formulas rather than SciPy's `method="asymp"` value, which
  differs from R when ties are present. R emits a warning on the tied asymptotic branch;
  Refract records the same caveat as a result note and checklist warning.
- **Paired group summaries:** `n` and descriptive statistics use only complete pairs,
  while missing/non-numeric counts remain full-column counts (matching the fixture).
- **Replicate pooling:** paired tests reject multi-column groups rather than defining a
  row alignment convention for pooled replicates; use a Column table or single-column
  Grouped groups.
- **`alpha`:** echoed for every test but used only as the Shapiro-Wilk warning threshold;
  intervals and p-values are governed by `confidence_level` and `alternative`.
- **Extreme values:** power-of-two scaling may make a true CI bound or estimate
  unrepresentable in double precision; such fields become `null` with notes rather than
  non-finite JSON.
