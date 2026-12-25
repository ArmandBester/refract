# ROUT outlier detection

Analysis key: `rout`

- Code: `backend/app/stats/rout.py` (compute), `rout_models.py` (Pydantic models),
  `rout_checks.py` (assumption checklist), `rout_summary.py` (plain-language summary).
  Shared column parsing/scaling and result models live in `column_data.py` and
  `common.py`.
- API: `POST /api/tables/{table_id}/analyses/rout` with an optional JSON body of
  explicit options; returns the full result, including the echoed `params`. See ADR
  0004.
- Scope: Column tables (`kind = "column"`); XY and Grouped tables return HTTP 422.
  Each column is analysed independently for a constant model (one location parameter,
  `K = 1`). Results are computed on demand and are not persisted or cached yet.

## Parameters

| Parameter | Default | Constraints | Meaning |
| --- | --- | --- | --- |
| `q` | `0.01` | `0 < q < 1` | Benjamini-Hochberg false discovery rate for the outlier test |

No option is implicit: `q` is validated by Pydantic and echoed in `result.params` and
on each column result.

## Data preparation

Cells are trimmed; `null` or whitespace-only cells count as `missing`; non-numeric or
non-finite cells count as `non_numeric` and are ignored. Valid numeric values are kept
with their original 0-based table row indices. ROUT requires at least 3 numeric values
and non-constant data; otherwise the column result has `available = false` with a
plain-language `note` and no points or outlier counts.

Values are divided by a power of two near `max(|x|)` (exact exponent scaling, preserving
ties and zeros) before the robust fit and tests. Robust center, RSDR, residuals, and
trimmed statistics are scaled back to the original units for reporting. If a reported
original-unit residual exceeds the finite double range it is `null`; every numeric field
is finite or `null`, so results serialize as strict JSON.

## Method

Refract implements the ROUT procedure of Motulsky & Brown (2006) for a constant model
(`K = 1`) in the following steps.

### 1. Robust location and RSDR

The robust fit minimizes the Lorentzian merit function
`sum_i log(1 + ((y_i - m) / RSDR)^2)` while estimating the scale
`RSDR = P68(|residuals|) * N / (N - K)` (`K = 1`), where `P68` is the 68.27th
percentile of absolute residuals using linear interpolation between order statistics
(R `quantile(..., 0.6827, type = 7)`). With `RSDR` held fixed for a step, the
Gauss-Newton/IRLS update for `m` is the weighted mean
`m_new = sum(w_i y_i) / sum(w_i)` with weights `w_i = 1 / (1 + ((y_i - m) / RSDR)^2)`.
Refract starts at the median, recomputes `RSDR` from the residuals after each update,
and iterates until the center changes by at most `1e-13 * max(1, |m_new|)` or 200
iterations; the final `RSDR` is recomputed from the converged residuals. This fixed
point minimizes the profile objective in the Lorentzian fit. If `RSDR` is zero or
non-finite (for example many identical bulk values), the column is returned as
unavailable with the note `"Robust spread could not be computed for these data"`.

### 2. Benjamini-Hochberg outlier test

Using the robust residuals `r_i = x_i - m` and `RSDR`:

- Rank the absolute residuals `|r_i|` from smallest to largest (ties broken by row
  order).
- Only the largest 30% of residuals are tested: `tested_count = max(1, floor(0.3 N))`,
  with ascending ranks `i = N - tested_count + 1, ..., N`. At rank `i`, the
  Benjamini-Hochberg threshold is `Q * (N - (i - 1)) / N`. For each tested point,
  `t_ratio = |r_i| / RSDR` and the two-sided p-value is
  `2 * P(T_{N-1} >= t_ratio)` (equivalently `2 * sf_t(t_ratio, df = N - 1)`).
- Walk the tested ranks from the smallest of the top 30% toward the largest; the first
  rank with `p <= threshold` defines the boundary residual magnitude. All points with
  `|r_i| >= boundary` are flagged as outliers. This is equivalent to the
  Benjamini-Hochberg step-up rule on the tested tail.
- Because ties at the boundary are all flagged, it is possible for more than 30% of
  points or for points outside the tested ranks to be flagged; those cases are
  documented in the column notes. `tested` marks the points whose ratio/p-value/
  threshold were evaluated before the boundary was found.

Each point in `column.points` carries `row_index`, original `value`, original-scale
`residual`, `tested`, `t_ratio`, `p_value`, `threshold`, and `is_outlier`.

### 3. Trimmed statistics

After removing flagged points, Refract reports the ordinary least-squares constant
refit (`K = 1`): `trimmed_n`, `trimmed_mean` (mean of kept values),
`trimmed_sd` (sample SD, `ddof = 1`, when `trimmed_n >= 2`), and `trimmed_sem`
(`sd / sqrt(trimmed_n)`). If all points were flagged, `trimmed_n = 0` and the
statistics are `null`.

## Result fields

`RoutResult` contains `table_id`, `table_name`, `kind`, echoed `params`, per-column
`RoutColumnResult` entries, `checks`, and a plain-language `summary`. Per-column fields
include counts (`n`, `missing`, `non_numeric`), `q`, availability, robust center, `RSDR`,
degrees of freedom (`n - 1`), point details, outlier count, trimmed statistics, and
notes.

## Assumption checklist

