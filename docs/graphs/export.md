# Graph exports

Refract exports the displayed backend-built Plotly figure as **PNG**, **SVG**, or
**PDF** through Plotly's Python static renderer (Kaleido + headless Chromium). The
exported file is produced from the same `FigurePayload` that the browser renders; the
frontend only collects explicit export options and downloads the returned bytes.

- Code: `backend/app/graphs/export.py` (static rendering, filename sanitization,
  error wrapping), `GraphExportParams` and request/response models in
  `backend/app/graphs/models.py`, service wrappers and per-table defaults in
  `backend/app/services/graphs.py`, routes in `backend/app/api/graphs.py`. Migration
  `0003_graph_export_defaults.py` adds the nullable per-table defaults JSON column.
  Frontend controls are in `frontend/src/tables/GraphExportControls.tsx`, with client
  calls in `frontend/src/api/client.ts`. See ADR 0006.

## Export options

All options are explicit Pydantic fields, validated by the API and echoed in the
`X-Refract-Export-Params` response header (compact JSON):

| Parameter | Default | Constraints | Meaning |
| --- | --- | --- | --- |
| `format` | `"png"` | `"png"`, `"svg"`, `"pdf"` | Output file format |
| `width_inches` | `8.0` | `1 <= x <= 50` | Physical/logical canvas width in inches |
| `height_inches` | `5.0` | `1 <= x <= 50` | Physical/logical canvas height in inches |
| `dpi` | `300` | whole number, `72 <= x <= 600` | PNG raster resolution |

Size limits use `width_inches * dpi` and `height_inches * dpi`: neither side may
exceed **16,000 pixels**, and the total may not exceed **40,000,000 pixels**. These
bounds are checked in the API model and mirrored by the frontend controls before
submission.

### Size and DPI mapping

Plotly's logical canvas is 96 DPI:

- logical width = `round(width_inches * 96)` px, logical height =
  `round(height_inches * 96)` px;
- **PNG:** rendered with `scale = dpi / 96`, so output pixels correspond to
  approximately `width_inches * dpi` by `height_inches * dpi`. Because Plotly uses a
  rounded logical canvas, very small 1-pixel rounding differences are possible for
  fractional sizes (the default `8 x 5 in` at 300 DPI is exactly `2400 x 1500` px);
- **SVG:** vector output at the logical physical size. The root width/height attributes
  use logical pixels at 96 px/in and `viewBox` uses the same logical coordinate space;
  `dpi` does not change the vector physical size;
- **PDF:** vector output at the selected physical size in PDF points (72 pt/in), so
  `8 x 5 in` produces a `576 x 360 pt` MediaBox; `dpi` does not change the vector
  physical size.

## API

Each graph family has an export route that takes the existing graph params plus export
params:

- `POST /api/tables/{table_id}/graphs/column/export`
- `POST /api/tables/{table_id}/graphs/xy/export`
- `POST /api/tables/{table_id}/graphs/grouped/export`
- `POST /api/tables/{table_id}/graphs/volcano/export`
- `POST /api/tables/{table_id}/graphs/contingency/export`
- `POST /api/tables/{table_id}/graphs/bubble/export`
- `POST /api/tables/{table_id}/graphs/bubble/influence/export`
- `POST /api/tables/{table_id}/graphs/n-way-anova-means/export`

Request body (all members optional; defaults are resolved and echoed):

```json
{
  "graph": { "...": "existing ColumnGraphParams, XyGraphParams, GroupedGraphParams, VolcanoGraphParams, ContingencyGraphParams, or NWayAnovaMeansGraphParams" },
  "export": {
    "format": "png",
    "width_inches": 8.0,
    "height_inches": 5.0,
    "dpi": 300
  }
}
```

Responses:

- success: binary file bytes with `Content-Type` `image/png`, `image/svg+xml`, or
  `application/pdf`; `Content-Disposition: attachment; filename="<name>.<format>"`;
  `X-Refract-Export-Params: {...}`; and `Cache-Control: no-store`;
