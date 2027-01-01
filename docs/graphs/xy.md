# XY table graphs

Graph key: `xy`

- Code: `backend/app/graphs/models.py` (`XyGraphParams`, `XyGraphStyle`,
  `XyGraphInput`, `XyGraphResult`, `GraphSeriesResult`), `xy.py` (pure orchestration,
  validation, and row pairing),   `xy_figures.py` (Plotly scatter/line/regression builder),
  `common.py` (shared layout/style/serialization helpers), and `scene.py`
  (`XySeriesScene`). Regression bands use
  `backend/app/stats/simple_linear_regression_bands.py`. The service wrapper is `backend/app/services/graphs.py`; the API
  route is `backend/app/api/graphs.py`.
- API: `POST /api/tables/{table_id}/graphs/xy` with an optional JSON body of explicit
  `XyGraphParams`. Missing/unowned tables return 404; invalid params or non-XY tables
  return 422 with a plain-language detail. Results are computed on demand from the
  saved table. See ADR 0005.
- Scope: XY tables (`kind = "xy"`). The table must have **exactly one X column**
  (`role = "x"`) and at least one Y column (`role = "y"`); every Y column is drawn as
  its own series paired row-by-row with the shared X column. Zero or multiple X
  columns, unknown roles, or a missing Y column return 422. For example, a table with
  two X columns reports `"XY graphs require exactly one X column; this table has 2."`

## Parameters

All options are explicit Pydantic fields, validated by the API and echoed in
`result.params`:

| Parameter | Default | Choices | Meaning |
| --- | --- | --- | --- |
| `graph_type` | `"scatter"` | `"scatter"`, `"line"`, `"regression"`, `"nonlinear"` | Scatter draws markers only; line draws markers connected in row order; regression draws a fitted line with bands and a residual plot; nonlinear draws observed points with a fitted curve |
| `confidence_level` | `0.95` | `0 < x < 1` | Confidence level for regression bands and parameter confidence intervals; echoed for all XY graph types |
| `equation` | `null` | equation key or `null` | Required when `graph_type` is `"nonlinear"`; selects a built-in curve equation from `docs/stats/nonlinear-regression.md` or `"custom"`. Echoed for all XY graph types |
| `custom_equation` | `null` | `{expression, parameters}` or `null` | User-defined equation when `equation` is `"custom"`; supported for single-Y and shared-parameter nonlinear graphs. The expression is the right-hand side only. Sending it with a built-in equation returns 422 |
| `initial_values` | `null` | object or `null` | Optional explicit starting values for free parameters of a built-in nonlinear equation; required for every free parameter of a custom equation |
| `fixed_values` | `null` | object or `null` | Optional fixed parameter values for a nonlinear equation |
| `bounds` | `null` | object or `null` | Optional `{lower, upper}` bounds for free parameters of a nonlinear equation |
| `shared_parameters` | `null` | list of names or `null` | Optional non-fixed equation parameter names to fit as one shared value across all Y columns |
| `interpolation_y` | `null` | list of up to 20 finite numbers or `null` | Optional target Y values to mark interpolated X values with confidence interval bars |
| `weight_by` | `"none"` | `"none"`, `"inverse_y"`, `"inverse_y_squared"`, `"inverse_x_squared"` | Optional weighting for nonlinear fits; rows with undefined weights are excluded and reported in series notes |
| `refit_omitted_indices` | `[]` | list of 1-based point indices | Refit once after omitting these points; only for `graph_type = "regression"` |
| `style` | see below | `XyGraphStyle` | Explicit display style |

`custom_equation`, `initial_values`, `fixed_values`, `bounds`, `shared_parameters`, `interpolation_y`, and non-`none` `weight_by` are rejected for non-nonlinear graph types. They follow the validation rules in `docs/stats/nonlinear-regression.md`. ``refit_omitted_indices` is rejected for non-regression graph types. When `shared_parameters` is non-empty, the graph requires at least two Y columns; without shared parameters, a nonlinear graph still requires exactly one Y column. Custom equations follow the same column rule and support interpolation.

`XyGraphStyle` has the shared `GraphStyle` fields plus two XY fields:

| Field | Default | Constraints |
| --- | --- | --- |
| `color` | `"#2f6f9f"` | six-digit hex color `#rrggbb` |
| `background_color` | `"#ffffff"` | six-digit hex color `#rrggbb` |
| `font_family` | `system-ui, -apple-system, "Segoe UI", sans-serif` | max 200 characters |
| `font_size` | `14.0` | `6 <= x <= 72` |
| `title` | `""` | max 200 characters |
| `x_axis_title` | `"X"` | max 200 characters |
| `y_axis_title` | `"Y"` | max 200 characters |
| `point_shape` | `"circle"` | `circle`, `square`, `diamond`, `triangle-up`, `cross` |
| `point_size` | `9.0` | `1 <= x <= 50` |
| `line_width` | `2.0` | `0.5 <= x <= 10` (used by line graphs) |
| `series_styles` | `[]` | up to 50 `{color, point_shape}` entries |

