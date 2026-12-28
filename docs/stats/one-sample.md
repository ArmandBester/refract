# One-sample t and Wilcoxon signed-rank tests

Analysis key: `one-sample`

- Code: `backend/app/stats/one_sample.py` (t test and orchestration),
  `one_sample_wilcoxon.py` (Wilcoxon test/CI helpers), `one_sample_models.py`
  (Pydantic models), `one_sample_checks.py` (assumption checklist),
  `one_sample_summary.py` (plain-language summary). Shared column parsing and
  power-of-two scaling live in `column_data.py`; shared result models live in
  `common.py`.
- API: `POST /api/tables/{table_id}/analyses/one-sample` with an optional JSON body of
  explicit options; returns the full result, including the echoed `params`. See ADR
  0004.
- Scope: Column tables (`kind = "column"`); XY and Grouped tables return HTTP 422.
  Each column is tested independently against the same explicit null value. Results
  are computed on demand and are not persisted or cached yet.

## Parameters

Every option is an explicit Pydantic field, validated by the API and echoed in
`result.params`:

| Parameter | Default | Constraints / choices | Meaning |
| --- | --- | --- | --- |
| `test` | `"t"` | `"t"`, `"wilcoxon"` | Which one-sample test to run |
| `null_value` | `0.0` | finite number | Hypothesized location `mu_0` |
| `alternative` | `"two-sided"` | `"two-sided"`, `"less"`, `"greater"` | Alternative hypothesis |
| `confidence_level` | `0.95` | `0 < x < 1` | Confidence level for the interval |
| `alpha` | `0.05` | `0 < x < 1` | Shapiro-Wilk assumption flag threshold (t test only; echoed in every result) |
| `continuity_correction` | `true` | boolean | Continuity correction for the normal approximation p-value and CI (Wilcoxon only) |

The exact Wilcoxon p-value does not use a continuity correction; setting
`continuity_correction` to `false` affects only the normal-approximation branches.

## Data preparation

For each column, every cell is trimmed. `null` or whitespace-only cells are counted in
`missing`. Remaining cells are parsed as finite IEEE-754 doubles; non-numeric or
non-finite cells (`NaN`, `inf`, `-Inf`) are counted in `non_numeric` and ignored. The
column's descriptive `mean`, `sd` (sample SD, `ddof = 1`), and `median` are reported
alongside the chosen test and a Shapiro-Wilk normality result.

To keep extreme finite inputs from overflowing sums or squares, the column values and
`null_value` are divided by a power of two near `max(|x_i|, |mu_0|)` before testing.
This is exact (only exponents change), so ties and exact zeros are preserved. Results
are transformed back to the original units afterwards: `mean`, `sd`, `median`,
differences, confidence limits, and the Hodges-Lehmann estimate scale by the factor;
dimensionless statistics (test statistic, z, p-values, effect sizes) do not. Every
numeric output field is guaranteed finite or `null`, so results serialize as strict
JSON.

## One-sample t test

Let `n >= 2` be the number of numeric values, `m = mean(x)`, `s` the sample SD,
`SEM = s / sqrt(n)`, and `d = m - mu_0`.

- **Test statistic:** `t = d / SEM`, with `df = n - 1`. Unavailable when `n < 2` or
  `s = 0`.
- **P value:** two-sided `2 * P(T_df >= |t|)`, `greater`
  `P(T_df >= t)`, `less` `P(T_df <= t)`.
- **Mean difference:** `d`.
- **Confidence interval for the mean difference** at level `1 - alpha_ci` where
  `alpha_ci = 1 - confidence_level`:
  - two-sided: `d ± t_{1 - alpha_ci/2, df} * SEM`;
  - `greater`: lower bound `d - t_{1 - alpha_ci, df} * SEM`, upper bound `null`;
  - `less`: lower bound `null`, upper bound `d + t_{1 - alpha_ci, df} * SEM`.