- missing or unowned table: `404`;
- invalid graph/export params or a table kind that does not match the route: `422`;
- analysis timeout for Column, Grouped, or Volcano graphs: `504`;
- analysis memory or worker failure for Column, Grouped, or Volcano graphs: `503`;
- renderer failure (for example Chromium unavailable): `503` with
  `"The graph could not be rendered for export."`.

The service rebuilds the figure and passes the returned `FigurePayload` directly to
the renderer, so export styling, statistics, row ordering, notes, and availability
rules match on-screen graphs. Column, Grouped, Volcano, and N-way adjusted-mean
exports run their analyses through the same executor and cache as the graph
endpoints; XY exports keep the direct XY fitting path and Contingency exports parse
counts directly with no analysis worker.
Graph edits are applied on submit (**Update graph**); the frontend
exports the currently displayed graph params, so unsaved form edits must be applied
first.

### Filenames

The filename stem is `<sanitized table name>-<column|xy|grouped|volcano|contingency|bubble|bubble-trend-influence|n-way-anova-means>`, with the selected
extension. Sanitization NFKD-normalizes to ASCII, replaces non-`[A-Za-z0-9._-]` runs
with `-`, trims leading/trailing `-._`, limits the stem to 80 characters, and falls
back to `graph` if nothing remains (for example `Dose/response: trial #2` becomes
`Dose-response-trial-2-column.png`). Header injection via table names is prevented by
the sanitization.

## Analysis figures and diagnostic tables

Analysis result views can export their backend-built figures through the same
Kaleido renderer and export options:

- `POST /api/exports/figure` body:
  `{ "figure": FigurePayload, "export": GraphExportParams, "filename_stem": "..." }`.
  It returns PNG, SVG, or PDF with the same media types, filename sanitization,
  `Cache-Control: no-store`, and `X-Refract-Export-Params` echo as graph exports.
  The frontend sends the exact `FigurePayload` already displayed by `PlotlyChart`, so
  the exported figure matches the screen. The route requires authentication and does
  not read or save per-table graph export defaults; analysis figure controls use the
  built-in defaults (`8 x 5 in`, 300 DPI) each time.
- `POST /api/exports/table` body:
  `{ "filename_stem": "...", "columns": ["..."], "rows": [[...]] }`.
  It returns UTF-8 CSV with `text/csv; charset=utf-8`, `Content-Disposition`, and
  `Cache-Control: no-store`. CSV uses RFC 4180 quoting and CRLF line endings, writes
  null cells as empty strings, preserves numeric values as text, writes booleans as
  `true`/`false`, and prefixes text cells that start with a spreadsheet formula
  character (`=`, `+`, `-`, `@`, tab, or carriage return) with a single quote. Limits
  are 100 columns, 10,000 rows, 200 characters per header, and 10,000 characters per
  cell; row widths must match the column count and numeric cells must be finite.

The shared models and CSV renderer live in `backend/app/services/exports.py`; routes
are in `backend/app/api/exports.py`. The frontend shares export draft parsing and
validation in `frontend/src/tables/exportParams.ts`, used by `GraphExportControls`
and `AnalysisFigureExportControls`. `AnalysisFigureExportControls` appears under
analysis figures in the simple linear regression, multiple linear regression,
nonlinear regression, nonlinear model comparison, global nonlinear model comparison,
and repeated-measures mixed-model result views. `AnalysisTableExportButton` exports
the diagnostic tables in those views (simple linear influence, multiple linear
residuals and influence per Y column, nonlinear residuals, and mixed-model residuals
and influence). Coefficient and parameter tables are not exported in this slice.

## Saved export defaults

Export defaults are stored per **table** (one table maps to one graph family; graph
results are not persisted, though graph core/style settings have their own table slot
per ADR 0007), in the nullable `tables.graph_export_defaults` JSON column:

- `GET /api/tables/{table_id}/graphs/export-defaults` returns
  `{ "table_id": ..., "params": GraphExportParams, "saved": bool }`. Without saved
  defaults it resolves the built-in defaults above with `saved: false`.
- `PUT /api/tables/{table_id}/graphs/export-defaults` body is an explicit
  `GraphExportParams`; validates and saves it, returning `saved: true`.
- `DELETE /api/tables/{table_id}/graphs/export-defaults` clears saved defaults and
  returns the built-in defaults with `saved: false`.

