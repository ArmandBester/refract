# Principal component analysis

## Scope

This analysis is available for Multiple variables tables only. All columns have role
`value`. The user selects two or more columns from the table. A row enters the analysis
only when every selected cell is a finite number. Rows with a blank or non-numeric
selected value are excluded listwise and counted. A single selected value does not
impute a missing cell.

This implementation uses correlation PCA. Each selected column is centered and scaled
by its sample standard deviation before decomposition. Covariance PCA is not supported.

## Parameters

| Option | Default | Allowed | Meaning |
| --- | --- | --- | --- |
| `column_indices` | required | 2 to 500 unique indices | Selected value columns, in the order used for variable order and sign ties |
| `components` | `2` | 1 to the number of selected columns | Number of components to report in loadings, scores, and plots |
| `parallel_analysis` | `true` | boolean | Run Horn's parallel analysis |
| `parallel_replicates` | `1000` | 1 to 10000 | Number of random standard-normal samples |
| `parallel_percentile` | `95` | greater than 50, less than 100 | Percentile of random eigenvalues used as each component's threshold |
| `seed` | `0` | 0 to 4294967295 | Seed for `numpy.random.default_rng` |

All options are explicit and echoed in `result.params`. If the requested `components`
exceeds the number of components with positive variance, the result reports only the
positive components and sets `reported_components` to that count.

## Formulas

Let `x_ij` be the value of variable `j` in complete row `i`, with `n` complete rows and
`p` selected variables. Let `xbar_j` be the mean and `s_j` the sample standard deviation
with denominator `n - 1`.

- **Standardized data:** `z_ij = (x_ij - xbar_j) / s_j`.
- **Correlation matrix:** `R = Z^T Z / (n - 1)`. Equivalently, use the thin singular
  value decomposition `Z = U D V^T`. The eigenvalues are `lambda_k = d_k^2 / (n - 1)`,
  sorted from largest to smallest. Loadings are columns `v_k` of `V`, and scores are
  `t_ik = (Z V)_ik = u_ik d_k`.
- **Positive components:** Keep eigenvalues greater than
  `max(n, p) * eps * lambda_max`, where `eps` is double-precision machine epsilon.
  Zero-variance components from rank deficiency or from `n <= p` are omitted.
- **Proportion of variance:** `lambda_k / sum_j lambda_j`, where the sum runs over the
  kept positive eigenvalues. In exact arithmetic the sum is `p` for correlation PCA.
  Cumulative proportion is the running sum in component order.
- **Sign rule:** For each kept component, find the loading with the largest absolute
  value; the first variable in selected order breaks a tie. If that loading is negative,
  multiply the loading vector and its score column by `-1`. Eigenvectors are otherwise
  defined only up to sign.
- **Kaiser criterion:** Count kept components with `lambda_k > 1`. The threshold is
  echoed in `kaiser.threshold`. Kaiser's rule is used on the correlation matrix only.
- **Horn parallel analysis:** For each of `parallel_replicates` replications, draw an
  `n x p` matrix of independent standard-normal values using
  `numpy.random.default_rng(seed)` one replication at a time. Compute the correlation
  matrix of that random matrix and sort its `p` eigenvalues from largest to smallest.
  For component `k`, the threshold is the `parallel_percentile` percentile of the `k`-th
  largest random eigenvalues across replications, using linear interpolation
  (Hyndman-Fan type 7). A component is retained when its observed eigenvalue is strictly
  greater than its threshold. Replicate draws and the eigenvalue step are independent
  of R's random-number stream.
- **Parallel-analysis work limit:** When `parallel_analysis` is true, the request is
  rejected with HTTP 422 when
  `parallel_replicates * n * p > 50,000,000`. Reduce the selected columns, rows, or
  replicates, or turn parallel analysis off.
- **Biplot:** The biplot is a distance biplot for PC1 and PC2. Row coordinates are raw
  scores `t_i1, t_i2`. Variable coordinates are the unit-length loading vectors
  `(v_j1, v_j2)`, drawn as arrows from the origin, with equal axis scaling. In base R
  4.6.2, `stats:::biplot.prcomp(..., scale = 0)` sets its scaling factor to 1 and plots
  `scores / 1` and `rotation * 1`, which is the same coordinate choice. The biplot is
  shown only when at least two components are reported.