The frontend sends explicit params and exposes these fields in its style inspector
(including line width). Style changes apply on **Update graph**, which also persists the
full explicit params for that table via
`GET/PUT/DELETE /api/tables/{table_id}/graphs/xy/settings`; saved settings load when the
panel mounts (ADR 0007). **Reset style** restores the XY defaults in the draft and
persists them on the next **Update graph**. `line_width` is echoed for scatter graphs
but is not used there.

`series_styles` gives explicit per-series colors and marker shapes. An empty list uses
the shared `color` and `point_shape` for every series. Entries apply in Y-column table
order and repeat in order when the list is shorter than the number of series. A
single-series graph uses the first entry when the list is non-empty. Point size and line
width stay shared. Each series color applies to its points, line, fitted curve,
confidence band, and residual points; its shape applies to observed and residual points.

## Data preparation and row ordering

- **Row order is preserved exactly; points are never sorted by X.** The X values may be
  unordered, repeated, or decreasing, and the trace keeps table row order.
- Each Y series is paired with the table's single X column by row index.
- A cell is **missing** when it is `null` or whitespace only. A non-blank cell that is
  not a finite float (text, `NaN`, `inf`, `-Inf`) is **non-numeric**.
- A row is skipped for a series when either its X or its Y cell is missing or
  non-numeric. For per-series counts, a skipped row counts as `non_numeric` if either
  cell is non-numeric/non-finite; otherwise it counts as `missing`. Each count produces
  a note on the series.
- A series with no valid pairs is reported unavailable with note
  `"No numeric X-Y pairs"` and no trace. If no series can be plotted, table notes
  include `"No series could be plotted for this graph."`.
- Result metadata includes `x_column_index`, `x_column_title`, per-Y-series
  `column_index`/`title`/`n`/`missing`/`non_numeric`/`available`/`note`/`notes`,
  table-level notes, `refit_flagged_indices`, and `refit_comparisons`.

## Graph types

### Scatter plot (`scatter`)

One trace per available Y column with mode `markers`, in table row order. Markers use
the explicit color, shape, and size. A column with no numeric X-Y pairs is unavailable
as described above. When more than one Y column exists, the layout shows a legend and
each trace carries its Y column title. Markers use the series color and point shape
resolved from `series_styles`, or the shared style when the list is empty.

### Line graph (`line`)

Same series and row-order rules, with mode `lines+markers`. Each series uses its
resolved color for the line and markers, the shared line width, and its resolved point
shape. Points are connected **in table row order** (not sorted by X).
Rows skipped because of missing or non-numeric X/Y break the line: an internal gap is
represented by `null` coordinates in the emitted trace, and leading/trailing skipped
rows are trimmed from the trace. Skipped rows still count in the per-series
`missing`/`non_numeric` metadata. A series with no valid pairs is unavailable and emits
no trace.

### Regression graph (`regression`)

Reference: base R `lm` and `predict(fit, interval = "confidence")` /
`predict(fit, interval = "prediction")` at `level = confidence_level`.

- Requires exactly one Y column; zero or multiple Y columns return 422 with a clear
  error.
- If fewer than three valid pairs exist, or X has zero variance, the series is
  unavailable with a plain-language note and no traces.
- The figure has three stacked subplots that share X: the regression panel on top,
  a standardized residual plot in the middle, and a Cook's distance plot below.
- The top panel draws the observed points, fitted line, confidence band (mean
  response), and prediction band (individual response). Both bands are drawn as
  filled traces using the explicit style color and label the confidence level.
- The bands are evaluated on 100 evenly spaced X values from the observed X minimum
  to maximum. Row order is preserved.
- The middle panel shows each standardized residual (`rstandard`) against its
  observed X, a dashed zero line, and dashed threshold lines at `-2` and `+2`
  with a threshold label. The bottom panel shows Cook's distance against X, with a
  dashed threshold line and label at `F(0.5; 2, n - 2)` (the base R
  `influence.measures` rule). Template values and threshold flags come from the
  shared simple-linear-regression influence computation.
- Graph notes state the influence thresholds and list flagged pair numbers, or
  state that no pair is flagged. The same notes appear in the regression result
  view.
