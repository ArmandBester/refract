# ADR 0002: Spreadsheet grid library

- **Status:** Accepted
- **Date:** 2026-12-20

## Context

Refract needs a spreadsheet-style data-entry grid with:

- paste of rectangular ranges copied from Excel/Calc/Google Sheets (TSV/CSV);
- keyboard navigation, range selection, and undo/redo;
- virtualization for tables up to thousands of columns and rows;
- editable column headers and grouped headers (replicate sub-columns);
- a permissive, AGPL-3.0-compatible license with no paid tier required for core use.

Three candidates were evaluated in the Phase 0 spike (`spikes/grid/`):

1. **Glide Data Grid 6.0.3** — MIT, canvas-rendered, React.
2. **react-datasheet-grid 4.11.6** — MIT, DOM-rendered, React.
3. **AG Grid Community** — MIT core, but range selection, range clipboard
   (copy/paste with headers), fill handle, and related spreadsheet features are
   Enterprise/commercial features. They cannot be relied on under the open-source
   AGPL-3.0 requirement, so AG Grid was ruled out without building a prototype.

The spike benchmark loaded a sparse 2,000-column × 1,000-row table (2,000,000 cells)
in headless Chrome and scripted interaction checks (click-to-focus, arrow-key
navigation, 2×2 TSV paste at `(0,0)`, toolbar and keyboard undo/redo, header edit,
grouped headers). Results (`scripts/bench.mjs`):

| Check | Glide Data Grid 6.0.3 | react-datasheet-grid 4.11.6 |
| --- | --- | --- |
| License | MIT | MIT |
| Ready time | 50 ms | 75 ms |
| JS heap | 3.8 MB | 5.8 MB |
| Horizontal scroll to col 2000 | 31 ms | 29 ms |
| Virtualization | Canvas; 209 cells in viewport, no per-cell DOM | 336 `.dsg-cell` DOM nodes rendered |
| TSV paste of 2×2 range | Works via `onPaste` | Works via `onChange` |
| Arrow-key navigation | Works | Works |
| Undo/redo | Not built in; app-level history required (verified) | Not built in; app-level history required (verified) |
| Editable headers | App-level header UI (verified) | App-level header UI (verified) |
| Grouped headers (replicates) | Native `group` columns and `onGroupHeaderRenamed` | Not supported |
| Sparse data access | `getCellContent` callback, no full matrix | Row-object array, `null` for sparse rows |

Notes from the spike:

- Glide requires an overlay portal (`<div id="portal"></div>`) in the document and
  focuses an inline editor when an already-selected cell is clicked; a click on a
  different cell focuses the canvas for keyboard/paste handling.
- Neither library provides inline header editing or undo/redo natively; both need
  an application-level history stack and header editing UI, which is expected.
- Glide's canvas renderer and `getCellContent` callback fit the backend-driven table
  model (rows fetched as sparse cell values rather than materializing a full
  matrix in the browser).
- Both are MIT-licensed and AGPL-3.0-compatible. Glide's transitive spike
  dependencies (`lodash`, `marked`, `react-responsive-carousel`) are MIT and are
  not part of the frontend bundle unless imported.

## Decision

Adopt **Glide Data Grid** (`@glideapps/glide-data-grid`) for the data grid.

Reasons:

- Native grouped headers directly support the replicate sub-column representation
  used by Column and Grouped tables.
- Canvas virtualization keeps DOM node count and memory low for wide/large tables
  and scales with sparse backend data access.
- MIT license, active project, and a React API that supports custom cell renderers
  (needed later for calculated columns and validation states).
- AG Grid Community was ruled out because its range clipboard/selection features are
  commercial and would block a fully open-source workflow.

Accepted costs:

- We own clipboard copy/paste serialization, header editing, keyboard shortcuts for
  undo/redo, and selection-to-range logic in application code.
- Canvas rendering means accessibility and text selection need deliberate handling;
  we will provide keyboard navigation and an accessible fallback for editing.
- The overlay editor requires a portal element in the app shell.

## Consequences

- `frontend/` will depend on `@glideapps/glide-data-grid` (MIT); add it to
  `docs/licenses.md` when integrated.
- The spike in `spikes/grid/` is kept as a reproducible evaluation harness and is
  not part of the production build.
- Phase 1 table UI work includes a small grid adapter layer: cell values are loaded
  through a callback, edits are batched as cell mutations, and undo/redo is managed
  by an application history stack rather than the grid library.
