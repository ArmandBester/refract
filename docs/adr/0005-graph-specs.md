# ADR 0005: Graph specs and backend-built Plotly figures

- **Status:** Accepted
- **Date:** 2026-12-29 (updated for the N-way ANOVA adjusted-means graph; earlier update 2026-12-27 for ROC and Bland-Altman graphs and 2026-12-25 for executor-backed graph analyses)

## Context

AGENTS.md requires Plotly figures to be built in Python from a graph spec and rendered
in the browser by Plotly.js, with the frontend acting only as a thin rendering layer.
The analysis API convention (ADR 0004) already gives the frontend owner-scoped,
explicit-params endpoints that recompute from saved table snapshots. Graphs need the
same convention without moving summaries, quartiles, whiskers, or densities into
TypeScript or into browser-side Plotly trace calculations. Phase 1 needs Column, XY,
and Grouped table graphs.

## Decision

- **Graph specs:** each graph family has an explicit Pydantic params model, echoed in
  every response. Defaults are not hidden: they appear in `result.params`.
  - `ColumnGraphParams` for Column tables (`graph_type` in `dot`, `bar`, `box`,
    `violin`, `qq`, `histogram`; `bar_statistic`, `error_bar`, `confidence_level`,
    `frequency_bins`, `show_labels`, and a nested explicit `GraphStyle`). QQ and
    histogram figures reuse the descriptive QQ points and frequency bins computed in
    Python.
  - `XyGraphParams` for XY tables (`graph_type` in `scatter`, `line`, `regression`,
    `nonlinear`; explicit `confidence_level` for bands, nonlinear fit options
    including explicit `interpolation_y` target Y lists and `weight_by` weighting
    choices, and nested `XyGraphStyle`,
    which adds explicit `line_width`, `series_styles` (ordered per-series colors and
    point shapes with repetition for extra series), and uses `"X"`/`"Y"` axis-title
    defaults).
  - `GroupedGraphParams` for Grouped tables (`graph_type = "bar"`, `bar_statistic`,
    `error_bar`, `confidence_level`, `show_labels`; nested `GroupedGraphStyle` with
    `"Groups"`/`"Value"` axis-title defaults).
  - `VolcanoGraphParams` for Column and Grouped tables (`analysis` = nested
    `MultipleTParams`, `effect_metric`, `p_value_type`, `alpha`, `effect_threshold`,
    `show_labels`, and nested `VolcanoGraphStyle` adding `down_color` and
    `non_significant_color`). Volcano significance uses the graph's explicit `alpha`
    and the effect threshold draws reference lines only; p = 0 is plotted at the
    finite `-log10` floor of 300 with a note.
  - `SurvivalGraphParams` for Survival tables (nested `SurvivalGraphStyle` with
    `Time`/    `Survival probability` axis-title defaults, explicit `line_width`,
    `censor_tick_size`, `series_colors` that repeat for extra groups,
    `show_confidence_bands`, `show_at_risk_table`, `show_median_annotations`, and
    `show_log_rank_annotation`). The graph plots one explicit step curve per group
    from the validated survival analysis, short vertical censor ticks at
    `(time, S(time))` for points with censored subjects, optional confidence bands
    from the Kaplan-Meier confidence limits, an optional at-risk table, and
    optional text annotations for each group's median survival time and the
    log-rank test. The y axis is fixed from 0 to 1.02.
  - `PieGraphParams` for Parts-of-whole tables (`graph_type` in `pie`, `donut`;
    `hole` in (0, 1) used only for donuts; `show_labels`; `show_legend`; and
    nested `PieGraphStyle` with a default 10-color `series_colors` palette of up
    to 50 hex colors that repeats for extra slices). The graph plots one pie
    trace from the validated parts-of-whole analysis in slice order.
  - `RocGraphParams` for Column and Grouped tables (`analysis` = nested
    `RocParams`, `show_diagonal`, `show_auc_annotation`, and nested
    `RocGraphStyle` with `1 - specificity`/`Sensitivity` axis-title defaults and
    `line_width`). The graph plots one line trace of `1 - specificity` against
    `sensitivity` from the validated ROC analysis, an optional dashed chance
    line, and an optional AUC annotation; axes are fixed to `[0, 1.02]`.
  - `BlandAltmanGraphParams` for XY tables with exactly one X and one Y column
    (`analysis` = nested `BlandAltmanParams`, `show_bias_line`, `show_loa_lines`,
    `show_zero_line`, `show_annotations`, `show_proportional_bias_annotation`, and
    nested `BlandAltmanGraphStyle` with
    `Mean of measurements`/`Difference (Y - X)` axis-title defaults and
    `line_width`). The graph plots pair means against differences `Y - X` from the
    validated Bland-Altman analysis, horizontal zero, bias, and limit-of-agreement
    lines, and an optional bias/LoA and proportional bias annotation.
  - `NWayAnovaMeansGraphParams` for Multiple variables tables (`analysis` = nested
    `NWayAnovaMeansParams` with exactly one margin, `show_comparison_brackets`,
    `only_significant_brackets`, explicit `alpha`, and nested
    `NWayAnovaMeansGraphStyle` with `Levels`/`Adjusted mean` axis-title defaults).
    The graph plots adjusted means with plain confidence intervals from the validated
    means analysis and optional Holm comparison brackets from the validated
    comparisons analysis for the plotted margin.
  - `BubbleGraphParams` for Multiple variables tables (`x_column`, `y_column`,
    optional `size_column`, optional `color_column`, `show_size_legend`,
    `size_legend_position`, and nested
    `BubbleGraphStyle` with `X`/`Y` axis-title defaults). The graph plots one marker
    trace with position from X/Y, size scaled by square root, and color from a
    continuous or categorical color column. When a size column is selected, an
    optional inset size legend shows reference bubbles for the plotted size range.
  - `ContingencyGraphParams` for Contingency tables (`graph_type` in `grouped`,
    `stacked`, `percent`; `percent_base` in `row`, `column`; `show_labels`;
    `show_expected_residuals`; and
    nested `ContingencyGraphStyle` with
    `"Rows"`/`"Count"` axis-title defaults and an optional `series_colors` list
    of at most 50 hex colors that repeats for extra count columns; an empty list
    uses `style.color`). The graph plots table counts as vertical bars (rows on
    x, one series per count column): raw counts for grouped/stacked bars and
    percentages for `percent`, computed in Python and returned in the echoed
    figure as `100 * count / row_total` or `100 * count / column_total`
    according to `percent_base`. Zero-total rows or columns plot zero
    percentages with a note. It runs no statistical test.
