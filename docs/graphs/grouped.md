# Grouped table graphs

Graph key: `grouped`

- Code: `backend/app/graphs/models.py` (`GroupedGraphParams`, `GroupedGraphStyle`,
  `GroupedGraphInput`, `GroupedGraphResult`, `GraphGroupResult`), `grouped.py` (pure
  orchestration, replicate grouping, and descriptive reuse), `grouped_figures.py`
  (Plotly grouped bar builder), `common.py` (shared layout/style/serialization and
  bar-error helpers), and `scene.py` (`GroupedGroupScene`). The service wrapper is
  `backend/app/services/graphs.py`; the API route is `backend/app/api/graphs.py`.
- API: `POST /api/tables/{table_id}/graphs/grouped` with an optional JSON body of
  explicit `GroupedGraphParams`. Missing/unowned tables return 404; invalid params or
  non-Grouped tables return 422 with a plain-language detail. Results are computed on
  demand from the saved table. See ADR 0005.
- Scope: Grouped tables (`kind = "grouped"`), whose columns all have
  `role = "value"`. Each bar category is a group formed from the table columns; see
  grouping rules below.

## Parameters

All options are explicit Pydantic fields, validated by the API and echoed in
`result.params`:

| Parameter | Default | Constraints / choices | Meaning |
| --- | --- | --- | --- |
| `graph_type` | `"bar"` | `"bar"` | Grouped bar chart (only graph type in this slice) |
| `bar_statistic` | `"mean"` | `"mean"`, `"median"` | Bar height and label statistic |
| `error_bar` | `"sd"` | `"none"`, `"sd"`, `"sem"`, `"ci"` | Error bar type |
| `confidence_level` | `0.95` | `0 < x < 1` | Confidence level for `ci` error bars and descriptive summaries |
| `show_labels` | `true` | boolean | Show automatic labels (`mean`/`median = ..., n = ...`) |
| `significance_brackets` | `[]` | list of up to 100 bracket objects | Brackets and labels drawn above groups |
| `style` | see below | `GroupedGraphStyle` | Explicit display style |

`GroupedGraphStyle` has the shared `GraphStyle` fields, with the x-axis title default
changed for grouped bars:

| Field | Default | Constraints |
| --- | --- | --- |
| `color` | `"#2f6f9f"` | six-digit hex color `#rrggbb` |
| `background_color` | `"#ffffff"` | six-digit hex color `#rrggbb` |
| `font_family` | `system-ui, -apple-system, "Segoe UI", sans-serif` | max 200 characters |
| `font_size` | `14.0` | `6 <= x <= 72` |
| `title` | `""` | max 200 characters |
| `x_axis_title` | `"Groups"` | max 200 characters |
| `y_axis_title` | `"Value"` | max 200 characters |
| `point_shape` | `"circle"` | `circle`, `square`, `diamond`, `triangle-up`, `cross` |
| `point_size` | `9.0` | `1 <= x <= 50` |

Validation rule: `error_bar` other than `"none"` is only allowed when
`bar_statistic = "mean"`, because SD, SEM, and the mean confidence interval are
defined around the mean, not the median. `point_shape`/`point_size` are echoed for
style compatibility but bars do not use markers, so the style inspector hides those
controls for grouped bars. The frontend sends explicit params; style changes apply on
**Update graph**, which also persists the full explicit params for that table via
`GET/PUT/DELETE /api/tables/{table_id}/graphs/grouped/settings`; saved settings load
when the panel mounts (ADR 0007). **Reset style** restores the Grouped defaults in the
draft and persists them on the next **Update graph**.

## Grouping and data preparation

- A column whose `group` field is non-blank belongs to the group named by that trimmed
  group label. Columns sharing the same group label are **replicate columns of one
  group**; their numeric cells are pooled into one sample for that bar.
- A column with no group (or a whitespace-only group) forms its own group titled by its
  column title (falling back to `Column N` if blank).
- Group order follows the first appearance of each group/column in table column order.
  Replicate values are pooled column-by-column in table column order.
- Cells are parsed with the shared column parser (`backend/app/stats/column_data.py`):
  `null`/whitespace cells count as `missing`; non-numeric or non-finite cells count as
  `non_numeric` and are ignored. Counts and notes are reported per group, and a group
  with any ignored non-numeric cells gets the note
  `"<n> non-numeric or non-finite cell(s) were ignored."`.
- Per group the result reports `group_index`, `title`, `column_indices`, `n`,
  `missing`, `non_numeric`, `available`, `note`, and `notes`.
