# Contingency count graphs

Graph key: `contingency`

- Code: `backend/app/graphs/contingency_models.py` (`ContingencyGraphParams`,
  `ContingencyGraphStyle`, `ContingencyGraphResult`,
  `ContingencyGraphExportRequest`, `ContingencyGraphSettingsResult`),
  `backend/app/graphs/contingency.py` (grouped/stacked/percent count bar builder),
  `common.py`
  (shared layout and serialization), services in
  `backend/app/services/contingency_graphs.py`, and routes in
  `backend/app/api/contingency_graphs.py`. Frontend:
  `frontend/src/tables/ContingencyGraphPanel.tsx`.
- API: `POST /api/tables/{table_id}/graphs/contingency` with an optional JSON body
  of explicit `ContingencyGraphParams`. Missing or unowned tables return 404;
  invalid params or a non-Contingency table return 422 with a plain-language detail.
- Scope: Contingency tables only. The graph shows the raw counts from the table;
  it runs no statistical test and does not use the analysis worker or cache. It
  reuses the same count parser as the contingency analysis, so blank count cells
  count as zero, blank row labels fall back to `Row N`, and blank column titles
  fall back to `Column N`.
- Export: `POST /api/tables/{table_id}/graphs/contingency/export` with
  `{ "graph": ContingencyGraphParams, "export": GraphExportParams }`; filename
  stem is `<sanitized table name>-contingency`. Uses the same backend-built
  figure and PNG/SVG/PDF exporter as other graph families
  (`docs/graphs/export.md`).
- Settings: `GET/PUT/DELETE /api/tables/{table_id}/graphs/contingency/settings`
  persist the full explicit graph params per table in the existing nullable
  `tables.graph_settings` JSON column (ADR 0007), so no migration is needed.
  Contingency tables have no other graph family, so this slot is not shared.

## Parameters

All options are explicit Pydantic fields, validated by the API and echoed in
`result.params`:

| Parameter | Default | Constraints / choices | Meaning |
| --- | --- | --- | --- |
| `graph_type` | `"grouped"` | `grouped`, `stacked`, `percent` | Bar layout: grouped bars, stacked bars, or 100% stacked bars |
| `orientation` | `"vertical"` | `vertical`, `horizontal` | Bar direction: vertical bars with rows on the x-axis, or horizontal bars with rows on the y-axis |
| `percent_base` | `"row"` | `row`, `column` | Denominator for `percent` bars: row totals or column totals; echoed for all graph types and used only by `percent` |
| `show_labels` | `true` | boolean | Show count values (grouped/stacked) or percentages (percent) on each bar |
| `show_expected_residuals` | `false` | boolean | Add the expected count and Pearson residual to hover text |
| `show_chi_square` | `false` | boolean | Show the chi-square statistic, df, and p-value on the figure |
| `chi_square_yates_correction` | `false` | boolean | Use Yates continuity correction for chi-square; echoed for all graphs and used only when `show_chi_square` is true and the table is 2 by 2 (larger tables stay uncorrected) |
| `show_fisher_exact` | `false` | boolean | Show the Fisher exact two-sided p-value on the figure; echoed for all graphs and used only for 2 by 2 tables (other tables show `not available` with a note) |
| `style` | see below | `ContingencyGraphStyle` | Explicit display style |

`ContingencyGraphStyle` has all shared `GraphStyle` fields plus:

| Field | Default | Constraints | Meaning |
| --- | --- | --- | --- |
| `color` | `"#2f6f9f"` | six-digit hex color | Bar color when `series_colors` is empty |
| `background_color` | `"#ffffff"` | six-digit hex color | Figure background |
| `font_family` | `system-ui, -apple-system, "Segoe UI", sans-serif` | max 200 characters | Figure font |
| `font_size` | `14.0` | `6 <= x <= 72` | Figure font size |
| `title` | `""` | max 200 characters | Figure title |
| `x_axis_title` | `"Rows"` | max 200 characters | Category-axis title (row labels; shown on the x-axis for vertical bars and the y-axis for horizontal bars) |
| `y_axis_title` | `"Count"` | max 200 characters | Value-axis title (counts or percentages; shown on the y-axis for vertical bars and the x-axis for horizontal bars) |
| `point_shape` | `"circle"` | shared style field | Not used by bar traces |
| `point_size` | `9.0` | `1 <= x <= 50` | Not used by bar traces |
| `series_colors` | `[]` | up to 50 six-digit hex colors | Ordered color per count column |

