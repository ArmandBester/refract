# Column descriptive statistics

Analysis key: `descriptive`

- Code: `backend/app/stats/descriptive.py` (compute), `descriptive_models.py` (Pydantic
  models), `descriptive_checks.py` (assumption checklist), `descriptive_summary.py`
  (plain-language summary).
- API: `POST /api/tables/{table_id}/analyses/descriptive` with a JSON body of explicit
  options; returns the full result, including the echoed `params`. See ADR 0004.
- Scope: Column tables (`kind = "column"`); XY and Grouped tables return HTTP 422.
  Results are computed on demand and are not persisted or cached yet.

## Parameters

All options are explicit Pydantic fields, validated by the API and echoed in
`result.params`:

| Parameter | Default | Constraints | Meaning |
| --- | --- | --- | --- |
| `confidence_level` | `0.95` | `0 < x < 1` | Confidence level for the mean CI |
| `frequency_bins` | `10` | integer `1..200` | Number of equal-width histogram bins |
| `alpha` | `0.05` | `0 < x < 1` | Significance threshold for Grubbs critical value and assumption flags |

## Data preparation

For each column, every cell is trimmed. Missing cells (`null` or empty string) are
counted in `missing`. Remaining cells are parsed as IEEE-754 floats; cells that are not
numeric or not finite (`NaN`, `inf`, `-Inf`) are counted in `non_numeric` and ignored.
Rows shorter than the column list are treated as missing for the absent columns. Valid
numeric values `x_1..x_n` are used for all statistics. The table's row indices are kept
so the Grubbs outlier can report the original 0-based `row_index`.

## Definitions

Let `n` be the number of valid numeric values, `m = mean(x)`, and `s` the sample
standard deviation.

- **Minimum, quartiles, median, maximum:** `min`, `max`, and `numpy.quantile` with
  `method="linear"` at probabilities 0.25, 0.50, 0.75 (the R `quantile(..., type = 7)`
  convention).
- **Mean:** `m = (1/n) sum x_i`.
- **SD:** `s = sqrt((1/(n-1)) sum (x_i - m)^2)`, defined for `n >= 2`.
- **SEM:** `s / sqrt(n)`, defined for `n >= 2`.
- **Mean confidence interval:** `m ± t(1 - (1 - confidence_level)/2, df = n - 1) * SEM`,
  defined for `n >= 2`.
- **CV (%):** `100 * s / m`, defined for `n >= 2` and `m != 0`.
- **Skewness:** adjusted Fisher-Pearson sample skewness
  `sqrt(n(n-1))/(n-2) * m3 / m2^(3/2)`, where `m_k = (1/n) sum (x_i - m)^k`
  (`scipy.stats.skew(..., bias=False)`), defined for `n >= 3` and `s > 0`.
- **Kurtosis:** excess sample kurtosis (Fisher, not Pearson)
  `((n+1) g2 + 6)(n-1)/((n-2)(n-3))`, where `g2 = m4 / m2^2 - 3`
  (`scipy.stats.kurtosis(..., fisher=True, bias=False)`), defined for `n >= 4` and
  `s > 0`.
- **Geometric mean:** `exp((1/n) sum log(x_i))`, defined only when all valid values are
  strictly positive.
- **Frequency distribution:** `frequency_bins` equal-width bins over `[min(x), max(x)]`
  using `numpy.histogram`: every bin is `[lower, upper)` except the last bin, which is
  closed at the maximum. Constant data (`min == max`) is represented as a single bin
  `[min, max]` with count `n`.
- **QQ data:** sorted sample values paired with standard normal quantiles at plotting
  positions `(i - 0.5)/n` for `i = 1..n`; empty when `n < 2` or `s = 0`.

### Extreme finite values

All calculations operate on finite inputs, but some intermediate quantities could
overflow IEEE-754 double precision near `±1.8e308`. Mean/quantiles, frequency bin edges,
and standardization are therefore computed in scaled space (`x / max(|x|)`), and
normality tests and shape statistics run on the standardized values, which are
location-scale invariant. If a statistic itself is not representable (for example an SD
or confidence interval beyond the double range), the field is `null` with an explanatory
note, while other statistics that remain representable are still returned. Every numeric
field is guaranteed to be finite or `null`, so results always serialize as strict JSON.
When two distinct values are closer than the resolution of `frequency_bins` equal-width
edges at their magnitude, some bin edges may coincide; counts always still sum to `n`.

To reduce underflow/overflow at extreme scales, skewness and kurtosis are computed on
`(x - m) / s`. A non-finite result is returned as `null` with an explanatory note.

