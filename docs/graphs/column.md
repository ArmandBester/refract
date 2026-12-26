# Column table graphs

Graph key: `column`

- Code: `backend/app/graphs/models.py` (Pydantic graph spec, style, and result models),
  `column.py` (pure orchestration and table validation), `common.py` (shared
  layout/serialization/bar helpers), `column_figures.py` (dot, bar, box, and violin
  figure builders), `column_distribution_figures.py` (QQ and frequency-histogram
  builders), `scene.py` (internal column scene). The service wrapper is
  `backend/app/services/graphs.py`; the API route is `backend/app/api/graphs.py`.
- API: `POST /api/tables/{table_id}/graphs/column` with an optional JSON body of
  explicit `ColumnGraphParams`; returns the figure JSON, echoed `params`, per-column
  availability/notes, and table-level notes. See ADR 0005.
- Scope: Column tables (`kind = "column"`); XY and Grouped tables return HTTP 422 on
  this route and have their own `docs/graphs/xy.md` and `docs/graphs/grouped.md`.
  Each column is drawn at its own x position in table column order. Results are built
  on demand from the current saved table.

## Parameters

All options are explicit Pydantic fields, validated by the API and echoed in
`result.params`:

| Parameter | Default | Constraints / choices | Meaning |
| --- | --- | --- | --- |
| `graph_type` | `"dot"` | `"dot"`, `"bar"`, `"box"`, `"violin"`, `"qq"`, `"histogram"`, `"effect-size"`, `"rank-interval"` | Which column graph to build |
| `bar_statistic` | `"mean"` | `"mean"`, `"median"` | Bar height and label statistic (bar graphs) |
| `error_bar` | `"sd"` | `"none"`, `"sd"`, `"sem"`, `"ci"` | Error bar type (bar graphs) |
| `confidence_level` | `0.95` | `0 < x < 1` | Confidence level for `ci` error bars and graph descriptive summaries |
| `frequency_bins` | `10` | integer `1..200` | Number of equal-width bins for frequency histograms |
| `show_labels` | `true` | boolean | Show automatic bar labels (`mean`/`median = ..., n = ...`) |
| `significance_brackets` | `[]` | list of up to 100 bracket objects | Explicit brackets drawn above categories |
| `bracket_source` | `null` | post-hoc source object or `null` | Generate brackets/stars or the effect-size/rank-interval plot from a post-hoc result |
| `style` | see below | `GraphStyle` | Explicit display style |

`GraphStyle` fields, all explicit and echoed:

| Field | Default | Constraints |
| --- | --- | --- |
| `color` | `"#2f6f9f"` | six-digit hex color `#rrggbb` |
| `background_color` | `"#ffffff"` | six-digit hex color `#rrggbb` |
| `font_family` | `system-ui, -apple-system, "Segoe UI", sans-serif` | max 200 characters |
| `font_size` | `14.0` | `6 <= x <= 72` |
| `title` | `""` | max 200 characters |
| `x_axis_title` | `"Columns"` | max 200 characters |
| `y_axis_title` | `"Value"` | max 200 characters |
| `point_shape` | `"circle"` | `circle`, `square`, `diamond`, `triangle-up`, `cross` |
| `point_size` | `9.0` | `1 <= x <= 50` |

Validation rule: `error_bar` other than `"none"` is only allowed when
`bar_statistic = "mean"`, because SD, SEM, and the mean confidence interval are
defined around the mean, not the median. Other graph types echo the bar options but do
not use them. The frontend sends explicit `ColumnGraphParams`, and the graph panel's
style inspector exposes the shared style fields. Point shape/size controls are shown
for dot plots and box-and-whisker plots (outlier markers); bar and violin graphs still
send explicit values for those fields. Style changes apply on **Update graph**, which
also persists the full explicit params for that table via
`GET/PUT/DELETE /api/tables/{table_id}/graphs/column/settings`; saved settings load
when the panel mounts (ADR 0007). **Reset style** restores the Column defaults in the
draft and persists them on the next **Update graph**.

## Data preparation and descriptive statistics

Each column is parsed with the shared column parser in `backend/app/stats/column_data.py`:
trimmed cells that are `null` or whitespace count as `missing`; non-numeric or
non-finite cells (`NaN`, `inf`, `-Inf`, text) count as `non_numeric`, are ignored, and
produce a note. The graph service runs the validated descriptive analysis through the
analysis process pool and result cache with `confidence_level` and `frequency_bins`
from the graph params and `alpha = 0.05`, then passes the result to the pure graph
builder. Thus bar heights, error bars, and box quartiles are exactly the values
documented and validated in `docs/stats/descriptive.md`. `bracket_source` also runs
its post-hoc analysis through the executor and cache; timeout maps to 504 and memory
or worker failure maps to 503.