When `series_colors` is empty, every trace uses `style.color`. When it has fewer
entries than count columns, colors repeat from the start of the list. A table
with more than 50 count columns adds a plain-language note and still shows all
columns. If `series_colors` is set, the note says the color list covers only the
first 50 count columns and later columns repeat colors. If `series_colors` is
empty, the note says all columns show in one bar color and only the first 50 can
have their own series color.

The axis title fields have the same meaning in both orientations:
`x_axis_title` (default `Rows`) is the category-axis title for the row labels,
and `y_axis_title` (default `Count`) is the value-axis title for counts or
percentages. For vertical bars the category axis is the x-axis and the value
axis is the y-axis; for horizontal bars the category axis is the y-axis and the
value axis is the x-axis. On a percent graph, when `y_axis_title` has the
default value `Count`, the figure shows `Percent of row` or `Percent of column`
to match `percent_base`; any other `y_axis_title` is used as given.

## Supported tables and figure

- All valid Contingency tables: at least two count columns and one or more rows.
  Table size is not capped beyond the table limits. One-row tables and tables
  larger than 2 by 2 are plotted the same way as 2 by 2 tables.
- A table with zero rows returns an empty figure (`figure.data = []`) with the
  note `The table has no rows to plot.`
- Blank count cells count as zero and plot zero-height bars. A table whose counts
  are all zero plots with no extra note.
- Each table row is one category, in table order: on the x-axis for vertical
  bars and on the y-axis for horizontal bars. There is one bar trace per count
  column, in column order, named with the escaped column title. The legend
  lists the count columns in column order (`traceorder = "normal"`).
- Long row labels on the category axis wrap at word boundaries at 20
  characters per line, using `<br>` line breaks, for both vertical bars
  (x-axis) and horizontal bars (y-axis). A single word longer than 20
  characters is split into 20-character chunks. Each line is HTML-escaped. The
  category axis keeps `automargin = True` so wrapped labels get room. Short
  labels are unchanged. Wrapping changes only the axis tick label: `row_labels`,
  hover text, and other result fields keep the full label.
- `orientation = "vertical"` (default) draws vertical bars
  (`orientation = "v"`). `orientation = "horizontal"` draws horizontal bars
  (`orientation = "h"`) with counts on the x-axis and rows on the y-axis.
  Grouped, stacked, and percent layout, colors, labels, hover text, and notes
  are the same in both orientations; only the axis positions and titles move.
- `graph_type = "grouped"` draws grouped bars with raw counts
  (`barmode = "group"`).
- `graph_type = "stacked"` stacks raw counts in row order (`barmode = "stack"`).
- `graph_type = "percent"` stacks percentages (`barmode = "stack"`): each bar
  value is `100 * count / row_total` when `percent_base = "row"`, or
  `100 * count / column_total` when `percent_base = "column"`. `result.counts`
  still holds the raw counts. A row (or column) whose total is zero plots zero
  percentages and adds a note that names it. Percentages are formatted with 6
  significant digits for labels and hover text. On a percent graph, when
  `style.y_axis_title` is the default `Count`, the figure uses `Percent of row`
  or `Percent of column` to match `percent_base`; any other `y_axis_title` is
  used as given. The echoed `params.style` still shows the style that was sent,
  so the result is the same after a settings save and load. The percent value
  axis (y-axis for vertical bars, x-axis for horizontal bars) is fixed to the
  range 0 to 100 with ticks at 0%, 20%, 40%, 60%, 80%, and 100%. Grouped and
  stacked count graphs keep the automatic value-axis range and no fixed ticks.
  The panel applies the same default-title rule to its draft style (see
  Frontend).
- When `show_labels` is true, grouped bars show raw counts outside the bar, and
  stacked/percent bars use Plotly `auto` text placement. Label color uses the
  higher WCAG 2 contrast ratio with black or white: labels inside stacked and
  percent bars contrast with that trace's bar color, and labels outside bars
  contrast with `style.background_color`. Contrast uses WCAG relative luminance
  with the `0.04045` sRGB threshold and ratio `(L1 + 0.05) / (L2 + 0.05)`.
  When `show_labels` is false, no label font colors are set. Hover text shows
  the row label, the column title, and the raw count; percent bars also show
  the row percentage.
- The legend is centered below the plot area in its own horizontal band
  (`xref = "container"`, `yref = "container"`, `y = 0`). The bottom margin
  grows with the estimated number of wrapped legend rows, so wide legends and
  long column titles do not cover the plot. The top margin reserves room for
  the figure title lines and for the chi-square and Fisher exact annotations
  when they are shown.