## Normality tests

All normality tests are unavailable with a clear `note` for `n < 3` or constant data
(`s = 0`, including when `min == max` before floating-point variance); D'Agostino also
requires `n >= 8`. Whenever a test is available its statistic and p-value are finite and
the p-value is clamped to `[0, 1]`.

- **Shapiro-Wilk:** `scipy.stats.shapiro(x)` (`W`, `p`). Requires `n >= 3` and `s > 0`.
  SciPy warns that p-values may be inaccurate above `n = 5000`; Refract surfaces the
  value but users should treat very large-n p-values cautiously (R's `shapiro.test`
  refuses `n > 5000`).
- **D'Agostino-Pearson K²:** `scipy.stats.normaltest(x)` (D'Agostino 1970; Anscombe &
  Glynn 1983 for the kurtosis component), `K² = Z1² + Z2² ~ chi-square(df = 2)` under
  normality. Requires `n >= 8` and `s > 0`.
- **Anderson-Darling:** sorted data `x_(1) <= ... <= x_(n)`, `z_i = (x_(i) - m)/s`,
  `A² = -n - (1/n) sum_{i=1..n} (2i - 1) [ln Φ(z_i) + ln(1 - Φ(z_(n+1-i)))]`.
  Critical values follow Stephens/D'Agostino: `c(alpha) / (1 + 0.75/n + 2.25/n²)` with
  numerator constants `(0.561, 0.631, 0.752, 0.873, 1.035)` at significance
  `(0.15, 0.10, 0.05, 0.025, 0.01)`, rounded to 3 decimals as in SciPy. Refract reports
  the statistic and critical values; it does not compute an Anderson-Darling p-value.
- **Kolmogorov-Smirnov:** `D = sup_x |F_n(x) - Φ((x - m)/s)|` compared with the normal
  CDF using the same sample mean and SD (`scipy.stats.kstest`). With ties present, the
  exact null distribution is not applicable; Refract uses SciPy's asymptotic method to
  match R's `ks.test` fallback and records a note. Because `m` and `s` are estimated from
  the same sample, the standard KS p-value is not Lilliefors-corrected; this matches
  R's `ks.test(x, "pnorm", mean(x), sd(x))` and SciPy's `kstest` with fitted parameters,
  and is a known interpretive limitation.

## Grubbs outlier test

Two-sided single-outlier Grubbs test (Grubbs 1969; Grubbs & Beck 1972):

- `G = max_i |x_i - m| / s`; requires `n >= 3` and `s > 0`.
- Critical value: `G_crit = (n-1)/sqrt(n) * sqrt(t² / (n - 2 + t²))` where
  `t = t_{1 - alpha/(2n), df = n - 2}`.
- Approximate two-sided p-value:
  `t_stat = sqrt(G² n (n-2) / ((n-1)² - G² n))`,
  `p = min(1, 2 n * P(T_{n-2} <= -|t_stat|))`.
- Outlier detected when `G > G_crit`.
- The reported `row_index` is the first 0-based table row attaining the maximum absolute
  deviation; if two rows tie for the maximum deviation, the first in row order is
  reported. Iterative removal of outliers and the ROUT method are out of scope for this
  slice.

## Assumption checklist

The result contains table-level `checks` with statuses `passed`, `warning`, `failed`, or
`not_applicable`:

1. **Numeric data** — warning when any column has ignored non-numeric/non-finite cells.
2. **At least 3 numeric values per column** — failed if any column has `n = 0`, warning
   if any column has `1 <= n < 3`.
3. **At least 4 numeric values for kurtosis** — warning for non-empty columns with
   `n < 4`; not applicable if no column has numeric values.
4. **At least 8 numeric values for D'Agostino K²** — warning for non-empty columns with
   `n < 8`; not applicable if no column has numeric values.
5. **Positive values for geometric mean** — warning if any column with numeric data has
   non-positive values.
6. **Nonzero mean for coefficient of variation** — warning if any column with `n >= 2`
   has `mean == 0`; not applicable when no column has `n >= 2`.
7. **Approximately normal data for Grubbs test** — warning if Shapiro-Wilk or D'Agostino
   rejects at `alpha` for any evaluated column; not applicable if no normality test was
   available. Grubbs is sensitive to non-normality and assumes a single outlier.

The plain-language `summary` describes each column's sample size, central tendency,
spread, CI, normality tests, Grubbs result, and any notes.

## Assumptions and references

- Observations within a column are independent; missing and non-numeric cells are
  excluded per column without imputation.