- **Effect size (Cohen's `d` for one sample):** `d / s`, the standardized mean
  difference.
- **Normality check:** Shapiro-Wilk (`scipy.stats.shapiro`) requires `n >= 3` and
  `s > 0`; otherwise `available = false` with a note. The assumption checklist warns
  when `p < alpha`.

The golden R generator calls base R `t.test(x, mu = ..., alternative = ...,
conf.level = ...)` and shifts its mean confidence limits by `-mu_0` to obtain limits
for the mean difference.

## Wilcoxon signed-rank test

Let `d_i = x_i - mu_0`. The implementation follows base R `wilcox.test` (R 4.6.2).

- **Exact path (`n < 50`):** R's exact path ranks `|d_i|` across all values (zeros
  occupy the lowest tied rank but contribute no positive rank sum) and takes the
  statistic `V = sum(rank(|d_i|) for d_i > 0)`. The conditional null distribution is
  formed by summing all `2^n_used` sign assignments over the mid-ranks of the nonzero
  differences (`r[!i]` in R). Refract computes this subset-sum distribution with an
  integer dynamic program, doubling half-integer mid-ranks so all arithmetic is
  integral. P values are the appropriate lower tail, upper tail, or
  `min(1, 2 * min(lower, upper))` for two-sided. Ties among absolute differences
  yield mid-ranks; zero differences remain in the ranking exactly as in R and add a
  note. `z` is `null` on this path.
- **Normal-approximation path (`n >= 50`):** zeros are discarded, remaining absolute
  differences are ranked with average ranks for ties, and
  `V = sum(rank(|d_i|) for d_i > 0)`, `n_u` = number of nonzero differences,
  `mean = n_u (n_u + 1) / 4`,
  `var = n_u (n_u + 1)(2 n_u + 1) / 24 - sum(t_j^3 - t_j) / 48` over tie group sizes
  `t_j`.
  The continuity correction is `+0.5` for `greater`, `-0.5` for `less`, and
  `sign(V - mean) * 0.5` for two-sided (zero when `V = mean`). Then
  `z = (V - mean - correction) / sqrt(var)` and p values come from the standard
  normal distribution. On the exact path `ties` mirrors R's flag over the ranked
  differences (including zero ties); on the normal-approximation path it reports
  whether nonzero differences have ties.
- **Rank-biserial effect size:** `r = (2 * V - n_u (n_u + 1) / 2) / (n_u (n_u + 1) / 2)`,
  `null` when there are no nonzero differences.
- **Hodges-Lehmann estimate:** median of all Walsh averages `(x_i + x_j) / 2`
  for `i <= j`. It is reported for `n <= 2000` and omitted with a note above that
  limit (computing all `n(n+1)/2` averages is quadratic).
- **Confidence interval:**
  - When the test used the exact path and there are no ties among absolute differences
    and no zero differences, the interval is the distribution-free order-statistic
    interval from the signed-rank distribution. Two-sided intervals use
    `qsignrank(alpha/2, n)` and report the achieved confidence level
    `1 - 2 * P(W <= q - 1)`; one-sided intervals use `qsignrank(alpha, n)` and report
    only the lower bound (`greater`) or upper bound (`less`). `ci_method = "exact"`.
  - Otherwise (ties, zeros, or normal-approximation path), the interval is obtained by
    inverting the normal approximation with continuity correction as in R's
    `wilcox.test(..., exact = FALSE, correct = ..., conf.int = TRUE, tol.root = 1e-12)`:
    roots of `W(location) - z_crit = 0` are found by Brent's method over
    `[min(x), max(x)]`, with R's doubling of the requested alpha when the data do not
    bracket the target. `ci_method = "normal_approximation"` and the achieved level is
    the requested level (or the achieved level after any required alpha doubling).
  - If the interval cannot be computed (for example `min(x) == max(x)`), bounds are
    `null` and a note is added.
- **Availability and edge cases:** an empty column returns `available = false` with a
  note. A constant column whose differences are all zero with `n < 50` returns the
  exact-path result `V = 0`, `p = 1`, and notes; the interval is not computable and
  bounds are `null`. With `n >= 50`, zero variance in the normal approximation returns
  `available = false` with a note. `zeros`, `ties`, and `n_used` are always echoed.

## Assumption checklist

The result contains table-level `checks` with statuses `passed`, `warning`, `failed`,
or `not_applicable`:

- **Numeric data** — warning when any column has ignored non-numeric/non-finite cells.
- **At least 2 numeric values** (t) — failed if any column has `n = 0`, warning if any
  column has `n = 1`.
- **At least 1 nonzero difference** (Wilcoxon) — failed if any column has `n = 0`,
  warning if an available result used zero nonzero differences.
- **Nonzero standard deviation** (t) — warning for columns with `n >= 2` and `sd = 0`;
  not applicable when no column has `n >= 2`.
- **Nonzero differences** (Wilcoxon) — warning when a column has `n > 0` and all
  differences are zero; not applicable when no column has numeric values.
- **Approximately normal data** (t) — warning when Shapiro-Wilk rejects at `alpha` in
  any evaluated column; not applicable when no Shapiro-Wilk result is available.