- Long figure titles wrap at word boundaries, using `<br>` line breaks. The
  line limit is 60 characters at the default 14 px font size and scales with
  the font size as `max(1, round(60 * 14 / font_size))` characters, for example
  23 characters at 36 px, so large-font titles do not clip at the sides. A
  single word longer than the line limit is split into chunks of that limit.
  Each line is HTML-escaped. Titles within the line limit are unchanged, and
  `params.style.title` keeps the full title. The figure title is anchored at
  the top of the figure (`yref = "container"`, `y = 1.0`, `yanchor = "top"`)
  with top padding `max(30, round(2.1 * font_size))` px. The top margin
  grows with the title line height and font size for each title line, both
  with and without annotations, so wrapped titles do not clip at the top or
  overlap the annotations or plot area.
- Annotation text (chi-square, Fisher exact, and unavailable lines) wraps at
  word boundaries using the same font-scaled line limit as the title
  (`max(1, round(60 * 14 / font_size))` characters, for example 23 at 36 px),
  using `<br>` line breaks. Each line is HTML-escaped. Annotations stack in the
  shared band above the plot with chi-square on top and Fisher exact below;
  each annotation is shifted up by `round(1.45 * font_size)` px for every
  wrapped annotation line below it. The top margin reserves room for the total
  number of wrapped annotation lines plus padding, so large-font annotations
  do not clip at the sides or crowd the title or plot.
- When `show_chi_square` is true, the figure shows the Pearson chi-square
  statistic, df, and p-value as a plain text annotation above the plot area, on
  the left, in its own band below the title and above the plot. The values come
  from the existing contingency analysis (`compute_contingency` with
  `ContingencyParams(yates_correction=chi_square_yates_correction)`), so the
  graph uses the same Python code and number formatting as the analysis panel
  summary. On a 2 by 2 table, the annotation starts `Chi-square
  (Yates-corrected) =` when `chi_square_yates_correction` is true, using the
  Yates-corrected value; otherwise it starts `Chi-square =` and uses the
  uncorrected value. On tables larger than 2 by 2 the option does not apply:
  the annotation starts `Chi-square =` and the statistic is uncorrected even
  when the echoed value is true (the `chi_square.yates_correction` field still
  echoes the request, as in the analysis result). If the test is not available,
  the annotation reads `Chi-square test: not available` and the notes list gives
  the reason. An empty table (no rows) has no annotation. The option works for
  grouped, stacked, and percent bars and both orientations, and affects only
  the figure annotation, not the bar heights.
- When `show_fisher_exact` is true, the figure shows the Fisher exact two-sided
  p-value as a plain text annotation above the plot area, on the left, formatted
  as `Fisher exact (two-sided) p = ...` with the same p-value formatting as the
  analysis summary. The value comes from the existing contingency analysis
  (`compute_contingency`), so the graph runs no separate statistical code. On a
  2 by 2 table, the annotation shows the Fisher exact p-value. On tables that
  are not 2 by 2, or 2 by 2 tables with a zero row or column total, the test is
  unavailable: the annotation reads `Fisher exact test: not available` and the
  notes list gives the reason. The `fisher_exact` result field echoes the
  analysis result when `show_fisher_exact` is true and the table has rows, else
  `null`. An empty table (no rows) has no annotation. When both
  `show_chi_square` and   `show_fisher_exact` are true, the annotations stack in the same band above
  the plot with chi-square on top and Fisher exact below it, and the top margin
  grows for all wrapped annotation lines. The option works for
  grouped, stacked, and percent bars and both orientations, and affects only
  the figure annotation, not the bar heights.
- When `show_expected_residuals` is true, hover text also shows the expected
  count `E_ij = R_i * C_j / N` and the Pearson residual
  `(O_ij - E_ij) / sqrt(E_ij)`, both computed in Python from the same helpers as
  the contingency analysis and formatted with 6 significant digits. This works
  for grouped, stacked, and percent bars; percent hover still shows the
  percentage and raw count. If a row or column total is zero, the expected
  count and residual are undefined: hover shows `not available` for both and a
  note says why. This option only adds hover text; it runs no statistical test.
- **Reference:** the expected counts and Pearson residuals match base R
  `chisq.test(counts)$expected` and `residuals(chisq.test(counts), type =
  "pearson")`. The committed golden fixture
  (`backend/tests/golden/contingency/expected.json`) stores both matrices for
  each case.
- Figures use `plotly.graph_objects` and strict serialization via
  `serialize_figure`; titles, axis titles, row labels, and column titles are
  HTML-escaped. The layout uses the explicit style and `template: {}`.

## Result schema