- A group with no numeric values is unavailable with note `"No numeric values"` and no
  trace. If no group can be plotted, table notes include
  `"No groups could be plotted for this graph."`.

## Bar statistics and errors

Bar heights, error bars, and labels reuse the validated descriptive-statistics
implementation (`compute_descriptive` on the pooled values with the graph's
`confidence_level`, `frequency_bins = 1`, `alpha = 0.05`). Thus the formulas are the
same as documented in `docs/stats/descriptive.md`:

- **Bar height:** group mean (`bar_statistic = "mean"`) or group median
  (`bar_statistic = "median"`).
- **Error bar half-length:**
  - `"sd"`: sample SD (`ddof = 1`);
  - `"sem"`: `SD / sqrt(n)`;
  - `"ci"`: `(ci_upper - ci_lower) / 2` from the two-sided t interval at
    `confidence_level`;
  - `"none"`: no error bar.
- If a requested error bar is unavailable (for example `n = 1` or a CI outside the
  representable range), the bar is still drawn and the error bar is omitted with the
  group note `"Error bar could not be computed for this group."`.
- When `show_labels` is true, labels read `mean = <value>, n = <n>` or
  `median = <value>, n = <n>` with six significant digits.
- A group with numeric values but a summary that is not finite is unavailable with note
  `"Bar summary could not be computed for these data"`.

## Significance brackets

`significance_brackets` adds comparison brackets above grouped bars. Each bracket
object has:

- `group_a_index` and `group_b_index`: zero-based group indices. They must be
  different and inside the table's group range.
- `label`: explicit text drawn above the bracket, for example `***` or `ns`.
- `p_value`: optional p-value in `[0, 1]`, echoed for traceability.

Overlapping brackets are stacked at different heights. A bracket that refers to
an unavailable group is skipped with a graph note. Duplicate category pairs are
rejected.

The frontend significance controls read completed pairwise analysis results for
the current table from the browser query cache. The user can add all comparisons
or only significant comparisons. Significance labels are presentation only:
stars follow the analysis alpha and conventional p-value thresholds.

## Figure JSON and style

The figure is built with `plotly.graph_objects` and serialized with
`plotly.io.to_json(validate=True)` through the shared `serialize_figure` helper.
`figure.data`/`figure.layout` are strict JSON with no `NaN`/`Infinity`. Category tick
labels are the group titles in group order; layout uses the explicit style
(backgrounds, font, title, axis titles, `template: {}`). User-supplied titles, axis
titles, and group labels are HTML-escaped.

The frontend `GroupedGraphPanel.tsx` sends explicit params through TanStack Query on
each save revision and form submit and renders the figure with `PlotlyChart.tsx`.

## Validation

- **Golden values:** `backend/tests/golden/test_grouped_graphs_golden.py` reuses the
  committed R 4.6.2 descriptive fixture (`backend/tests/golden/descriptive/input.csv`
  and `expected.json`) as ungrouped groups and checks mean/median bar heights, SD/CI
  error bars, automatic labels, and empty-group availability against the R-validated
  descriptive values with tolerance `rel = 1e-8`, `abs = 1e-10`. Pooled replicate
  grouping uses the same `compute_descriptive` path; unit tests compare pooled results
  to a direct descriptive computation on the same pooled values.
- **Unit/property tests:** `backend/tests/unit/test_significance_brackets.py` covers
  grouped bracket geometry, stacking, and validation.
  `backend/tests/unit/test_grouped_graphs.py` covers replicate
  pooling and group ordering, mean/median/SD/SEM/CI values and labels,
  median-with-error validation, unavailable error bars, empty/mixed groups and notes,
  group-label trimming and blank-group titles, style application and HTML escaping,
  validation errors, extreme finite values, strict JSON, and Hypothesis bounds/JSON
  checks.
- **API tests:** `backend/tests/api/test_grouped_graphs.py` covers defaults and explicit
  param echo, pooled group metadata, recomputation after cell edits, 422 validation,
  non-Grouped table rejection, 404 for missing tables, and multi-user owner scoping.
- **Not validated:** visual Plotly.js rendering/layout is not screenshot-tested here.

### Known limitations and conventions

- Only bar graphs for Grouped tables in this slice.
- Grouping uses the `group` header for replicates; there is no separate row-group
  label model yet.
- Bars share the single explicit style color; per-bar palettes are not supported yet.
- Significance brackets are display annotations only; they do not compute tests or
  adjust p-values.
- Core/style settings persist per table on **Update graph** (ADR 0007).
- PNG/SVG/PDF export and per-table saved export defaults are available via the export
  controls and `/graphs/grouped/export`; see `docs/graphs/export.md`.
