# ADR 0005: Graph specs and backend-built Plotly figures

- **Status:** Accepted
- **Date:** 2026-12-20

## Context

AGENTS.md requires Plotly figures to be built in Python from a graph spec and rendered
in the browser by Plotly.js, with the frontend acting only as a thin rendering layer.
The analysis API convention (ADR 0004) already gives the frontend owner-scoped,
explicit-params endpoints that recompute from saved table snapshots. Graphs need the
same convention without moving summaries, quartiles, whiskers, or densities into
TypeScript or into browser-side Plotly trace calculations.

## Decision

- **Graph specs:** each graph family has an explicit Pydantic params model. The first
  family is `ColumnGraphParams` for Column tables (`graph_type` in `dot`, `bar`, `box`,
  `violin`; `bar_statistic`, `error_bar`, `confidence_level`, `show_labels`, and a
  nested explicit `style`). The params model is validated by FastAPI and echoed in
  every response. Defaults are not hidden: they appear in `result.params`.
- **Endpoint convention:** `POST /api/tables/{table_id}/graphs/<graph_key>`, beginning
  with `column`. The optional JSON body follows ADR 0004. Missing or unowned tables
  return 404; invalid params return 422; non-Column tables return 422 with a
  plain-language detail. No graph persistence or caching exists yet; each request reads
  the current saved table.
- **Pure graph functions:** `compute_column_graph` takes a table snapshot and params,
  calls the validated descriptive-statistics implementation, builds the figure, and
  returns `ColumnGraphResult`: `table_id`, `table_name`, `kind`, echoed `params`,
  `figure` (`data` and `layout` Plotly JSON), per-column availability/notes, and
  table-level notes.
- **No client-side statistics:** summaries, error bars, quartiles, Tukey whiskers,
  outlier markers, and violin density are computed in Python before the figure is
  serialized. Box and violin traces are emitted as explicit backend-built shapes/traces
  rather than relying on Plotly.js box/violin stat transforms. The browser only calls
  `Plotly.react` with the returned `data` and `layout`.
- **Figure JSON safety:** figures use `plotly.graph_objects` and
  `plotly.io.to_json(validate=True)` in Python, parsed back to strict JSON with no
  `NaN`/`Infinity`. Layout comes from the explicit style model (including empty Plotly
  `template: {}`); user-supplied titles/axis labels are HTML-escaped.
- **Frontend:** `GraphPanel.tsx` sends explicit graph options through TanStack Query on
  each save revision and on form submit; `PlotlyChart.tsx` renders the figure with
  Plotly.js using `responsive: true` and `displaylogo: false`, purging the plot on
  unmount. Graph controls expose the core options; style fields exist in the API and
  are echoed, with a full style inspector deferred to a later slice.
- **Dependencies:** Python `plotly` (MIT, plus `narwhals`, MIT) and browser
  `plotly.js-dist-min` (MIT); both are recorded in `docs/licenses.md`.

## Consequences

- Graph computation follows the same ownership, validation, and recomputation pattern
  as analyses, and later persistence/caching can reuse the pure functions.
- Adding XY/Grouped graph families, a style inspector, and PNG/SVG/PDF export (Kaleido)
  extends the graph-spec models and routes without moving computation to the frontend.
- The full `plotly.js-dist-min` bundle is large; the browser payload can be reduced or
  code-split in a later polish slice without changing the figure contract.
