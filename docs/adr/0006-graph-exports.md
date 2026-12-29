# ADR 0006: Static graph exports with Kaleido and per-table export defaults

- **Status:** Accepted
- **Date:** 2026-12-21

## Context

Phase 1 graphs are built in Python as explicit Plotly figure payloads and rendered in
the browser with Plotly.js. Users need publication-ready files (PNG, SVG, PDF) that
match the on-screen graph. AGENTS.md requires exports to use the same backend-built
figure via Kaleido, with explicit size/DPI options and no frontend plotting or
statistics. Graph results are not persisted; each table maps to one graph family and
graphs are recomputed from the current table snapshot. Persisted graph core/style
settings are a separate per-table slot (ADR 0007).

Options considered for saved export defaults:

- **Per-table persisted defaults:** simple, matches one table → one graph family, no
  broader settings model or migration of user preferences.
- **Per-user global defaults:** more uniform across tables but adds a user-settings
  concept and conflates different graph families.
- **No persistence:** simplest, but users would re-enter size/DPI on every export.

For the HTTP contract, binary response bytes with params echoed in a response header
were chosen over a JSON/base64 wrapper so downloads are direct and large payloads are
not inflated.

## Decision

- **Renderer:** add `kaleido>=1.5.2` (MIT, with Choreographer) and call
  `plotly.io.to_image(..., validate=True)` on the exact `FigurePayload` returned by the
  existing graph compute functions. No figure styling or statistics are recomputed in
  the export layer. Reconstructing the Plotly figure from the wire payload keeps
  on-screen and exported graphs on one contract.
- **Options:** `GraphExportParams` has explicit `format` (`png`/`svg`/`pdf`),
  `width_inches` (1–50), `height_inches` (1–50), and `dpi` (whole number 72–600),
  defaults PNG / 8×5 in / 300 DPI. Validation also caps output at 16,000 pixels per side
  and 40,000,000 pixels total. All resolved values are echoed in the
  `X-Refract-Export-Params` response header.
- **Size/DPI mapping:** logical Plotly dimensions are `round(inches * 96)`. PNG applies
  `scale = dpi / 96` so raster dimensions approximate `inches * dpi`; SVG and PDF stay
  vector at the logical physical size (96 CSS px/in for SVG, 72 pt/in for PDF), so DPI
  affects PNG resolution only. This behavior is documented in `docs/graphs/export.md`.
- **Routes:** `POST /api/tables/{table_id}/graphs/<column|xy|grouped|volcano|contingency|survival|pie|roc|bland-altman|n-way-anova-means>/export` with body
  `{ "graph": <existing graph params>, "export": <GraphExportParams> }`. Responses are
  binary with correct media type, sanitized `attachment` filename, params header, and
  `Cache-Control: no-store`. Missing/unowned tables → 404; invalid graph/export params
  or wrong table kind → 422; renderer failure → 503.
- **Per-table defaults:** add nullable `tables.graph_export_defaults` JSON column
  (migration `0003_graph_export_defaults`) with owner-scoped
  `GET`/`PUT`/`DELETE /api/tables/{table_id}/graphs/export-defaults`. GET resolves
  built-in defaults with `saved: false` when none are stored. Saving defaults never
  mutates graph params or cells; defaults are removed with the table.
- **Frontend:** shared `GraphExportControls.tsx` in all graph panels (including Contingency, Volcano, ROC, Bland-Altman, and N-way adjusted means) validates options
  against the backend limits, downloads the exported binary from the currently
  displayed graph params, and provides **Save as defaults** and **Reset to defaults**.
  Export settings are separate from style/core form drafts.
- **Runtime:** Docker runtime image installs `chromium` and `fonts-liberation` so
  headless Chromium is available to Kaleido as the non-root `refract` user. Backend CI
  checks Chrome availability; the compose smoke test verifies a PNG export in the
  container. Kaleido and its dependencies are recorded in `docs/licenses.md`.

## Consequences

- Exports use the same backend figure contract as the browser and inherit all graph
  validation, notes, and recomputation behavior.
- The runtime image grows because it includes Chromium and fonts; local development and
  backend export tests also require Chrome/Chromium installed.
- Export defaults persist per table across reloads. Graph core/style settings are also
  persisted per table via ADR 0007, independently of export defaults; persisted
  analysis/graph results and caching remain future work.
- Pixel-for-pixel browser-vs-Kaleido screenshot comparison is not automated; tests
  validate file structure/signatures, dimensions, figure preservation, and API/UI
  contracts, including API-level checks that every graph family exports the exact
  displayed `FigurePayload`.