- Normality tests test the null hypothesis of normality; a non-significant p-value is
  not proof of normality.
- Grubbs assumes approximately normal data and tests for a single outlier.
- References: R base `mean`, `sd`, `quantile`, `shapiro.test`, `ks.test` (R Core Team);
  SciPy documentation for `skew`, `kurtosis`, `shapiro`, `normaltest`, `kstest`, and
  `anderson` (SciPy 1.18.1); D'Agostino (1970) *Biometrika* 57:341-348; Anscombe & Glynn
  (1983) *Biometrika* 70:227-234; D'Agostino & Stephens (1986) *Goodness-of-Fit
  Techniques*; Grubbs (1969) *Technometrics* 11:1-21; Grubbs & Beck (1972)
  *Technometrics* 14:847-854; Stephens (1974) *JASA* 69:730-737.

## Validation

Golden data lives in `backend/tests/golden/descriptive/`: `input.csv`, committed
`generate.R` (base R 4.6.2, no additional R packages), and generated `expected.json`.
Columns cover a nearly normal sample, a skewed sample with a Grubbs outlier, ties,
constant data, tiny `n`, an empty column, and mixed non-numeric/missing cells.

`backend/tests/golden/test_descriptive_golden.py` compares every scalar statistic,
frequency bin edge/count, QQ point, normality statistic and p-value, Anderson-Darling
critical value, and Grubbs statistic/critical value/p-value/outlier flag/row/value
against the R-generated fixture with tolerance `rel = 1e-8`, `abs = 1e-10` (exact for
counts, booleans, row indices, and availability). Notes are checked for presence when a
test is unavailable, not compared verbatim. Ties use the asymptotic KS p-value as in R
(`p = 0.8707623851465134`). The expected JSON was also checked against SciPy 1.18.1 /
NumPy 2.5.5 during development.

Property tests in `backend/tests/unit/test_descriptive.py` use Hypothesis to check:
permutation invariance of statistics and tests (p-values at `rel = 1e-4`, `abs = 1e-6`
because extreme tail probabilities are sensitive to summation order), p-values within
`[0, 1]`, confidence intervals containing the mean, frequency counts summing to `n`, QQ
length consistency, Grubbs outlier flag equal to `G > G_crit`, JSON serializability with
no `NaN`/infinity, and row-shuffle/edge-case handling.

### Known differences and conventions

- **R scripts vs SciPy:** `generate.R` implements D'Agostino K², Anderson-Darling,
  Grubbs, and equal-width frequency bins directly from the formulas above because they
  are not in base R; the outputs match SciPy (`normaltest`, `anderson` statistic and
  critical values, `anderson` returned by `scipy.stats.anderson` before the 1.17
  deprecation warning) within the golden tolerance. SciPy's `skew`/`kurtosis` with
  `bias=False` match R's adjusted sample formulas.
- **Kolmogorov-Smirnov with ties:** R's `ks.test` switches to an asymptotic p-value and
  warns that ties should not be present; SciPy's exact method ignores ties. Refract
  follows R's fallback and records the choice in the test result note.
- **Kolmogorov-Smirnov parameter estimation:** neither R's nor SciPy's p-value accounts
  for estimating mean/SD (no Lilliefors correction). This is stated in the result
  documentation rather than silently changing the reference p-value.
- **Shapiro-Wilk for large n:** R errors for `n > 5000`; SciPy returns an asymptotic
  p-value with an accuracy warning. Refract returns SciPy's value and documents the
  caution.
- **Non-finite text cells:** Refract counts `NaN`, `inf`, and `-Inf` as `non_numeric`;
  the R fixture parser used base coercion (where `NaN` is `NA` and `Inf` is numeric
  infinite) and therefore the golden mixed column avoids `Inf` to keep counts aligned.
- **Grubbs ties:** tied maximum deviations are resolved by row order; the outlier
  statistic is invariant but the reported row/value can differ between permutations.
- **Anderson-Darling p-values:** not reported; only statistic and critical values are
  exposed.

## Not yet implemented

- QQ plot and histogram graph rendering (column dot/bar/box/violin graphs are
  documented in `docs/graphs/column.md`; XY graphs in `docs/graphs/xy.md`; grouped
  bar graphs reuse these descriptive summaries as documented in
  `docs/graphs/grouped.md`).
- ROUT outlier test and one-sample t/Wilcoxon tests have their own result documents
  (`docs/stats/rout.md`, `docs/stats/one-sample.md`) and are rendered in separate
  panels on Column tables.
- Persisted/cached analysis results keyed by table content hash.
- Grouped and XY table statistical analyses.
