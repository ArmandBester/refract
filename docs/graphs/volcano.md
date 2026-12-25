# Volcano plots

Graph key: `volcano`

- Code: `backend/app/graphs/models.py` (`VolcanoGraphParams`, `VolcanoGraphStyle`,
  `VolcanoGraphResult`, `VolcanoPointResult`), `volcano.py` (point preparation,
  reference lines, and Plotly scatter builder), `common.py` (shared layout and
  serialization), services in `backend/app/services/graphs.py`, and routes in
  `backend/app/api/graphs.py`. Frontend: `frontend/src/tables/VolcanoPanel.tsx`.
- API: `POST /api/tables/{table_id}/graphs/volcano` with an optional JSON body of
  explicit `VolcanoGraphParams`. Missing/unowned tables return 404; invalid params,
  out-of-range control groups, or non-Column/Grouped tables return 422 with a
  plain-language detail. Results are computed on demand from the saved table.
- Scope: Column and Grouped tables. XY and other kinds return 422. The volcano plot is
  a graph built from the multiple-t-test result (see `docs/stats/multiple-t-tests.md`);
  it is not a separate statistical procedure. The service runs the multiple-t-test
  analysis through the analysis process pool and cache, then passes the validated
  result to the pure graph builder.
- Export: `POST /api/tables/{table_id}/graphs/volcano/export` with
  `{ "graph": VolcanoGraphParams, "export": GraphExportParams }`; filename stem is
  `<sanitized table name>-volcano`. Uses the same backend-built figure and PNG/SVG/PDF
  exporter as other graph families (`docs/graphs/export.md`).
- Settings: `GET/PUT/DELETE /api/tables/{table_id}/graphs/volcano/settings` persist
  the full explicit volcano params per table (ADR 0007). Because Column/Grouped tables
  already have a graph settings slot for their primary graph family, volcano settings
  use a separate nullable `tables.volcano_graph_settings` JSON column added by
  migration `0005_volcano_graph_settings.py`, so saving a volcano plot never
  overwrites Column/Grouped graph settings.

## Parameters

All options are explicit Pydantic fields, validated by the API and echoed in
`result.params`:

| Parameter | Default | Constraints / choices | Meaning |
| --- | --- | --- | --- |
| `analysis` | see below | `MultipleTParams` | Multiple-t-test options used to compute comparisons |
| `effect_metric` | `"mean_difference"` | `"mean_difference"`, `"cohens_d"` | Effect-size measure on the x-axis |
| `p_value_type` | `"adjusted"` | `"raw"`, `"adjusted"` | Which p-value to plot on the y-axis |
| `alpha` | `0.05` | `0 < x < 1` | Significance threshold for coloring/point classification |
| `effect_threshold` | `0.0` | finite number | Value drawn as vertical reference lines at `±effect_threshold` (one center line when `0`) |
| `show_labels` | `true` | boolean | Show `group A vs group B` text labels and include them in hover text |
| `style` | see below | `VolcanoGraphStyle` | Explicit display style |

`analysis` defaults to `MultipleTParams()`: `test = "student_t"`,
`comparison_mode = "all_pairs"`, `control_group = 0`, `alternative = "two-sided"`,
`confidence_level = 0.95`, `alpha = 0.05`, and
`adjustment = "benjamini_hochberg"`. Every analysis option is explicit and echoed in
both `params.analysis` and the underlying multiple-t-test computation. Volcano
`alpha` is a separate plot-significance threshold; it does not re-run or alter the
analysis p-values/rejection flags, and a note is included when the two alpha values
differ.

`VolcanoGraphStyle` has all shared `GraphStyle` fields plus:

| Field | Default | Constraints |
| --- | --- | --- |
| `color` | `"#b23a48"` | six-digit hex color `#rrggbb` (significant up points) |
| `background_color` | `"#ffffff"` | six-digit hex color |
| `font_family` | `system-ui, -apple-system, "Segoe UI", sans-serif` | max 200 characters |
| `font_size` | `14.0` | `6 <= x <= 72` |
| `title` | `""` | max 200 characters |
| `x_axis_title` | `"Effect size"` | max 200 characters |
| `y_axis_title` | `"-log10(p-value)"` | max 200 characters |
| `point_shape` | `"circle"` | `circle`, `square`, `diamond`, `triangle-up`, `cross` |
| `point_size` | `9.0` | `1 <= x <= 50` |
| `down_color` | `"#2f6f9f"` | six-digit hex color (significant down points) |
| `non_significant_color` | `"#9aa5b1"` | six-digit hex color (non-significant points) |

