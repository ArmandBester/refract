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
| `graph_type` | `"bar"` | `"bar"`, `"effect-size"`, `"rank-interval"` | Grouped bar chart or post-hoc interval plots |
| `bar_statistic` | `"mean"` | `"mean"`, `"median"` | Bar height and label statistic |
| `error_bar` | `"sd"` | `"none"`, `"sd"`, `"sem"`, `"ci"` | Error bar type |
| `confidence_level` | `0.95` | `0 < x < 1` | Confidence level for `ci` error bars and descriptive summaries |
| `show_labels` | `true` | boolean | Show automatic labels (`mean`/`median = ..., n = ...`) |
| `significance_brackets` | `[]` | list of up to 100 bracket objects | Explicit brackets drawn above groups |
| `bracket_source` | `null` | post-hoc source object or `null` | Generate brackets/stars or the effect-size/rank-interval plot from a post-hoc result |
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

Bar heights, error bars, and labels reuse the validated descriptive analysis. The
graph service makes one executor call per pooled group on the pooled values with the
graph's `confidence_level`, `frequency_bins = 1`, and `alpha = 0.05`, using the
analysis process pool and cache. Thus the formulas are the same as documented in
`docs/stats/descriptive.md`:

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

Requires `bracket_source` with `dunn-posthoc` or `nemenyi`. Draws one horizontal
marker per available pairwise comparison at the mean rank difference with a zero
reference line. Dunn intervals are pointwise normal intervals; Nemenyi intervals
are simultaneous intervals. Returned figure axis titles are fixed to
`Mean rank difference` (x-axis) and `Comparison` (y-axis); other style fields
apply. Hover text shows the interval type, confidence level, and interval bounds.
The graph panel summary shows the method, interval type, and confidence level.
Manual `significance_brackets` are rejected. The source `confidence_level`
controls the interval level, and the figure uses the same R-validated values as
the post-hoc result. `only_significant`, `alpha`, and `adjustment` do not affect
the intervals; every available comparison is plotted, and the returned `brackets`
list is empty. Nemenyi still requires each group to be one column.

## Significance brackets

There are two alternative bracket inputs. Use only one: sending both
`bracket_source` and a non-empty `significance_brackets` list returns HTTP 422.

`bracket_source` runs the selected post-hoc analysis on the saved table through the
analysis process pool and cache and turns its available comparisons into brackets.
Supported `analysis` keys:
`tukey-hsd`, `games-howell`, `tamhane-t2`, `fisher-lsd`, `holm-sidak`,
`dunnett-t3`, `newman-keuls`, `dunnett`, `dunn-posthoc`, and `nemenyi`. Nemenyi
requires each group to be one column; pooled groups return HTTP 422. Each source
object has:

- `analysis`: the method key above.
- `params`: the explicit params model for that method, with its normal defaults.
- `only_significant`: when true, omit comparisons with p-value at or above alpha.

Stars follow the same conventional thresholds as Column graphs. Dunnett uses the
control group for each pair; Dunn uses adjusted p-values. Unavailable comparisons
are skipped with a graph note. The resolved brackets are returned in
`result.brackets` with their labels and p-values.

`significance_brackets` adds manual comparison brackets above grouped bars. Each
bracket object has:

- `group_a_index` and `group_b_index`: zero-based group indices. They must be
  different and inside the table's group range.
- `label`: explicit text drawn above the bracket, for example `***` or `ns`.
- `p_value`: optional p-value in `[0, 1]`, echoed for traceability.

Overlapping brackets are stacked at different heights. A bracket that refers to
an unavailable group is skipped with a graph note. Duplicate category pairs are
rejected.

The frontend significance controls select a post-hoc analysis and send explicit
`bracket_source` params. For Dunnett, the controls also send the selected group
through `params.control_group_index`. In interval modes, the Alpha and
only-significant controls are hidden because they do not affect the intervals;
the controls keep the source analysis choices limited to valid methods. The backend
computes p-values, filtering, brackets, and intervals; the frontend only displays
the returned `result.brackets` and figure.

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
- **Bracket golden values:** `backend/tests/golden/test_bracket_stars_golden.py` uses
  the base R 4.6.2 fixture in `backend/tests/golden/brackets/` for Tukey p-values,
  filtering, stars, and annotations.
- **Unit/property tests:** `backend/tests/unit/test_significance_brackets.py` covers
  grouped bracket geometry, stacking, validation, and all post-hoc bracket sources.
  `backend/tests/unit/test_grouped_graphs.py` covers replicate
  pooling and group ordering, mean/median/SD/SEM/CI values and labels,
  median-with-error validation, unavailable error bars, empty/mixed groups and notes,
  group-label trimming and blank-group titles, style application and HTML escaping,
  validation errors, extreme finite values, strict JSON, and Hypothesis bounds/JSON
  checks.
- **API tests:** `backend/tests/api/test_grouped_graphs.py` covers defaults and explicit
  param echo, pooled group metadata, recomputation after cell edits, 422 validation,
  non-Grouped table rejection, 404 for missing tables, worker execution with one
  descriptive call per pooled group, post-hoc source worker execution, cache reuse,
  and multi-user owner scoping.
- **Not validated:** visual Plotly.js rendering/layout is not screenshot-tested here.

### Known limitations and conventions

- Only bar graphs for Grouped tables in this slice.
- Grouping uses the `group` header for replicates; there is no separate row-group
  label model yet.
- Bars share the single explicit style color; per-bar palettes are not supported yet.
- Significance brackets are display annotations only. `bracket_source` reuses the
  validated post-hoc analysis; it does not run a new or adjusted test.
- Core/style settings persist per table on **Update graph** (ADR 0007).
- PNG/SVG/PDF export and per-table saved export defaults are available via the export
  controls and `/graphs/grouped/export`; see `docs/graphs/export.md`.