- Refit is optional and only applies to regression graphs. When
  `refit_omitted_indices` is non-empty, a single refit is computed after omitting
  those 1-based point indices. The refit line is drawn as a dashed line, and
  omitted points are marked with a distinct color and symbol. When a refit is not
  possible (unavailable influence diagnostics or regression, out-of-range indices,
  fewer than two points remaining, or a non-computable fit), a plain-language
  no-refit note is added to the graph notes. `result.refit_flagged_indices` lists
  the point indices flagged by the original influence diagnostics, for use by the
  "Use flagged points" control. `result.refit_comparisons` contains one
  `XyRefitComparison` per refit (omitted indices plus original and refit
  `XyRefitStats` with slope, intercept, R-squared, and point count).
- Confidence level is explicit in `XyGraphParams` and echoed in `result.params`.

### Nonlinear curve graph (`nonlinear`)

Reference: base R `nls`; see `docs/stats/nonlinear-regression.md`.

- Without shared parameters, requires exactly one Y column and an explicit `equation`; zero or multiple Y columns return 422, and a missing equation returns 422. With non-empty `shared_parameters`, requires at least two Y columns and uses the shared-parameter global fit.
- Uses the shared backend nonlinear regression fit on the valid X-Y pairs, including optional `initial_values`, `fixed_values`, `bounds`, `shared_parameters`, `interpolation_y`, and `weight_by`. The result echoes these params. Rows excluded by weighting add a per-series note with the count.
- A custom equation uses `equation = "custom"` and `custom_equation = {expression, parameters}` with the safe expression rules in `docs/stats/safe-equations.md`. It supports fixed values, bounds, weighting, shared parameters, interpolation, and Wald confidence and prediction bands. Initial values are required for every free parameter. Without shared parameters it fits one Y column; with shared parameters it requires at least two Y columns and uses the shared global fit. The fitted curve trace is named `Fitted user-defined equation` for a separate fit and `Fitted <Y title>: user-defined equation` for a global fit. A runtime non-finite curve uses the normal unavailable-fit note.
- For a single-Y fit that is available, the figure has two stacked panels that share X. The top panel draws the prediction band (two filled traces named `<level>% prediction band`), the confidence band (two filled traces named `<level>% confidence band`), the fitted curve (`lines`, 100 grid points over the observed X range, named `Fitted <equation label>`), and the observed points (`markers`, named with the Y column title). The bottom panel draws `Standardized residuals` against observed X, with a zero line, dashed lines at `-2` and `+2`, and a `±2` label.
- For a global fit that is available, the top panel draws each Y column in table order: its prediction band (`<level>% prediction band: <Y title>`), its confidence band (`<level>% confidence band: <Y title>`), its fitted curve (`Fitted <Y title>: <equation label>`), and its observed points (named with the Y column title). Below the top panel there is one stacked residual panel per Y column, named `<Y title>: standardized residuals`, with Y axis title `Standardized residual: <Y title>` and the same zero and `±2` threshold lines. The last panel has the X axis title.
- Prediction bands use the fit's delta-method limits and display color with alpha `0.12`, the same fill as regression prediction bands. Confidence bands use alpha `0.28`. Both are omitted when the fit has no band points (all parameters fixed, singular covariance, or weighted fit for prediction bands), and the fit note appears in graph notes. Residual panels are still drawn.
- When the fit is unavailable (too few pairs, zero X variance, automatic starts outside bounds, non-convergence, or non-finite results), the series is unavailable with the fit's plain-language note. For a global fit, every Y series is unavailable with the same joint note. No traces are emitted, and table notes say `No series could be plotted for this graph.`
- Bound notes from the fit, including a note when an estimate is at a bound, appear in graph notes. For a global fit, bound labels include the Y column title for unshared parameters.
- The curves, bands, points, and residual markers use the shared line width and point size plus the resolved per-series color and point shape. All traces for one Y series use that series style. Nonlinear graphs always draw the prediction band when it is available; no extra option is needed.
- With explicit `interpolation_y`, each target with roots adds a marker trace on the top panel. Each marker is at `(x, target_y)` with fixed symbol `x`, the resolved series color, and horizontal error bars for `ci_lower`/`ci_upper` when an interval is available. Trace names are `Interpolated Y = <target>` for a separate fit and `Interpolated <Y title>: Y = <target>` for a global fit. Multiple roots for one target share one trace. The target list is echoed in `result.params.interpolation_y`.

## Figure JSON and style

