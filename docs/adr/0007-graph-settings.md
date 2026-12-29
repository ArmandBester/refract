# ADR 0007: Persisted per-table graph settings

- **Status:** Accepted
- **Date:** 2026-12-29 (updated for N-way adjusted-mean graph settings; earlier updates 2026-12-27 for ROC and Bland-Altman graph settings and 2026-12-22 for volcano graph settings)

## Context

Column, XY, and Grouped graph panels send explicit graph params and expose a style
inspector, but previously those core and style choices lived only in React component
state. Reloading or navigating away lost the selected graph type, error-bar options,
colors, fonts, titles, and point/line style. Export defaults are already persisted per
table (ADR 0006), and each table maps to one graph family, so graph settings can follow
the same per-table ownership and storage pattern without introducing a separate
project-level or user-level settings model.

Options considered:

- **Per-table settings:** one saved graph configuration per table, matching one table
  to one graph family and reusing owner-scoped table access.
- **Per-user global settings:** shared defaults across tables, but adds a settings
  entity and conflates Column, XY, and Grouped options.
- **Browser local storage:** avoids backend changes but does not follow the
  multi-user/remote-session model and is not visible across devices.

## Decision

- **Storage:** add nullable `tables.graph_settings` JSON column with migration
  `0004_graph_settings.py`. It stores the full resolved family params model (core
  options plus explicit `style`), and is removed with the table. Because Column and
  Grouped tables can also render volcano plots, volcano settings use a separate
  nullable `tables.volcano_graph_settings` JSON column added by migration
  `0005_volcano_graph_settings.py`, so saving volcano params never overwrites the
  primary Column/Grouped graph settings. ROC graphs also run on Column and
  Grouped tables, so ROC settings use a separate nullable
  `tables.roc_graph_settings` JSON column added by migration
  `0016_roc_graph_settings.py`, which never overwrites primary or volcano
  settings on the same table. Bland-Altman graphs also run on XY tables, so
  Bland-Altman settings use a separate nullable
  `tables.bland_altman_graph_settings` JSON column added by migration
  `0017_bland_altman_graph_settings.py`, which never overwrites primary XY or
  ROC settings. Contingency graph settings also use
  `tables.graph_settings` (no migration): Contingency, Parts-of-whole, and Multiple
  variables tables have no other graph family, so the slot cannot collide. Both
  columns are removed with the table.
- **Routes:** owner-scoped per-family settings endpoints:
  - `GET /api/tables/{table_id}/graphs/{column|xy|grouped|volcano|contingency|survival|pie|roc|bland-altman|n-way-anova-means}/settings`
  - `PUT /api/tables/{table_id}/graphs/{column|xy|grouped|volcano|contingency|survival|pie|roc|bland-altman|n-way-anova-means}/settings`
  - `DELETE /api/tables/{table_id}/graphs/{column|xy|grouped|volcano|contingency|survival|pie|roc|bland-altman|n-way-anova-means}/settings`
  - `GET` returns saved params with `saved: true`, or the family's built-in defaults
    with `saved: false` when none are stored (including when stored JSON fails
    validation).
  - `PUT` validates the explicit family params model (`ColumnGraphParams`,
    `XyGraphParams`, `GroupedGraphParams`, `VolcanoGraphParams`, or
    `ContingencyGraphParams`, `SurvivalGraphParams`, `PieGraphParams`,
    `RocGraphParams`, `BlandAltmanGraphParams`, or `NWayAnovaMeansGraphParams`),
    rejects a mismatched table
    kind or invalid params with 422,
    stores the JSON, and returns the echoed params with `saved: true`. Volcano and
    ROC settings accept only Column and Grouped tables; Bland-Altman settings
    accept only XY tables (compute and export also require exactly one X and one
    Y column); N-way adjusted-mean settings accept only Multiple variables tables;
    Contingency, Survival, and Pie settings accept only their own table kinds.
  - `DELETE` clears saved settings and returns built-in defaults with `saved: false`.
  - Missing or unowned tables return 404. Saving settings does not alter table cells
    or export defaults.
- **Frontend:** each graph panel loads its family settings on mount before rendering
  the controls and graph. On success, the applied graph params and core/style drafts
  initialize from the saved params; on load failure, built-in defaults are used with a
  plain-language error notice.
- **Persistence behavior:** **Update graph** validates the form, applies the new params
  to the displayed graph immediately, and automatically persists them via `PUT`; the
  React Query cache is updated with the response. Save failures are shown without
  hiding or reverting the updated graph. Table cell-edit revisions keep the loaded or
  applied settings. **Reset style** only resets the style draft; the defaults are
  persisted when the user next clicks **Update graph**.
- **Separation from exports and graph families:** export defaults
  (`graph_export_defaults`, ADR 0006) and graph settings (`graph_settings`,
  `volcano_graph_settings`, `roc_graph_settings`,
  `bland_altman_graph_settings`) are independent persistence slots;
  Column/Grouped, volcano, ROC, Bland-Altman, and N-way adjusted-mean settings on
  the same table do not overwrite one another. On Multiple variables tables the
  N-way adjusted-mean graph uses `graph_settings` because no other graph family
  uses that slot.

## Consequences

- Graph type, core options, and style choices survive reloads and navigation per table
  and per user without changing the pure graph compute contract.
- The frontend makes one `GET` settings request before rendering a graph panel and one
  `PUT` request on each **Update graph** submission; graph results themselves are still
  recomputed on demand and not cached.
- Persisted graph settings are explicit validated Pydantic params, so future graph
  families can add their own settings result model and routes following the same
  pattern.
- Persisted analysis results/content-hash caching remains future work.