The frontend sends explicit params; style changes apply on **Update volcano plot**,
which also persists the full explicit params via the volcano settings route. The panel
loads saved settings before rendering controls, initializes drafts and applied params
from them, and falls back to defaults with an error notice on load failure. Table
cell-edit revisions keep applied settings and recompute the graph.

## Computation and figure

1. The service converts the table snapshot to a multiple-t-test input, runs
   `compute_multiple_t` with `params.analysis`, and builds the graph from the returned
   comparisons. Grouped tables use the same replicate-pooling rules as the analysis;
   the resolved `groups` list is echoed in the graph result.
2. For each comparison, the plotted effect is `estimate` (mean difference) or
   `effect_size` (Cohen's d); the plotted p-value is `p_value` (raw) or
   `adjusted_p_value` (adjusted). The y coordinate is `-log10(p)`.
3. **Significance and direction:** an available point is significant when
   `p <= volcano alpha` and its effect is nonzero; significant points with positive
   effect are `"up"` (style `color`), negative effect are `"down"` (style
   `down_color`), and all others are `"none"` (style `non_significant_color`). The
   effect threshold draws vertical dashed reference lines and does not gate
   significance or filter points.
4. **P-value underflow:** if a p-value is exactly `0` or `-log10(p)` is not finite, the
   point is plotted at `-log10(1e-300) = 300` and a result note says so. All plotted
   points and output JSON remain finite.
5. **Unavailable comparisons:** comparisons that could not be computed (for example
   `n = 1` or zero variance) or whose selected effect/p-value is missing are returned
   in `points` with `available = false`, `effect`/`p_value`/`neg_log10_p`/`significant`/
   `direction = null`, and a note; they are not plotted. A note reports the count. If no
   comparison can be plotted, the result has no traces and a table note says so.
6. **Reference lines:** one horizontal dashed line at
   `y = -log10(volcano alpha)` across the plot; vertical dashed lines at
   `x = ±effect_threshold` (a single line at `x = 0` when the threshold is zero).
7. **Traces:** up, down, and non-significant points are emitted as separate Plotly
   scatter traces, in that order, only when the bucket is non-empty. Each trace includes
   backend-computed coordinates, a hover template showing the comparison label, effect
   and selected p-value, and labels when `show_labels` is true. Figures use
   `plotly.graph_objects` and strict serialization via `serialize_figure`; titles,
   axis titles, and comparison labels are HTML-escaped. The layout uses the explicit
   style, `template: {}`, and a legend.

## Result schema

`VolcanoGraphResult` echoes `table_id`, `table_name`, `kind`, `params`, and `groups`,
plus:

- `points`: one `VolcanoPointResult` per comparison with `comparison_index`,
  `group_a_index`, `group_b_index`, `group_a_title`, `group_b_title`, `available`,
  `effect`, `p_value`, `neg_log10_p`, `significant`, `direction` (`"up"`, `"down"`,
  `"none"`, or `null`), and `note`.
- `figure`: the backend-built `FigurePayload` (`data` + `layout`).
- `notes`: table-level notes (underflow floor, unavailable points, no plottable
  points, or alpha mismatch).

## Validation

- **Unit tests:** `backend/tests/unit/test_volcano_graph.py` covers defaults,
  point/trace classification and ordering, reference lines, raw vs adjusted p-values,
  mean difference vs Cohen's d, alpha/threshold/show-label controls, alpha mismatch
  note, Grouped pooling, style application and HTML escaping, unavailable points,
  all-unavailable graphs, p = 0 flooring, strict JSON, and params validation.
- **API tests:** `backend/tests/api/test_volcano_graphs.py` covers defaults/echo,
  figure/point contract, Grouped tables, explicit params/style, recomputation after
  cell edits, worker execution and cache reuse, 422 validation and wrong-kind
  rejection, 404s, export contract and filename, settings roundtrip/isolation from
  Column settings, validation, clearing, migration column presence, owner scoping in
  multi-user mode, and unauthorized access.
- **Statistics validation:** plotted effects and p-values come directly from the
  multiple-t-test result validated against base R in
  `backend/tests/golden/test_multiple_t_golden.py`.
- **Not validated:** visual Plotly.js rendering/layout is not screenshot-tested here.

### Known limitations and conventions

- Only Column and Grouped tables; no per-point custom labels or search/highlight yet.
- The effect threshold only renders reference lines; points are not filtered or
  reclassified by the threshold.
- Volcano settings are a separate per-table slot from Column/Grouped graph settings;
  export defaults remain shared per table.