- **Symmetry of differences** (Wilcoxon) — always `not_applicable`; symmetry cannot be
  tested automatically and must be assessed from the data.

The plain-language `summary` describes sample size and descriptive statistics,
the test result, interval, effect size, discards, and notes for every column.

## Validation

Golden data lives in `backend/tests/golden/one_sample/`: `input.csv`, committed
`generate.R` (base R 4.6.2, no extra R packages), and generated `expected.json`.
The fixture columns cover a nearly normal sample, a shifted no-ties sample, zeros, tied
differences, constant data, mixed non-numeric/missing cells, and two `n > 50` samples
(one with ties and one with no ties) to exercise the normal-approximation path. The R
script uses base R `t.test`, `wilcox.test`, and `shapiro.test`; expected JSON covers
seven parameter sets spanning both tests, all three alternatives, `confidence_level`
0.90/0.95/0.99, `alpha` 0.01/0.05, and continuity correction on/off. The committed
`expected.json` is regenerated with:

```sh
Rscript backend/tests/golden/one_sample/generate.R
```

`backend/tests/golden/test_one_sample_golden.py` compares every descriptive statistic,
Shapiro-Wilk result, t statistic/df/p-value/mean difference/CI/effect size, Wilcoxon
statistic/p-value/method/z/effect size/Hodges-Lehmann estimate/CI/achieved confidence
level/zeros/ties/n_used against the R fixture with tolerance `rel = 1e-7`,
`abs = 1e-9` (exact for counts, booleans, method strings, and availability).

A dedicated direct Wilcoxon golden fixture lives in
`backend/tests/golden/one_sample_wilcoxon/`: `input.csv`, base R 4.6.2 `generate.R`,
and committed `expected.json`. It covers exact and normal-approximation paths, zeros,
ties, one-sided and two-sided alternatives, and continuity correction on/off.
`backend/tests/golden/test_one_sample_wilcoxon_golden.py` calls
`compute_wilcoxon_test` directly and compares the statistic, p-value, method, z,
effect size, Hodges-Lehmann estimate, CI bounds, achieved confidence level, zeros,
ties, and n_used against the R fixture. Regenerate with:

```sh
Rscript backend/tests/golden/one_sample_wilcoxon/generate.R
```

Property tests in `backend/tests/unit/test_one_sample.py` use Hypothesis to check
permutation invariance, scale equivariance (multiplication by powers of two), p-value
bounds, CI ordering/containment for exact intervals, JSON serializability with no
`NaN`/infinity, mixed-cell handling, empty/constant/single-value columns, the `n = 49`
vs `n = 50` method switch, and extreme finite values.

### Known differences and conventions

- **Wilcoxon exact conditional distribution:** Refract implements R's conditional
  subset-sum distribution directly rather than using SciPy's `wilcoxon`; this matches
  R 4.6.2 including ties and zeros and avoids SciPy's different exact/asymptotic
  heuristics.
- **Hodges-Lehmann estimate with ties/asymptotic path:** R's exact CI reports the
  median of Walsh averages, while its asymptotic CI helper reports a root for the
  pseudo-median that can differ slightly when ties are present. Refract always reports
  the median of all Walsh averages (matching R's exact value); the golden R generator
  computes it from that definition. Confidence limits on the asymptotic path still
  match R's root inversion.
- **Tiny-sample exact CI in R:** R can return `-Inf`/`Inf` (100% confidence) when the
  exact order statistic `qu` is 0. Refract returns `null` bounds with an explicit note
  when the exact interval has no finite order statistic.
- **Constant/zero-variance columns:** R's `wilcox.test` emits warnings and can return
  `NA` p-values or `NaN` limits in some all-zero/constant asymptotic cases. Refract
  returns an unavailable result with a note when the normal approximation has zero
  variance, and on the exact path reports the defined `V = 0`, `p = 1` result with the
  interval omitted and explained.
- **R t confidence limits:** R's `t.test` interval is for the mean; Refract reports the
  interval for the mean difference, equal to R's limits shifted by `-null_value` (the
  golden generator performs the same shift).
- **`alpha` in Wilcoxon results:** `alpha` is echoed for reproducibility but the
  Wilcoxon test result and interval are governed by `confidence_level`; `alpha` is only
  used by the t-test Shapiro-Wilk assumption flag.
- **Extreme values:** scaling by a power of two may make a true CI bound or estimate
  unrepresentable in double precision; such fields become `null` with notes rather
  than non-finite JSON.
