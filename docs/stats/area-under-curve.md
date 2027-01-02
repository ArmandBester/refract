# Area under the curve

Trapezoidal area under the curve for XY tables. Each Y column is integrated
against the single X column after subtracting the baseline.

## Table shape

- Table kind must be `xy`.
- Column roles must be `x` or `y`. Exactly one X column and at least one Y
  column are required.
- Rows are paired by position. Missing or non-numeric cells are skipped and
  counted.

## Parameters

| Option | Default | Meaning |
| --- | --- | --- |
| `baseline` | `0` | Value subtracted from each Y before integration |
| `x_from` | none | Lower X bound; pairs with X below it are excluded |
| `x_to` | none | Upper X bound; pairs with X above it are excluded |
| `interpolate_boundaries` | `false` | Linearly interpolate the curve at `x_from`/`x_to` when they fall between data points |
| `normalize` | `false` | Divide the AUC by the X span of the selected points |
| `bootstrap_replicates` | `0` | Number of bootstrap replicates for the AUC confidence interval (`0` disables it) |
| `bootstrap_seed` | `0` | Seed for the bootstrap resampling |
| `confidence_level` | `0.95` | Confidence level for the bootstrap interval |

## Formula

For complete numeric pairs, `AUC = trapz(Y - baseline, X)` using
the trapezoidal rule. Matches R `pracma::trapz` (input order is preserved).
When `x_from` or `x_to` is set, only pairs whose X lies in the range are
integrated, again with `pracma::trapz` on that subset.
Boundary points are not linearly interpolated: the range selects existing
paired points only. This keeps the result equal to R `pracma::trapz` on the
selected subset.

## Bootstrap confidence interval

When `bootstrap_replicates` is greater than zero, pairs are resampled with
replacement and the trapezoidal AUC is recomputed for each replicate after
sorting by X. The interval uses the percentile method at `confidence_level`.
The AUC point estimate still follows input order and matches R
`pracma::trapz`. A two-sided bootstrap p-value for `AUC = 0` is also
reported. Replicates are capped at 10,000.

## Graph

A backend-built curve graph is available through
`POST /api/tables/{table_id}/graphs/auc`. It plots the selected curve, shades
the area to the baseline, and can draw the baseline and selected X range. Export
and saved settings use the same endpoints as the other graph families.

## Tests

- Golden: `tests/golden/test_area_under_curve_golden.py`
- Unit: `tests/unit/test_area_under_curve.py`, `tests/unit/test_auc_graph.py`
- API: `tests/api/test_area_under_curve.py`, `tests/api/test_auc_graphs.py`