`ContingencyGraphResult` echoes `table_id`, `table_name`, `kind`, and `params`,
plus:

- `figure`: the backend-built `FigurePayload` (`data` + `layout`).
- `row_labels`: resolved row labels.
- `column_labels`: resolved count column titles.
- `counts`: parsed counts by row and count column.
- `chi_square`: the `ChiSquareResult` from the contingency analysis when `show_chi_square` is true and the table has rows, else `null`.
- `fisher_exact`: the `FisherExactResult` from the contingency analysis when `show_fisher_exact` is true and the table has rows, else `null`.
- `notes`: table-level notes.

## Frontend

`ContingencyGraphPanel.tsx` renders above `ContingencyPanel` on Contingency table
pages. It loads saved settings on mount, offers the graph-type selector
(**Grouped bars**, **Stacked bars**, **100% stacked bars**), the orientation
selector (**Vertical bars**, **Horizontal bars**), the bar-labels
checkbox (shown as **Show count labels** for grouped and stacked bars and as
**Show percentage labels** for 100% stacked bars), the **Show expected counts
and residuals on hover** checkbox, the **Show chi-square test on graph**
checkbox (with a **Use Yates continuity correction (2 by 2 tables)** checkbox
shown when it is checked and the table is 2 by 2; for larger tables a short
note says the correction is off because the table is not 2 by 2), the **Show
Fisher exact p-value on graph** checkbox (shown only for 2 by 2 tables; larger
tables show a short note that Fisher exact is available only for 2 by 2
tables), the shared style controls, and a color picker
plus hex text field for each of the first 50 count columns (same as the shared style and XY per-series
color controls; invalid hex text shows an error on submit and is not sent),
applies and persists params on **Update graph**, renders the figure with
`PlotlyChart`, and exports through `GraphExportControls`.
The per-column color list always matches the current count columns: added columns
get the current style color (or the next saved color), and colors are matched by
position, so after removing a count column the remaining columns keep colors from
the start of the list and **Update graph** submits only the current count. When
per-column colors are in use, **Options used** shows the number of current count
columns. The panel reads the current count
columns from the table page state, which follows structure edits immediately,
so added or removed columns and renamed count columns appear in the pickers
before **Update graph** is clicked. When **100% stacked bars** is selected, a
**Percent base** selector offers **Row percentages** or **Column percentages**.
When the user switches to **100% stacked bars** and the **Value axis title**
field still has the default `Count`, the panel changes it to `Percent of row`
or `Percent of column` to match the base (and back to `Count` when leaving
that graph type); custom axis titles are kept. The panel labels the two title
fields **Category axis title** (`x_axis_title`, default `Rows`) and **Value
axis title** (`y_axis_title`, default `Count`) so they keep the same meaning in
both orientations. **Options used** lists the percent base, the orientation,
the label wording (`percentage labels` for percent bars, `count labels` for
count bars) with labels on or off, the hover expected counts and residuals
when that option is on, the chi-square test (or `chi-square test
(Yates-corrected)` on a 2 by 2 table with Yates on) when that option is on, and
`Fisher exact test` when Fisher exact is on and the table is 2 by 2. The panel
submits `chi_square_yates_correction = false` and `show_fisher_exact = false`
for tables that are not 2 by 2. If saved settings contain
`chi_square_yates_correction = true` for a table that is not 2 by 2 (for
example after the table structure changes), the panel shows the note, the
figure and **Options used** say `chi-square test` without `(Yates-corrected)`,
and the next **Update graph** saves `chi_square_yates_correction = false`. If
saved settings contain `show_fisher_exact = true` for a table that is not 2 by
2, the figure says `Fisher exact test: not available`, **Options used** says
`Fisher exact test (not available)`, and the next **Update graph** saves
`show_fisher_exact = false`.
**Reset style** resets the style draft and per-column colors; defaults persist
when the user next clicks **Update graph**.
**Reset to defaults** calls `DELETE /api/tables/{table_id}/graphs/contingency/settings`
to clear saved settings, then restores the default graph type, bar labels,
style draft, and per-column colors and re-renders the graph with defaults. If
the request fails, an error is shown and the current panel state stays.

## Validation