- **Endpoint convention:** `POST /api/tables/{table_id}/graphs/<graph_key>`, with keys
  `column`, `xy`, `grouped`, `volcano`, `contingency`, `survival`, `pie`, `roc`,
  `bland-altman`, `n-way-anova-means`, and `bubble`. The optional JSON body follows ADR 0004. Missing or
  unowned tables return 404; invalid params return 422; a table whose kind does not
  match the route returns 422 with a plain-language detail. Graph results are rebuilt
  from the current saved table on demand; their underlying analysis results use the
  analysis process pool and cache (ADR 0010). Applied per-table settings are persisted
  separately via `/graphs/<graph_key>/settings` (ADR 0007).
- **Pure graph functions:** `compute_column_graph`, `compute_xy_graph`,
  `compute_grouped_graph`,   `compute_volcano_graph`, `compute_contingency_graph`,
  `compute_survival_graph`, `compute_pie_graph`, `compute_roc_graph`,
  `compute_bland_altman_graph`, `compute_n_way_anova_means_graph`, and
  `compute_bubble_graph` compute
  everything in Python,
  build the figure, and return the echoed params, figure JSON, per-family metadata
  (column, XY series, grouped availability/counts/notes, or volcano points/groups),
  and table-level notes. Column, Grouped, and Volcano builders take precomputed
  analysis results: the service runs descriptive, post-hoc, and multiple-t-test
  analyses through `AnalysisExecutor`, validates the worker result, and passes it to
  the pure builder. XY regression and nonlinear fitting stay in the graph builder.
  The contingency count graph parses counts with the shared contingency parser and
  does not call `AnalysisExecutor`. The survival graph runs the survival analysis,
  the pie graph runs the parts-of-whole analysis, and the ROC graph runs the ROC
  analysis.
  through `AnalysisExecutor` and builds step curves and censor mark traces from the
  validated result. The Bland-Altman graph runs the Bland-Altman analysis through
  `AnalysisExecutor` and builds the marker trace, lines, and annotation from the
  validated result.
- **No client-side statistics:** Column summaries, error bars, quartiles, Tukey
  whiskers, outlier markers, violin density, QQ points/reference lines, and histogram
  bins are computed in Python before the figure is serialized. Box and violin traces
  are emitted as explicit backend-built shapes/traces rather than relying on
  Plotly.js box/violin stat transforms.
- **XY conventions:** XY tables must have exactly one `role = "x"` column and at least
  one `role = "y"` column; each Y column is a series paired row-by-row with the shared
  X column. Points preserve table row order and are never sorted by X. Rows with
  missing or non-numeric/non-finite X or Y are skipped with notes; line graphs break at
  internal skipped rows using `null` coordinates and trim leading/trailing gaps.
  Regression graphs require exactly one Y column and draw the fitted line, confidence
  and prediction bands, and a residual plot in two stacked subplots; bands reuse the
  validated simple-regression band computation in Python and are golden-tested against
  base R `predict`.