The figure is built with `plotly.graph_objects` and serialized with
`plotly.io.to_json(validate=True)` through the shared `serialize_figure` helper. The
returned `figure.data` and `figure.layout` are strict JSON with no `NaN`/`Infinity`
(checked with `json.dumps(..., allow_nan=False)`). Layout uses the explicit style:
background colors, font, centered title when non-empty, x/y axis titles, and
`template: {}` (the wire layout keeps an empty template rather than Plotly's large
default template). The title is anchored at the top of the figure with font-scaled top
padding and top margin, and the bottom margin scales with the font size so x-axis
titles with descenders do not clip. When the legend is shown, the top margin adds room
for one horizontal legend row so the legend does not overlap the title. User-supplied
titles, axis titles, column titles, and hover text are HTML-escaped. No statistics are
computed in TypeScript or by Plotly.js.

The frontend `XyGraphPanel.tsx` posts the explicit params through TanStack Query on
each save revision and form submit and renders the returned figure with
`PlotlyChart.tsx`. When the figure has no traces, the chart and export controls are
hidden and only the notes are shown. For regression graphs it also offers a refit
control for manually omitted indices and a **Use flagged points** button that fills
the omitted-indices field from
`result.refit_flagged_indices`, plus a refit comparison table built from
`result.refit_comparisons`.

## Validation

- **Unit/property tests:** `backend/tests/unit/test_xy_graphs.py` covers row-order
  preservation for unsorted X values, multiple Y series and legend, missing/non-numeric
  pair classification and notes, scatter vs line gap behavior with edge trimming,
  unavailable series/table notes,   explicit style application and HTML escaping, per-series style order, repetition,
  single-series fallback, shared nonlinear trace styles, nonlinear interpolation
  markers and error bars, weighting and excluded-row notes, validation errors,
  extreme finite values, strict JSON, and
  Hypothesis row-order/JSON checks.
- **API tests:** `backend/tests/api/test_xy_graphs.py` covers defaults and explicit
  param echo, row order, line params, recomputation after cell edits, 422 validation
  (invalid params, multiple X columns, non-XY tables), 404 for missing tables, and
  multi-user owner scoping.
- **Golden tests:** `backend/tests/golden/test_simple_linear_regression_golden.py`
  compares regression band values, fitted line, prediction band, confidence band,
  standardized residuals, and Cook's distance against base R `predict`,
  `rstandard`, and `cooks.distance` on the shared simple-regression fixture. It
  also checks the influence thresholds and flags against base R
  `influence.measures`, including an outlier example. The nonlinear graph golden
  test in `backend/tests/golden/test_nonlinear_regression_golden.py` checks global
  curve, confidence-band, and residual traces against the R `nls` `global_cases`
  fixture, including explicit per-series trace colors and shapes. The nonlinear analysis golden test checks both band and residual point
  values for all separate and global cases. The pairing/missing rules and
  scatter/line graphs are covered by unit and API tests above.
- **Rendered layout tests:** `backend/tests/unit/test_column_xy_graph_rendering.py`
  uses the shared helpers in `backend/tests/unit/rendered_layout.py` to render a
  two-series scatter figure at 36 px. It checks the title, legend entries, x/y axis
  titles and tick labels for clipping, overlap, and side-by-side text gaps.
- **Browser and export layout matrix:** `backend/tests/unit/test_graph_layout_matrix.py`
  checks Plotly.js browser screenshots and exported PNGs for XY scatter graphs at 15,
  16, and 48 px fonts, along with Column, Grouped, Volcano, and Contingency graphs.

### Known limitations and conventions

- Exactly one shared X column per XY table; multiple X columns with pairing rules are
  deferred. On tables with two or more X columns the table page shows multiple
  linear regression instead of this graph panel.
- No sorting or curve joining; line graphs connect points in table row order and break
  at skipped rows. No jitter or smoothing. Regression graphs support one Y column and
  straight-line fits only. Nonlinear curve graphs support one built-in or user-defined
  equation, with the fitted curve, observed points, confidence and prediction bands, and
  residual panels: one Y column for separate fits, or at least two Y columns when
  `shared_parameters` is set. Custom equations support shared parameters and
  interpolation. ROUT is not available in XY graphs. Prediction bands are omitted when
  the fit has no band points, such as weighted fits.
- Per-series styles cover colors and point shapes only; per-series point sizes, line
  widths, and custom legend styling are not supported yet.
- Core/style settings persist per table on **Update graph** (ADR 0007).
- PNG/SVG/PDF export and per-table saved export defaults are available via the export
  controls and `/graphs/xy/export`; see `docs/graphs/export.md`.