- **Golden test:** `backend/tests/golden/test_contingency_graph_golden.py` uses the
  committed R contingency fixture counts (`backend/tests/golden/contingency/`) to
  check row/column labels, parsed counts, trace names, x positions, bar heights,
  bar labels, x tick labels, and the y-axis default title, and checks long row
  label wrapping on both the vertical x-axis and horizontal y-axis and checks
  long title wrapping and top-margin growth. The same fixture also checks
  horizontal bar positions and horizontal percent bars
  against the R counts, stacked bar heights and row percentages against the R
  counts, plus the percent value-axis range and percent ticks, label font
  colors, and checks hover expected counts and Pearson residuals against the R
  `chisq.test` expected values and Pearson residuals (including the zero-total
  case that shows `not available`), checks the figure chi-square annotation
  against the R `chisq.test` statistic, df, and p-value for each fixture case,
  including the Yates-corrected cases and the unavailable case, and checks the
  figure Fisher exact annotation against the R `fisher.test` two-sided
  p-values for each fixture case, including non-2x2 and zero-total cases that
  show `not available`.
- **Layout tests:** `backend/tests/unit/test_contingency_graph_layout.py` covers the
  bottom legend band, the annotation band below the title, stacked chi-square
  and Fisher exact annotations with extra top margin, top-margin growth for
  each wrapped title line (with and without annotations), font-size scaling of
  title line width, padding, and margins, and annotation wrapping and
  line-count stacking at a large font. It also covers title line escaping, long
  title words, unchanged titles within the line limit, and bottom-margin growth
  for a wide legend with long column titles.
- **Rendered layout tests:** Shared rendered-image helpers live in
  `backend/tests/unit/rendered_layout.py` and are reused by the column and XY
  rendered tests. `backend/tests/unit/test_contingency_graph_rendering.py`
  adds rendered-image checks at 36 px: one for the long title, wrapped
  annotations, bottom row labels, x-axis title, legend, y-axis title, y-axis
  tick labels, and bar value labels, one for a wide 8-row legend with long
  column titles, one for a long wrapped row label, and one through
  `render_graph_export` at 10 by 9 inches and 144 dpi (1440 by 1296 px). The
  checks verify separate text lines, side-by-side gaps within a row, no
  clipping at the image or plot edges, and no overlap with the plot or with
  each other. `backend/tests/unit/test_graph_layout_matrix.py` also checks
  Contingency browser screenshots and exported PNGs at 15, 16, and 48 px.
- **Unit tests:** `backend/tests/unit/test_contingency_graph.py` covers defaults,
  trace/layout contract, strict JSON, table sizes (1 row, 3 by 3, wide, blank
  cells), zero rows, all-zero counts, grouped/stacked/percent bar types, vertical
  and horizontal orientations (grouped, stacked, percent, axis titles, hover,
  and empty table), row and column percent bases, percent default and custom
  y-axis titles (including
  after a params dump and reload), the fixed percent y-axis range and ticks
  (grouped and stacked stay automatic), label font colors on light and dark bar
  colors and backgrounds, zero-total rows and columns, hover expected counts
  and Pearson residuals (count and percent bars, zero-total tables), the
  chi-square annotation (uncorrected, Yates-corrected, Yates label ignored on
  non-2x2 tables, horizontal percent, one-row, zero-total, and empty tables),
  the Fisher exact annotation (2x2, both annotations stacked on
  horizontal percent bars, non-2x2, zero-total, one-row, and empty tables),
  row label wrapping (both axes, long words, line escaping, and hover text),
  title wrapping and top-margin growth (including font-size scaling), series
  color repetition (including the note for more than 50 count columns with and
  without a color list),
  show-labels off, style application, HTML escaping, wrong table kind, and
  params validation.
- **API tests:** `backend/tests/api/test_contingency_graphs.py` covers
  defaults/echo, explicit params/style/graph types, horizontal grouped and
  percent bars, chi-square annotation and unavailable case, Fisher exact
  annotation and unavailable case, both annotations stacked, saved Yates on a
  non-2x2 table staying uncorrected, recomputation after cell edits, percent
  default title after a
  settings save/load, percent value-axis range and ticks, label font colors,
  color reconciliation
  after count columns are added or removed, the note for more than 50 count
  columns, legend trace order, validation and wrong-kind 422s, 404s, export
  contract and filename,
  exact displayed-figure export parity, settings roundtrip/isolation from export
  defaults, validation, clearing (including repeated clears and reading defaults
  after a clear), and multi-user owner scoping.
- **Not validated:** visual Plotly.js rendering/layout is not screenshot-tested
  here.

### Known limitations and conventions

- Bars have no error bars.
- Percent bars use row or column totals selected by `percent_base`; no other
  percent base is offered.
- The style accepts at most 50 series colors. A table with more than 50 count
  columns still plots all columns, adds a note, and repeats colors after the
  first 50 when a color list is set.
- Counts are parsed as whole numbers; very large counts may lose precision in
  downstream floating-point plotting.