- **Grouped conventions:** columns sharing a non-blank `group` header are pooled
  replicates of one bar category; ungrouped columns are their own categories titled by
  column title. Group order follows first appearance in column order. Pooled bar
  statistics reuse the validated descriptive analysis through one executor call per
  pooled group, so mean/median, SD/SEM/CI, and labels match the documented
  descriptive definitions.
- **Post-hoc interval graphs:** Column and Grouped `effect-size` graphs reuse a
  `bracket_source` mean-comparison post-hoc result and plot Hedges' g with
  noncentral-t confidence intervals. Dunn and Nemenyi sources are rejected because
  they have rank-based comparisons without Hedges' g. Column and Grouped
  `rank-interval` graphs accept `dunn-posthoc` (and `nemenyi` on Grouped) and plot
  mean rank differences with pointwise or simultaneous confidence intervals.
  Mean-comparison sources are rejected for `rank-interval`. Returned figure axis
  titles are fixed to `Hedges' g` or `Mean rank difference` and `Comparison`. Both
  graph types return an empty `brackets` list.
- **Significance brackets:** Column and Grouped graph params accept explicit manual
  `significance_brackets` or a `bracket_source` discriminated by post-hoc analysis
  key. A source runs the validated post-hoc analysis through `AnalysisExecutor` and
  returns brackets and stars in `result.brackets`; manual and source brackets cannot
  be combined. QQ and histogram graphs reject brackets. The frontend sends explicit
  source params and never computes stars or filters p-values.
- **Figure JSON safety:** figures use `plotly.graph_objects` and
  `plotly.io.to_json(validate=True)` in Python via shared `common.serialize_figure`,
  parsed back to strict JSON with no `NaN`/`Infinity`. Layout comes from explicit style
  models; the wire layout carries `template: {}` instead of Plotly's large default
  template. User-supplied titles, axis labels, column titles, and hover text are
  HTML-escaped.
- **Frontend:** `GraphPanel.tsx` (Column), `XyGraphPanel.tsx` (XY), and
  `GroupedGraphPanel.tsx` (Grouped), `ContingencyGraphPanel.tsx` (Contingency),
  `SurvivalGraphPanel.tsx` (Survival), `PieGraphPanel.tsx` (Parts of whole),
  `RocGraphPanel.tsx` (ROC), `BlandAltmanGraphPanel.tsx` (Bland-Altman),
  `NAwayAnovaMeansGraphPanel.tsx` (N-way adjusted means),
  `BubbleGraphPanel.tsx` (Bubble), and
  `VolcanoPanel.tsx` (Volcano) send explicit graph options through TanStack Query
  on each save revision and form submit; `PlotlyChart.tsx` renders the figure with
  Plotly.js using `responsive: true` and `displaylogo: false`, purging the plot on
  unmount. `TablePage.tsx` renders the matching panel for each table kind. Core graph
  controls and a shared style inspector (`GraphStyleControls.tsx`, using draft/parsing
  helpers in `graphDefaults.ts`) are exposed for colors, background, fonts, client-side
  validation, title/axis titles, point shape/size where markers are used, XY line
  width, and per-series XY color/shape controls for multi-series graphs. **Update graph** applies and persists the explicit params for that table
  (ADR 0007); saved panel settings load on mount. Per-table export defaults are stored
  separately (ADR 0006).
- **Dependencies:** Python `plotly` (MIT, plus `narwhals`, MIT), `kaleido` and its
  MIT-licensed Chromium control dependencies, and browser `plotly.js-dist-min` (MIT);
  all are recorded in `docs/licenses.md`. The Docker runtime includes Chromium and
  fonts for static export rendering.

## Consequences

- Graph computation follows the same ownership, validation, and recomputation pattern
  as analyses, and later persistence/caching can reuse the pure functions.
- Column, XY, and Grouped graph families now share explicit style/layout helpers in
  `app/graphs/common.py`; adding further graph families (for example survival or pie)
  extends the graph-spec models and routes without moving computation to the frontend.
- PNG/SVG/PDF export (Kaleido) with explicit size/DPI and per-table saved export
  defaults is implemented per ADR 0006 and `docs/graphs/export.md`; per-table graph
  settings persistence is implemented per ADR 0007.
- The full `plotly.js-dist-min` bundle is large; the browser payload can be reduced or
  code-split in a later polish slice without changing the figure contract.