All three routes are owner-scoped (404 for missing/unowned tables), and saved defaults
are removed with the table. Saving defaults never changes graph params or table cells.

## Frontend

`GraphExportControls.tsx` is shared by Column, XY, Grouped, Volcano, Contingency, and N-way adjusted-mean panels and appears below
the rendered figure:

- format, width, height, and DPI inputs with client-side validation mirroring the
  backend bounds and pixel budget;
- **Export graph** downloads the file using an object URL and the filename from
  `Content-Disposition`;
- **Save as defaults** persists the current form values for that table;
- **Reset to defaults** clears custom defaults and restores the built-in values;
- loading, busy, success, and plain-language error states.

Saved export defaults load per table and survive reloads; the unstored export draft is
local to the panel. Export defaults are independent of persisted graph core/style
settings (`/graphs/<family>/settings`, ADR 0007).

## Runtime requirements

Kaleido 1.x requires a Chrome/Chromium executable and basic fonts:

- The Docker runtime image installs Debian `chromium` and `fonts-liberation` so
  `docker compose up` supports exports without host setup. Chromium is launched with
  the non-root `refract` container user and disables its sandbox by default in
  Choreographer.
- Backend CI verifies `google-chrome --version` before pytest, since GitHub's
  `ubuntu-latest` runner provides Chrome.
- Local development needs Chrome or Chromium installed and discoverable on `PATH` (or
  in a standard location) for export API tests and local exports.

## Validation

- **Unit tests:** `backend/tests/unit/test_graph_export.py` covers export defaults and
  bounds, pixel-budget validation, PNG magic bytes and dimensions, SVG/PDF signatures
  and physical size, capture of the exact figure passed to Plotly (data preserved), PNG
  size/DPI kwargs, filename sanitization, and renderer failure wrapping.
  `backend/tests/unit/test_analysis_exports.py` covers CSV quoting, null/bool/numeric
  formatting, formula-safe text, filename sanitization, and table validation limits.
- **API tests:** `backend/tests/api/test_graph_exports.py`   covers successful PNG/SVG/PDF exports for the graph families, content types, filenames, echoed headers,
  style and cell-edit reflection, 422 validation and wrong-kind rejection, 404 owner
  scoping, 503 renderer failure, export-defaults GET/PUT/DELETE roundtrips and
  validation, and cleanup with the table. `backend/tests/api/test_analysis_exports.py`
  covers analysis figure formats and echoed params, CSV responses, validation, 503
  renderer failure, and multi-user authentication. `backend/tests/api/test_phase1_acceptance.py`
  verifies that Column (bar/QQ/histogram), XY (line), and Grouped (bar) export routes
  pass the exact `FigurePayload`, resolved graph params, and filename stem matching the
  on-screen graph response.
- **Performance acceptance:** `backend/tests/api/test_phase1_acceptance.py` verifies a
  1,000-row cell edit followed by descriptive, one-sample, ROUT, and Column graph
  recomputation stays under the 1-second budget, along with 1,000-row XY and Grouped
  edit-to-graph updates.
- **Compose smoke:** the CI smoke test creates a Column table, exports a 4×3 in PNG at
  150 DPI, checks response headers, PNG magic bytes, and `600 x 450` dimensions in the
  runtime container.
- **Not validated:** pixel-for-pixel comparison between browser Plotly.js and
  Kaleido/Chromium rendering is not automated in this environment. Both paths consume
  the same backend-built figure payload; tests verify file structure, dimensions, and
  figure preservation.

## Combined layout export

- Backend: `POST /api/layouts/{layout_id}/export` composes every panel of a saved
  layout into one Plotly figure using `plotly.subplots.make_subplots`. Each panel's
  saved settings are mapped to its graph-table builder; pie panels use a domain
  subplot type. The combined figure is exported through the same Kaleido path as
  single graphs, so on-screen and exported output match.
- Frontend: the project layouts panel has an **Export** button that downloads the
  combined image.
- Tests: `backend/tests/api/test_layouts.py` covers single-panel, multi-panel grid,
  spanning, and every non-column graph family.