## Graph types

### Dot plot (`dot`)

One marker per numeric value, placed at the column's x category position with the
explicit point shape, size, and color. No jitter is added; repeated values overlap.
Missing and non-numeric cells are ignored. A column with no numeric values is reported
as unavailable with note `"No numeric values"`. Hovering a marker shows its column title
and value.

### Bar chart with error bars (`bar`)

- Bar height is the column mean (`bar_statistic = "mean"`) or median
  (`bar_statistic = "median"`).
- Error bar half-lengths are:
  - `"sd"`: sample SD (`ddof = 1`);
  - `"sem"`: `SD / sqrt(n)`;
  - `"ci"`: `(ci_upper - ci_lower) / 2` from the two-sided t interval at
    `confidence_level`;
  - `"none"`: no error bar.
- If a requested error bar is unavailable (for example `n = 1` or a CI outside the
  representable range), the bar is still drawn and the error bar is omitted with a note
  `"Error bar could not be computed for this column."`.
- Automatic labels show `mean = <value>, n = <n>` or `median = <value>, n = <n>` when
  `show_labels` is true, formatted with six significant digits.
- A column with no numeric values is unavailable with note `"No numeric values"`.

### Box-and-whisker (`box`)

All box geometry is computed in Python and emitted as explicit Plotly traces/shapes,
so Plotly.js does not compute quartiles or whiskers:

- `Q1`, median, and `Q3` are the descriptive quartiles computed with NumPy linear
  interpolation (method `"linear"`, matching R `quantile(..., type = 7)` and the
  golden descriptive fixture).
- `IQR = Q3 - Q1`. Tukey fences are `Q1 - 1.5 * IQR` and `Q3 + 1.5 * IQR`; if a fence
  overflows the finite double range it is treated as unbounded on that side. Whiskers
  run from `Q1`/`Q3` to the most extreme observed values inside the fences. Values
  outside the fences are drawn as point markers with the explicit point shape/size.
- The box polygon and median line use the explicit style color; the box fill uses the
  same color at 25% alpha.
- A constant column (or `n = 1`) produces a collapsed box with a median line and no
  whisker/outlier markers. A column with no numeric values is unavailable with note
  `"No numeric values"`.

### Violin (`violin`)

Violin density is computed in Python with SciPy `gaussian_kde` using its default
Scott bandwidth on power-of-two-scaled values; no density is computed in the browser.

- Requires at least 2 numeric values (`"Violin requires at least 2 numeric values"`) and
  variable data (`"Violin density requires variable data"`); empty columns are
  unavailable with `"No numeric values"`.
- The KDE is evaluated on 65 equally spaced points between the column minimum and
  maximum (in scaled space to avoid overflow, then mapped back to original units).
  Densities are normalized to a maximum half-width of `0.35` category units so
  violins have the same maximum width; the polygon is a filled symmetric outline.
- A median line is drawn at the descriptive median; its half-width is the local density
  fraction (minimum `0.04` category units).
- The violin shape is a display density only; it is not used as an inferential
  statistic and has no R reference.

### QQ plot (`qq`)

- Uses the descriptive QQ points: standard normal theoretical quantiles
  `Phi^-1((i + 0.5) / n)` against sorted sample values, computed in Python and validated
  by the golden descriptive fixture.
- One marker trace per available column using the explicit point shape/size/color;
  hovering shows theoretical and sample values. A dashed normal reference line
  `sample = mean + SD * theoretical` is drawn for each column from the backend-computed
  descriptive mean and SD (omitted if it would be non-finite).
- Columns with fewer than 2 numeric values are unavailable with
  `"QQ plot requires at least 2 numeric values"`; constant columns are unavailable with
  `"QQ plot requires variable data"`; empty columns are unavailable with
  `"No numeric values"`.

### Frequency histogram (`histogram`)

- Uses `frequency_bins` equal-width bins from the descriptive frequency distribution
  over `[min, max]`; counts, bin centers, and widths are computed in Python and emitted
  as `Bar` traces, one per available column.