1. **Numeric data** — warning when any column has ignored non-numeric/non-finite cells.
2. **At least 3 numeric values** — failed if any column has `n = 0`, warning if any
   column has `1 <= n <= 2`.
3. **Variable data** — warning when a column with `n >= 3` is unavailable (constant or
   robust spread undefined); not applicable when no column has at least 3 values.
4. **At least 4 numeric values (3 degrees of freedom)** — warning for eligible columns
   with `n < 4` (low power with `df = 2`); not applicable when no column has `n >= 3`.
5. **Gaussian scatter apart from outliers** — always `not_applicable`; ROUT assumes the
   bulk of residuals is approximately normal and cannot test that automatically.
   Flagged points should be inspected, not removed mechanically.

## Validation

Golden data lives in `backend/tests/golden/rout/`: `input.csv`, committed `generate.R`
(base R 4.6.2, no extra packages), and generated `expected.json`. The fixture columns
cover a clean column with one outlier, a packaged-data example, two opposite outliers,
shifted data, a short `n = 3` column, `n = 4`, tiny and large scales, no outlier, tied
outliers, a constant column, a repeated-bulk column with zero robust spread, and mixed
non-numeric cells. Three `q` values (`0.01`, `0.05`, `0.10`) are generated. The R
script implements the paper's method directly using base R `stats::optimize` for the
Lorentzian location merit function, `quantile(..., type = 7)` for `P68`, `pt` for the
two-sided t p-values, and the same 30%-tail Benjamini-Hochberg loop. It uses no code
from third-party ROUT packages. Regenerate with:

```sh
Rscript backend/tests/golden/rout/generate.R
```

`backend/tests/golden/test_rout_golden.py` compares robust center, RSDR, point
residuals, tested flags, `t_ratio`, p-values, thresholds, outlier flags, outlier counts,
trimmed `n`/mean/SD/SEM, counts, availability, and `df` against the R fixture with
tolerance `rel = 1e-4`, `abs = 1e-6` for the iterative robust center/RSDR and derived
values, exact equality for booleans, counts, row indices, and availability, and tighter
tolerances for original values/residuals. During development the Python IRLS fit was
also cross-checked against an independent base-R `optimize` implementation over 14 data
sets × 3 `q` values: all 36 regular cases agreed on robust center, RSDR, outlier flags,
and trimmed mean. The two degenerate zero-spread fixture columns (six `q` cases) were
returned as unavailable in Refract and produced no flags in the naive base-R
comparison.

Property tests in `backend/tests/unit/test_rout.py` use Hypothesis to check permutation
invariance, positive scale equivariance, monotonicity of outlier flags with increasing
`q`, outlier counts and trimmed counts, tested-rank bounds, p-value/ratio bounds, JSON
safety, degenerate columns, tied-boundary notes, extreme finite values, and input
validation.

### Known differences and conventions

- **Model scope:** The Column analysis implements the constant model (`K = 1`). ROUT for nonlinear regression curves (`K = fitted parameter count`) is implemented in the nonlinear regression analysis with `robust_method = "rout"`; see `docs/stats/nonlinear-regression.md`. Both share the percentile, RSDR, and Benjamini-Hochberg helpers in `rout_common.py` and add the input-scale handling or curve refit specific to each analysis.
- **Robust fit implementation:** Refract uses the stable IRLS fixed point described
  above instead of a black-box one-dimensional optimizer; both solve the same
  profile-Lorentzian objective and agree within golden tolerances. Convergence is
  deterministic and bounded at 200 iterations.
- **Degenerate spread:** When `RSDR` is zero (constant data or repeated identical bulk
  values), Refract returns `available = false` and does not manufacture outlier flags.
  A literal implementation could divide by zero or report zero flags; Refract treats
  the spread as not computable and documents it in a note.
- **30%-tail and ties:** The Benjamini-Hochberg loop tests only the largest 30% of
  residuals. Tied residuals at the discovered boundary are all flagged, which can
  exceed 30%; notes report this. `tested` reflects loop evaluation order rather than
  every flagged point.
- **ROUT implementation reference:** The golden R script is an independent base-R
  implementation from the paper's formulas, not a wrapper around a third-party ROUT
  package. Third-party ROUT packages were consulted only for cross-checking during
  development; no code was copied.
- **Extreme values:** Original-unit residuals or trimmed statistics that exceed double
  range become `null` rather than non-finite JSON. If the reported robust center or
  RSDR itself exceeds the finite range, the column is returned as unavailable with a
  note `"Robust center or spread exceeds the representable range"`.

## References

- Motulsky HJ, Brown RE (2006). "Detecting outliers when fitting data with nonlinear
  regression - a new method based on robust nonlinear regression and the false
  discovery rate." *BMC Bioinformatics* 7:123. doi:10.1186/1471-2105-7-123.
- Benjamini Y, Hochberg Y (1995). "Controlling the false discovery rate: a practical
  and powerful approach to multiple testing." *Journal of the Royal Statistical
  Society, Series B* 57(1):289-300.
- R Core Team, base R `stats::optimize`, `stats::quantile` (type 7), `stats::pt`
  (R 4.6.2) used for golden-generator reference calculations.
- SciPy `scipy.stats.t.sf` and NumPy `numpy.quantile` (SciPy 1.18.1, NumPy 2.5.5) used
  by the Python implementation.