## Result fields and figures

- `variables`: selected column index and title, mean, and sample standard deviation.
- `eigenvalues`: one row per positive component with eigenvalue, proportion of variance,
  cumulative proportion, `kaiser_retained`, and `parallel_retained` (`null` when parallel
  analysis is off).
- `kaiser`: threshold and retained component count.
- `parallel_analysis`: availability, replicates, percentile, seed, per-component
  thresholds for the positive components, retained count, and a note.
- `loadings`: selected variables by reported components.
- `scores`: one row per complete source row, with its zero-based `row_index` and values
  for the reported components.
- `scree_plot`: observed eigenvalues, the parallel-analysis threshold line when
  available, and the Kaiser threshold line at 1.
- `loadings_plot`: heatmap of selected variables by reported components.
- `biplot`: score markers and loading arrows for PC1 and PC2.
- Checks: complete observations, nonzero variance, sample size (warning when rows are
  not more than selected columns), and correlation rank (warning when selected columns
  are linearly dependent).
- `summary`: plain-language result text, including row counts, variance explained,
  Kaiser count, parallel-analysis count, and reported component count.

## Edge cases

- Wrong table kind, non-value columns, duplicate or out-of-range column indices, a
  component count above the number of selected columns, or no complete numeric rows
  return HTTP 422.
- Fewer than two complete rows, a constant selected column, or a selected column with
  non-finite mean or standard deviation returns `available: false` with a note.
- Rank-deficient data reports only components with positive variance. If fewer than two
  components remain, the biplot is `null`.
- With `parallel_analysis: false`, parallel analysis is echoed as unavailable with the
  note "Parallel analysis is off." and no retained flags.
- Plots are built from the result after computation in the analysis service. They are
  `null` when the result is unavailable or when the required components are missing.

## Validation

The golden fixture is `backend/tests/golden/pca/` and is generated by `generate.R` using
base R 4.6.2 `prcomp(values, center = TRUE, scale. = TRUE)` for standardization,
eigenvalues, loadings, and scores. R's arbitrary component signs are aligned with the
same largest-absolute-loading rule before comparison. Cases cover a full-rank four
variable data set, `n < p` with requested components above the positive rank, listwise
removal of missing and non-numeric selected cells, and two variables.

Parallel analysis is checked separately because R and NumPy random streams differ. The
generator writes a fixed standard-normal array to `parallel_normals.json`; both R
`eigen(cor(...))` and Python `parallel_thresholds_from_samples` compute per-component
percentile thresholds from that same array, and the golden test compares them. Unit
tests check seeded reproducibility and flag consistency for the production random
stream.

## Known differences and limits

- Only correlation PCA is implemented; covariance PCA is not available.
- Base R `prcomp` can return a trailing zero-variance component when `n <= p`. Refract
  omits zero/near-zero eigenvalues using the explicit tolerance above, so the component
  list can be shorter than `min(n, p)`.
- R chooses component signs arbitrarily. Refract uses the deterministic sign rule.
- R's parallel-analysis packages are not used. The fixture validates the eigenvalue and
  percentile step with shared fixed draws, not R's random-number stream.
- Missing values are excluded listwise; no imputation or pairwise deletion is done.
- No KMO measure, Bartlett sphericity test, confidence intervals, or factor rotation is
  computed.

## References

- Kaiser, H. F. (1960). The application of electronic computers to factor analysis.
  *Educational and Psychological Measurement*, 20(1), 141-151.
- Horn, J. L. (1965). A rationale and test for the number of factors in factor analysis.
  *Psychometrika*, 30(2), 179-185.
- Jolliffe, I. T. (2002). *Principal Component Analysis* (2nd ed.). Springer.
- Hyndman, R. J., & Fan, Y. (1996). Sample quantiles in statistical packages.
  *The American Statistician*, 50(4), 361-365.
- R Core Team. *R: A Language and Environment for Statistical Computing* (version
  4.6.2). R Foundation for Statistical Computing. Reference implementation for
  `prcomp` and `biplot.prcomp`.

## Tests

- Golden: `backend/tests/golden/test_pca_golden.py` (fixture
  `backend/tests/golden/pca/`)
- Unit: `backend/tests/unit/test_pca.py`, `backend/tests/unit/test_pca_plots.py`
- API: `backend/tests/api/test_pca.py`