- Bin ranges match `docs/stats/descriptive.md`; constant columns produce one bar (a
  fixed display width of 1.0 around the constant value) with a note that all values are
  identical. Empty columns are unavailable with `"No numeric values"`.
- Marker fills use the explicit style color at 55% alpha with a solid same-color edge.

### Effect-size intervals (`effect-size`)

Requires `bracket_source` with a mean-comparison post-hoc method (not Dunn or
Nemenyi). Draws one horizontal marker per available pairwise comparison at Hedges'
g, with noncentral-t confidence-interval error bars and a zero reference line.
Returned figure axis titles are fixed to `Hedges' g` (x-axis) and `Comparison`
(y-axis); other style fields apply.
Manual `significance_brackets` are rejected. The source `confidence_level`
controls the Hedges' g interval level. Hover text shows each Hedges' g with its
confidence interval bounds, and the graph panel summary shows the chosen
confidence level. The figure uses the same R-validated effect sizes as the
analysis result. `only_significant` and `alpha` do not affect the intervals;
every available comparison is plotted, and the returned `brackets` list is empty.

### Mean-rank difference intervals (`rank-interval`)

Requires `bracket_source` with `dunn-posthoc`; Nemenyi is Grouped-only. Draws one
horizontal marker per available pairwise comparison at the mean rank difference
with pointwise normal confidence-interval error bars and a zero reference line.
Returned figure axis titles are fixed to `Mean rank difference` (x-axis) and
`Comparison` (y-axis); other style fields apply. Hover text shows the pointwise
confidence interval at the selected level and its bounds. The graph panel summary
shows the method, pointwise interval type, and confidence level. Manual
`significance_brackets` are rejected. The source `confidence_level` controls the
interval level, and the figure uses the same R-validated values as the Dunn result.
`only_significant`, `alpha`, and `adjustment` do not affect the intervals; every
available comparison is plotted, and the returned `brackets` list is empty.

## Significance brackets

There are two alternative bracket inputs. Use only one: sending both
`bracket_source` and a non-empty `significance_brackets` list returns HTTP 422.

`bracket_source` computes the selected post-hoc analysis on the saved table in
Python and turns its available comparisons into brackets. Supported `analysis` keys:
`tukey-hsd`, `games-howell`, `tamhane-t2`, `fisher-lsd`, `holm-sidak`,
`dunnett-t3`, `newman-keuls`, `dunnett`, and `dunn-posthoc`. Nemenyi is Grouped-only
and returns HTTP 422 on Column graphs. Each source object has:

- `analysis`: the method key above.
- `params`: the explicit params model for that method, with its normal defaults.
- `only_significant`: when true, omit comparisons with p-value at or above alpha.

Stars use the analysis alpha and conventional thresholds: `p < 0.0001` gives
`****`, `p < 0.001` gives `***`, `p < 0.01` gives `**`, `p < alpha` gives `*`,
and otherwise `ns`. Dunnett uses the control group for each pair; Dunn uses
adjusted p-values. Unavailable comparisons are skipped with a graph note. The
resolved brackets are returned in `result.brackets` with their labels and p-values.
Graph types QQ and histogram reject any bracket input with HTTP 422.

`significance_brackets` adds manual comparison brackets above column categories.
Each bracket object has:

- `group_a_index` and `group_b_index`: zero-based category indices. They must be
  different and inside the table's column range.
- `label`: explicit text drawn above the bracket, for example `***` or `ns`.
- `p_value`: optional p-value in `[0, 1]`, echoed for traceability.

Brackets are available for dot, bar, box, and violin graphs. QQ and histogram
graphs reject brackets with HTTP 422. Overlapping brackets are stacked at
different heights. A bracket that refers to an unavailable column is skipped
with a graph note. Duplicate category pairs are rejected.

The frontend significance controls select a post-hoc analysis and send explicit
`bracket_source` params. For Dunnett, the controls also send the selected group
through `params.control_group_index`. In interval modes, the Alpha and
only-significant controls are hidden because they do not affect the intervals;
the controls keep the source analysis choices limited to valid methods. The backend
computes p-values, filtering, brackets, and intervals; the frontend only displays
the returned `result.brackets` and figure.

## Figure JSON and style

