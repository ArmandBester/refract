# N-way ANOVA adjusted-means graph

Adjusted-means graph for Multiple variables tables. The graph is built in Python
from the validated N-way ANOVA adjusted-means analysis, so point estimates and
confidence intervals match the analysis table. Optional comparison brackets reuse
the validated N-way ANOVA comparisons analysis.

## Parameters

`NWayAnovaMeansGraphParams`:

| Option | Default | Allowed | Meaning |
| --- | --- | --- | --- |
| `analysis` | response column 0, factor columns 1 and 2, margin `[[0]]`, 95% confidence, proportional weights | `NWayAnovaMeansParams` with exactly one margin | Adjusted-means options; `margins` must contain exactly one margin |
| `show_comparison_brackets` | `false` | boolean | Add pairwise comparison brackets for the plotted margin |
| `bracket_by` | `[]` | non-empty proper subset of the plotted margin's factor positions, in increasing order | Compare levels of the remaining margin factors within each level combination of these by-group factors (simple effects). Empty means all pairs across the margin |
| `only_significant_brackets` | `true` | boolean | Draw only comparisons with p below `alpha`; when false, draw all and label non-significant pairs `ns` |
| `alpha` | `0.05` | 0 < x < 1 | Significance level for bracket stars and filtering |
| `style` | `NWayAnovaMeansGraphStyle` defaults | | Shared graph style plus category and mean axis titles, point shape, and point size |

`NWayAnovaMeansGraphStyle` sets default axis titles `Levels` and `Adjusted mean`.
Every option is echoed in the result.

## Figure

- One marker trace plots the available adjusted means for the single margin, in
  analysis order. Each point has an asymmetric vertical error bar from the plain
  confidence interval: upper length `ci_upper - estimate` and lower length
  `estimate - ci_lower`. Marker color, shape, and size come from the style.
- Hover text shows the category label, adjusted mean, and the plain confidence
  interval.
- Categories join multiple factor levels with ` / ` in margin factor order (for
  example `a1 / b1`). Axis titles and tick labels are HTML-escaped.
- Non-estimable adjusted means are not plotted and add a note. If no means are
  plottable, the figure has no trace and adds a note.
- When `show_comparison_brackets` is true, the service runs a single comparison
  request with `adjustment = "holm"`. With `bracket_by = []`, the request margin is
  the plotted margin and `by = []`. With non-empty `bracket_by`, the request margin
  is the plotted margin without the `bracket_by` positions, and `by` is
  `bracket_by`; this returns simple-effect comparisons within each by-group level
  combination, with Holm adjustment within each by group. Compare the resulting
  p-values with the comparisons analysis for the same request. Brackets use
  Holm-adjusted p-values and labels from `stars_for_p_value` at `alpha`.
  Only significant comparisons are drawn when `only_significant_brackets` is true.
  Comparison indices are combined from margin and by level indices in plotted
  margin order, not by list position, so interaction margins, simple effects, and
  emmeans ordering stay aligned.
- A graph with `bracket_by` must plot a margin that contains the by-group factors
  and at least one compared factor. Brackets from a comparison request that does
  not match the plotted margin and `bracket_by` return HTTP 422 (`GraphInputError`).
- Unavailable comparisons, comparisons without a finite Holm-adjusted p-value, and
  comparisons involving unplotted means are skipped with notes. The graph does not
  fall back to raw p-values. More than 100 brackets returns HTTP 422; select only
  significant brackets, a smaller margin, or simple-effect by groups. Bracket
  shapes and annotations raise the y-axis range so labels stay visible.
- Result includes `response_title`, `factors`, `margin_source`, plotted
  `categories`, `brackets`, `notes`, and the echoed `params`.

## Endpoints

- `POST /api/tables/{table_id}/graphs/n-way-anova-means`
- `POST /api/tables/{table_id}/graphs/n-way-anova-means/export`
- `GET|PUT|DELETE /api/tables/{table_id}/graphs/n-way-anova-means/settings`

Only Multiple variables tables are accepted; other table kinds return 422. Missing
or unowned tables return 404. The graph and export run the means analysis through
the analysis executor and cache; bracket requests also run the comparisons
analysis through the executor and cache. Export uses filename stem
`<table name>-n-way-anova-means` and supports PNG, SVG, and PDF with the shared
size and DPI options.

Graph settings use `tables.graph_settings` (no migration) because Multiple
variables tables have no other graph family. Export defaults use the shared
`tables.graph_export_defaults` slot.

## Tests

- Unit: `tests/unit/test_n_way_anova_means_graph.py`
- Golden: `tests/golden/test_n_way_anova_means_golden.py` checks plotted values and
  error bars against the R `emmeans` adjusted-means fixture
- API: `tests/api/test_n_way_anova_means_graph.py`

## Known differences and limits

- A table needs at least one response column and two factor columns. With fewer
  than 3 columns, the graph panel starts blank and reset keeps it blank.
- One margin per graph. Use separate graph settings to plot another main effect or
  interaction.
- Brackets compare all unordered pairs of level combinations of the plotted margin,
  or simple effects within by-group factors that are part of the plotted margin.
  By groups cannot include factors outside the plotted margin, and at least one
  plotted margin factor must remain to compare.
- Bracket p-values and stars use Holm-adjusted p-values from the comparisons
  slice. Raw p-values are not offered as a graph option.
- Comparisons with unavailable adjusted means are skipped; they do not fail the
  graph request.
- At most 100 comparison brackets can be drawn in one graph. For simple effects,
  reduce the margin or use only significant brackets if the limit is reached.