The figure is built with `plotly.graph_objects` and serialized with
`plotly.io.to_json(validate=True)`. The response carries `figure.data` and
`figure.layout` as strict JSON with no `NaN`/`Infinity` (also checked with
`json.dumps(..., allow_nan=False)`). Layout uses the explicit style fields: background
colors, font, title (centered when non-empty), x/y axis titles, category tick labels in
column order, and an empty Plotly template (`template: {}`). The title is anchored at
the top of the figure with font-scaled top padding and top margin; the shared layout
also scales the bottom margin with the font size so x-axis titles with descenders do
not clip. When a graph has a legend, the shared layout adds room for one horizontal
legend row above the plot. User-supplied titles, axis titles, and column tick labels
are HTML-escaped. Non-finite derived values are never emitted; unavailable figures
report notes instead.

The frontend `PlotlyChart.tsx` calls `Plotly.react` with the returned figure and
`{ responsive: true, displaylogo: false }`, purging the plot on unmount. No statistics
are computed in TypeScript or by Plotly.js.

## Validation

- **Golden values:** `backend/tests/golden/test_column_graphs_golden.py` uses the
  existing committed R-generated descriptive fixture (`backend/tests/golden/descriptive/`;
  base R 4.6.2) and checks dot trace values, bar heights and SD/CI error bars, median
  bars/labels, box quartiles/medians, violin availability, QQ points, and frequency
  histogram bins/counts against R-validated expected values with tolerance
  `rel = 1e-8`, `abs = 1e-10`. No new R script is needed because every plotted
  statistic is the already-validated descriptive value.
- **Bracket golden values:** `backend/tests/golden/test_bracket_stars_golden.py` uses
  `backend/tests/golden/brackets/` (`input.csv`, base R 4.6.2 `generate.R` using
  `TukeyHSD` p adj values and star thresholds, committed `expected.json`) to check
  generated bracket p-values, filtering, labels, and figure annotations.
- **Unit/property tests:** `backend/tests/unit/test_significance_brackets.py` covers
  bracket geometry, stacking, validation, skipped categories, and grouped brackets.
  `backend/tests/unit/test_column_graphs.py` covers dot/bar/
  box/violin/qq/histogram behavior, missing/non-numeric cells, empty/constant/
  single-value columns, median-with-error-bar validation, bar error fallback notes,
  Tukey whiskers and outliers, violin polygon bounds/determinism, QQ reference lines,
  histogram bin geometry, style application and HTML escaping, extreme finite values,
  JSON safety for every graph type, and Hypothesis property checks for bar/violin
  bounds and strict JSON.
- **API tests:** `backend/tests/api/test_graphs.py` covers defaults and explicit param
  echo, invalid params 422, non-Column tables 422, recomputation after cell edits,
  worker execution and cache reuse for descriptive and bracket-source analyses, 504
  timeout, 503 memory failure, and owner scoping (404 for other users/missing tables).
- **Rendered layout tests:** `backend/tests/unit/test_column_xy_graph_rendering.py`
  uses the shared helpers in `backend/tests/unit/rendered_layout.py` to render bar and
  histogram figures at 36 px. It checks the title, x/y axis titles and tick labels
  (including an x-axis title with a descender), and the histogram legend for clipping,
  overlap, and side-by-side text gaps.
- **Not numerically validated:** violin density curves (display only, deterministic
  SciPy KDE behavior covered by unit tests). Browser screenshot and exported PNG layout
  checks for Column bar graphs at 15, 16, and 48 px fonts live in
  `backend/tests/unit/test_graph_layout_matrix.py`.

### Known limitations and conventions

- Only Column tables are supported by this graph key; see `docs/graphs/xy.md` and
  `docs/graphs/grouped.md` for the other table kinds.
- The UI style inspector exposes colors, fonts, titles, axis titles, and point
  shape/size (dot, box, and QQ) with client-side validation mirroring the backend
  constraints. Core and style settings persist per table when **Update graph** is
  submitted and load on panel mount (ADR 0007).
- QQ and histogram graphs use the explicit `style.x_axis_title` and
  `style.y_axis_title` fields; the Column family defaults remain `"Columns"` and
  `"Value"` unless changed in the style inspector.
- PNG/SVG/PDF export and per-table saved export defaults are available via the
  export controls and `/graphs/column/export`; see `docs/graphs/export.md`.
- Dot plots have no jitter, and violin bandwidth is fixed to SciPy's default Scott
  rule (not yet an explicit option).
- Significance brackets are display annotations only. `bracket_source` reuses the
  validated post-hoc analysis; it does not run a new or adjusted test.
- The full `plotly.js-dist-min` bundle is currently imported, which increases the
  production frontend bundle; code-splitting/optimization is a later polish item.
