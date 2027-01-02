# Refract progress

_Last updated: 2026-12-31_

## Done

### Phase 0 — Foundations (complete)

- AGENTS.md is the single source of project instructions; playbook prompt references now
  point to it.
- Backend scaffold: FastAPI app factory, pydantic-settings config, SQLAlchemy 2 models
  (`users`, `sessions`, `projects`), Alembic initial migration, health endpoint,
  `/api/auth/*` and `/api/projects` CRUD.
- Both auth modes implemented: `single_user` (fixed local account, SQLite) and
  `multi_user` (Argon2id passwords, hashed opaque session cookies, origin check on
  mutations, ownership-scoped project queries). See ADR 0001.
- Frontend scaffold: React 18 + TypeScript + Vite, TanStack Query, React Router, login /
  register pages, project list/detail/create/edit/delete, served from the backend in
  production.
- Docker: multi-stage Dockerfile (Node build + uv backend into python:3.12-slim, non-root
  runtime, healthcheck) and `compose.yaml` (app + Postgres, named volumes, localhost bind
  by default).
- CI workflow: backend (ruff, mypy, pytest), frontend (lint, build), compose smoke test.
- Docs: ADR template and ADR 0001, dependency license inventory (`docs/licenses.md`),
  README, `.env.example`.
- Tests: 20 backend tests covering config, security helpers, health, both auth modes,
  session expiry, CSRF origin check, project CRUD, user isolation, migrations, and SPA
  fallback. `ruff`, `mypy --strict`, and `pytest` pass locally; frontend `lint` and
  `build` pass locally.
- Docker compose smoke tested locally in both modes: `single_user` (SQLite) and
  `multi_user` with Postgres (register → login → create project → list projects).
- Spreadsheet grid spike (`spikes/grid/`): Glide Data Grid 6.0.3 vs
  react-datasheet-grid 4.11.6 benchmarked at 2,000 × 1,000 sparse cells; TSV paste,
  keyboard navigation, undo/redo, editable headers, and grouped headers verified.
  AG Grid Community ruled out (range clipboard/selection are commercial features).
  Chosen: Glide Data Grid. See ADR 0002.

### Phase 1 — Table model, data-entry grid, CSV import (slice 1)

- Backend table model (`tables` table: kind, column specs, rectangular sparse JSON
  cells) with Alembic migration `0002_tables` and owner-scoped CRUD, batch cell
  updates, and CSV/TSV import endpoints. See ADR 0003.
- CSV parser (`app/io/csv_import.py`): CSV/TSV/semicolon, header/headerless,
  auto-detection, blank cells to `null`, padding, size limits, clear 422 errors.
- Tests: table CRUD, defaults, structural updates, cell batches, out-of-bounds
  atomic rejection, kind role validation, CSV import, project cascade delete, and
  cross-user isolation; migration test covers the new table.
- Frontend: Glide Data Grid integrated in a table editor with TSV paste (auto-expanding
  table when needed), keyboard navigation, cell/range selection, editable column
  titles/groups/XY roles, add/remove rows and columns, undo/redo (buttons and
  Ctrl/Cmd+Z, Ctrl/Cmd+Shift+Z, Ctrl+Y), saving status/errors, and project-level table
  list/create/delete/CSV upload UI.
- Verified with a headless browser end-to-end pass: create project/table, paste 2×2
  TSV, undo/redo, add column, edit header/group, paste larger range, CSV import.
- `ruff`, `mypy --strict`, `pytest` (36 tests), frontend `lint` and `build` pass.

### Phase 1 — Descriptive statistics (slice 2)

- Added NumPy 2.5.5 and SciPy 1.18.1 (plus Hypothesis and scipy-stubs for dev) and
  recorded their licenses.
- New pure stats package modules under `backend/app/stats/`: `descriptive.py` (compute),
  `descriptive_models.py` (params/result models), `descriptive_checks.py` (assumption
  checklist), `descriptive_summary.py` (plain-language summary). Files stay under ~500
  lines each.
- Computed statistics per Column table column: n/missing/non-numeric, min, Q1, median,
  Q3, max, mean, SD, SEM, mean CI at explicit confidence level, CV, skewness, kurtosis,
  geometric mean (positive data only), equal-width frequency distribution, QQ data,
  Shapiro-Wilk, D'Agostino K², Anderson-Darling (statistic and critical values),
  Kolmogorov-Smirnov, and two-sided Grubbs outlier test at explicit alpha. Every option
  is echoed in results; edge cases return clear notes, not exceptions.
- Added `POST /api/tables/{table_id}/analyses/descriptive` (ADR 0004) with owner scoping,
  optional JSON params, and 422 for non-Column tables or invalid params.
- Frontend table page now has a descriptive results panel for Column tables: editable
  confidence level, frequency bins, and alpha; assumption checklist; plain-language
  summary; per-column statistics, normality test table, Grubbs result, and frequency
  distribution and QQ data. Results recompute after each saved grid edit.
- Golden fixture (`backend/tests/golden/descriptive/` with R generator and expected JSON)
  and golden tests cover normal, skewed/outlier, ties, constant, tiny n, empty, and mixed
  non-numeric columns; Hypothesis property tests cover permutation invariance, p-value
  bounds, CI containment, frequency counts, Grubbs flag consistency, JSON safety, and
  extreme finite values (scaled computation keeps outputs finite or null with notes).
- Documentation: `docs/stats/descriptive.md` (formulas, references, validation,
  differences) and ADR 0004. `ruff`, `mypy --strict`, `pytest` (56 tests), frontend
  `lint` and `build` pass.

### Phase 1 — One-sample tests and ROUT outliers (slice 3, statistics)

- Shared stats helpers extracted to `backend/app/stats/common.py` (assumption check and
  normality models) and `column_data.py` (numeric column parsing and power-of-two
  scaling); descriptive statistics now use the same shared helpers.
- One-sample analysis: `one_sample.py`, `one_sample_wilcoxon.py`, `one_sample_models.py`,
  `one_sample_checks.py`, `one_sample_summary.py`. Supports one-sample t and Wilcoxon
  signed-rank tests per column with explicit `test`, `null_value`, `alternative`,
  `confidence_level`, `alpha`, and `continuity_correction` echoed in results. Wilcoxon
  follows R 4.6.2: exact conditional signed-rank distribution for `n < 50` (including
  ties/zeros), normal approximation with continuity/tie corrections for `n >= 50`,
  exact order-statistic CI when there are no ties/zeros, and root-inverted normal CI
  otherwise. Reports Hodges-Lehmann estimate, rank-biserial effect size, achieved
  confidence level, and assumption checks/summary.
- ROUT analysis: `rout.py`, `rout_models.py`, `rout_checks.py`, `rout_summary.py`.
  Implements Motulsky & Brown (2006) for a constant model (`K = 1`): iterative
  Lorentzian robust center/RSDR fit, Benjamini-Hochberg outlier test over the largest
  30% of residuals with tied-boundary handling, per-point details (row index, value,
  residual, tested flag, ratio, p-value, threshold), removed-outlier trimmed statistics,
  and assumption checks/summary. Explicit `q` option echoed. Degenerate zero-spread
  columns return `available = false` with a note.
- Added `POST /api/tables/{table_id}/analyses/one-sample` and
  `POST /api/tables/{table_id}/analyses/rout` endpoints with owner scoping, optional
  params, invalid-param 422s, non-Column-table 422s, and recomputation after edits.
- Frontend: added `OneSamplePanel.tsx` and `RoutPanel.tsx` with explicit option forms,
  assumption checklist, plain-language summary, per-column results, Wilcoxon/t
  intervals and effect sizes, point details, and notes; both render on Column tables
  alongside descriptive statistics and update after each save.
- Golden fixtures: `backend/tests/golden/one_sample/` (`generate.R` using base R
  `t.test`, `wilcox.test`, and `shapiro.test`) and `backend/tests/golden/rout/`
  (`generate.R` implementing the paper with base R `optimize`, `quantile`, and `pt`),
  each with generated `expected.json` and golden tests. Fixtures cover both tests/all
  alternatives, ties, zeros, `n >= 50`, mixed cells, outlier/no-outlier, tied outliers,
  multiple `q` values, scales, constant/degenerate columns, and short columns.
- Hypothesis unit tests cover permutation/scale invariance, p-value bounds, CI
  containment, method switching at `n = 50`, ROUT `q` monotonicity, counts/trimmed
  stats, JSON safety, and extreme values. Documentation: `docs/stats/one-sample.md`,
  `docs/stats/rout.md`, ADR 0004 updated.
- `ruff check`, `ruff format --check`, `mypy`, and `pytest` (88 tests) pass; frontend
  `lint` and `build` pass.

### Phase 1 — Column graphs (slice 4)

- Added graph spec/figure convention (ADR 0005): explicit Pydantic `ColumnGraphParams`
  and `GraphStyle`, owner-scoped `POST /api/tables/{table_id}/graphs/column` route,
  pure Python figure builders, and Plotly figure JSON in the response alongside echoed
  params, per-column availability/notes, and table notes.
- Added `backend/app/graphs/` modules: `models.py`, `column.py`, `common.py`,
  `column_figures.py`, and `scene.py`, plus `services/graphs.py` and `api/graphs.py`.
  Implemented Column table graph types: dot plot, bar chart with error bars
  (`none`/SD/SEM/CI) and automatic `mean`/`median` + `n` labels, box-and-whisker with
  backend-computed quartiles/Tukey whiskers/outliers, and violin with backend-computed
  Gaussian KDE density. Bar/count/box statistics reuse the validated descriptive
  implementation; no statistics are computed in the frontend or by Plotly.js.
- Explicit options and style fields are validated and echoed; bar error bars require
  the mean statistic; user-supplied titles/labels are HTML-escaped; figure JSON is
  strict (no `NaN`/infinity). Empty/constant/single-value/mixed-cell columns report
  notes and availability instead of exceptions.
- Frontend: added `GraphPanel.tsx` and `PlotlyChart.tsx` using `plotly.js-dist-min`
  with explicit graph type/bar/error-bar/confidence/label controls; the Column table
  page renders the graph panel and refreshes it after each saved cell edit. Added
  `computeColumnGraph` client types/call.
- Added dependencies `plotly` 6.9.0 (with `narwhals` 2.31.0) and
  `plotly.js-dist-min` 4.3.1 (all MIT) and updated `docs/licenses.md`.
- Tests: `backend/tests/golden/test_column_graphs_golden.py` validates plotted
  values/error bars/quartiles against the existing committed R descriptive fixture;
  `backend/tests/unit/test_column_graphs.py` covers all graph types, edge cases, style
  escaping, extreme values, JSON safety, and Hypothesis bounds;
  `backend/tests/api/test_graphs.py` covers defaults/echo, 422 validation, non-Column
  rejection, recomputation after edits, and owner scoping.
- Documentation: `docs/graphs/column.md` and ADR 0005; updated `docs/PROGRESS.md`,
  `docs/stats/descriptive.md`, and `docs/licenses.md`.
- `ruff check`, `ruff format --check`, `mypy`, and `pytest` (105 tests) pass; frontend
  `lint` and `build` pass.

### Phase 1 — XY and Grouped graphs (slice 5)

- Extended graph specs (ADR 0005): `XyGraphParams`/`XyGraphStyle` (scatter/line, explicit
  `line_width`, `"X"`/`"Y"` axis defaults) and `GroupedGraphParams`/`GroupedGraphStyle`
  (bar statistic, error bar, confidence level, labels, `"Groups"`/`"Value"` defaults),
  with owner-scoped `POST /api/tables/{table_id}/graphs/xy` and
  `/graphs/grouped` routes. Factored shared layout, serialization, and bar-error
  helpers into `backend/app/graphs/common.py` (`column_common.py` removed).
- XY: exactly one X column and at least one Y column; each Y column paired row-by-row
  with X in table row order (no sorting); missing/non-numeric pairs skipped with
  per-series notes; line graphs connect points in row order and break at internal
  skipped rows with `null` coordinates.
- Grouped: columns sharing a non-blank `group` header are pooled replicate columns of
  one bar category (first-appearance order); ungrouped columns are their own categories;
  bar heights/errors/labels reuse `compute_descriptive`.
- Frontend: added `XyGraphPanel.tsx` and `GroupedGraphPanel.tsx` with explicit
  graph-type/statistic/error-bar/confidence/label controls and shared graph helpers in
  `graphDefaults.ts`; `TablePage.tsx` renders the matching panel by table kind.
- Tests: `backend/tests/unit/test_xy_graphs.py`,
  `tests/unit/test_grouped_graphs.py`, `tests/golden/test_grouped_graphs_golden.py`
  (R descriptive fixture), `tests/api/test_xy_graphs.py`, and
  `tests/api/test_grouped_graphs.py`.
- Documentation: `docs/graphs/xy.md`, `docs/graphs/grouped.md`, ADR 0005,
  `docs/graphs/column.md`, `docs/PROGRESS.md`, and `README.md`.
- `ruff check`, `ruff format --check`, `mypy`, and `pytest` (130 tests) pass; frontend
  `lint` and `build` pass.

### Phase 1 — Graph style inspector (slice 6)

- Frontend: added shared `GraphStyleControls.tsx` and draft parsing/validation helpers
  in `graphDefaults.ts`; Column, XY, and Grouped panels now expose color, background,
  font family/size, title, axis titles, point shape/size where markers are used, and XY
  line width. Inputs validate against the backend constraints before submitting and
  include reset-to-family-defaults; style changes apply on **Update graph** and persist
  across table edits in the current panel session.
- No backend production changes were needed; explicit style params remain echoed in
  every graph response and covered by existing unit/API tests.
- Documentation: updated `docs/graphs/column.md`, `xy.md`, `grouped.md`, ADR 0005,
  `PROGRESS.md`, and `README.md`.
- `ruff check`, `ruff format --check`, `mypy`, and `pytest` (130 tests) pass; frontend
  `lint` and `build` pass.

### Phase 1 — Graph exports and saved export defaults (slice 7)

- Backend: added `kaleido>=1.5.2` and `backend/app/graphs/export.py` to render the
  existing backend-built `FigurePayload` to PNG/SVG/PDF with explicit
  `GraphExportParams` (`format`, `width_inches`, `height_inches`, `dpi`), pixel-budget
  limits, sanitized filenames, and 503 handling on renderer failure. Added
  `POST /api/tables/{table_id}/graphs/<column|xy|grouped>/export` with binary
  responses, media types, attachment filenames, and `X-Refract-Export-Params` echo.
- Persistence: added nullable `tables.graph_export_defaults` JSON column with migration
  `0003_graph_export_defaults.py` and owner-scoped GET/PUT/DELETE
  `/api/tables/{table_id}/graphs/export-defaults` routes for per-table saved defaults.
- Frontend: added shared `GraphExportControls.tsx` in all graph panels with format,
  size, DPI validation, download, save-defaults, and reset-to-defaults controls; export
  uses the currently displayed graph params. Added client export/defaults helpers.
- Runtime/CI: Docker runtime installs `chromium` and `fonts-liberation`; backend CI
  verifies Chrome; compose smoke test creates a table and verifies a PNG export's
  headers, magic bytes, and dimensions in the container.
- Documentation: added `docs/graphs/export.md` and ADR 0006; updated graph docs, ADR
  0005, `docs/licenses.md`, `PROGRESS.md`, and `README.md`.
- Tests: `backend/tests/unit/test_graph_export.py` and
  `backend/tests/api/test_graph_exports.py` cover export params/limits, PNG/SVG/PDF
  bytes and dimensions, figure preservation, filenames, renderer failure, validation,
  owner scoping, and defaults roundtrips/cleanup.
- `ruff check`, `ruff format --check`, `mypy`, and `pytest` (143 tests) pass; frontend
  `lint` and `build` pass.

### Phase 1 — Persisted graph settings (slice 8)

- Persistence: added nullable `tables.graph_settings` JSON column with migration
  `0004_graph_settings.py`; settings store the full explicit family params (core options
  plus style) and are removed with the table.
- API: added owner-scoped `GET/PUT/DELETE
  /api/tables/{table_id}/graphs/{column|xy|grouped}/settings` routes. GET resolves
  built-in family defaults with `saved: false` when unset or invalid; PUT validates the
  family params model, rejects mismatched table kinds with 422, and echoes saved params;
  DELETE clears settings and returns defaults. Settings are independent of export
  defaults.
- Frontend: graph panels load saved settings before rendering controls, initialize
  core/style drafts and applied params from them (falling back to defaults with an
  error notice), and automatically persist validated params on **Update graph** while
  updating the query cache. Save errors are shown without hiding the updated graph;
  cell-edit revisions keep applied settings. Added client settings types/helpers and
  confidence-percent draft formatting.
- Documentation: added ADR 0007; updated ADR 0005/0006, graph docs, `export.md`,
  `PROGRESS.md`, and `README.md`.
- Tests: added `backend/tests/api/test_graph_settings.py` covering defaults/roundtrips
  for all families, validation and wrong-kind 422s, export-default independence,
  owner scoping, and table-deletion cleanup; migration test checks `graph_settings`.
- `ruff check`, `ruff format --check`, `mypy`, and `pytest` (147 tests) pass; frontend
  `lint` and `build` pass.

### Phase 1 — QQ and frequency-histogram graphs (slice 9)

- Backend: extended `ColumnGraphParams` with explicit `graph_type` values `"qq"` and
  `"histogram"` and `frequency_bins` (`1..200`, default `10`, echoed in every result
  and validated by API/settings routes). Added
  `backend/app/graphs/column_distribution_figures.py` to keep figure builders modular:
  QQ plots reuse backend-computed descriptive QQ points with a dashed normal reference
  line `mean + SD * theoretical`; histograms emit backend-computed frequency bin
  centers/widths/counts as bar traces. Empty, single-value, constant, and extreme-value
  columns return explicit availability notes or safe single-bin displays; strict JSON
  and HTML escaping are preserved.
- Frontend: `GraphPanel.tsx` now offers **QQ plot** and **Frequency histogram** graph
  types, an explicit frequency-bins input validated against backend bounds, and
  QQ point-style controls; options are echoed in the "Options used" summary and saved
  graph settings/export flow work unchanged.
- Tests: golden column graph tests validate QQ points and histogram bins/counts against
  the R descriptive fixture; unit tests cover QQ/reference lines, histogram geometry,
  constant/empty/single-value columns, style application, extreme values, JSON safety,
  and `frequency_bins` validation; API tests cover validation/echo for graph requests
  and persisted settings.
- Documentation: updated `docs/graphs/column.md`, `docs/stats/descriptive.md`,
  `docs/adr/0005-graph-specs.md`, and `README.md`.

### Phase 1 — Acceptance verification (slice 10)

- Performance: added `backend/tests/api/test_phase1_acceptance.py` covering 1,000-row
  tables through the HTTP API. It measures a cell edit followed by descriptive,
  one-sample, ROUT, and Column graph recomputation (under the 1-second budget), plus
  XY and Grouped edit-to-graph updates at 1,000 rows. Measured locally, the complete
  Column edit + four analyses + graph cycle takes roughly 0.23–0.31 s.
- Export parity contract: added API-level tests intercepting the export service to
  verify that Column (bar/QQ/histogram), XY (line), and Grouped (bar) exports pass the
  exact `FigurePayload`, resolved graph params, and filename stem that correspond to
  the figure returned for on-screen display. Combined with existing exporter tests
  (file structure/dimensions and payload preservation), this guards the shared
  backend-built figure contract; automated pixel-diff browser comparison remains a
  documented limitation because browser and Kaleido font rasterization differ.
- Documentation: updated `docs/graphs/export.md`, `docs/adr/0006-graph-exports.md`, and
  this progress log; stale "not yet implemented" notes were removed.
- `ruff check`, `ruff format --check`, `mypy`, and `pytest` (155 tests) pass; frontend
  `lint` and `build` pass.

### Phase 2 — Two-group comparisons (slice 11)

- Shared Grouped-table grouping rules extracted to `backend/app/stats/grouping.py`
  (`resolve_grouped_columns`, `parse_pooled_group`) and reused by Grouped graphs.
- Added pure two-group analysis: `two_group.py`, `two_group_models.py`,
  `two_group_tests.py` (Student/Welch/paired t and paired Wilcoxon wrapper),
  `two_group_nonparametric.py` (Mann-Whitney U and two-sample Kolmogorov-Smirnov),
  `two_group_checks.py`, `two_group_summary.py`. Supports Column tables and Grouped
  tables (replicate pooling for unpaired tests; paired tests require single-column
  groups). Explicit `test`, `group_a`, `group_b`, `alternative`, `confidence_level`,
  `alpha`, and `continuity_correction` are validated and echoed. Results include group
  summaries, paired-row exclusion counts, test statistic/df/p-values, estimates and CIs
  where defined, effect sizes, method/CI flags, notes, assumption checklist, and
  plain-language summary.
- Methods match base R 4.6.2: t tests (`t.test`), paired Wilcoxon via the existing
  R-matched signed-rank engine, Mann-Whitney with R's `< 50` exact-path rule and
  conditional mid-rank distribution including ties (ties use the normal-approximation
  CI), and Kolmogorov-Smirnov with exact p-values only for no ties and
  `n_a * n_b < 10000` (otherwise R's asymptotic Smirnov formulas). Power-of-two scaling
  preserves ties/zeros and keeps JSON strict and finite.
- API: owner-scoped `POST /api/tables/{table_id}/analyses/two-group` with optional JSON
  body, 422 on invalid params/wrong kinds/pooled paired groups, and recomputation after
  edits. Services expose `table_to_two_group_input` and `two_group_table`.
- Frontend: added two-group client types/call and `TwoGroupPanel.tsx` /
  `TwoGroupResultView.tsx` with test/group/alternative/confidence/alpha/continuity
  controls, options echo, assumption checklist, plain-language summary, group and
  paired-row summaries, and test results; rendered on both Column and Grouped table
  pages and refreshed after saves.
- Golden fixture: `backend/tests/golden/two_group/` (`input.csv`, base R `generate.R`,
  committed 28-case `expected.json`) and `test_two_group_golden.py`; unit/Hypothesis
  tests in `tests/unit/test_two_group.py`; API tests in `tests/api/test_analyses.py`.
  Documentation: `docs/stats/two-group.md`, ADR 0004, `README.md`, this log.

### Phase 2 — Multiple t tests, FDR adjustments, and volcano plots (slice 12)

- Added pure multiple-t-test analysis: `multiple_t.py`, `multiple_t_models.py`,
  `multiple_t_adjust.py`, `multiple_t_checks.py`, and `multiple_t_summary.py`. Supports
  Column and Grouped tables (shared replicate-pooling rules from `grouping.py`), Student
  and Welch unpaired t tests, all-pairs and vs-control comparison modes (`vs_control`
  orders comparisons as `(comparison group, control)`), both-sided/less/greater
  alternatives, explicit confidence level/alpha, and explicit adjustment choice
  (`benjamini_hochberg`, `benjamini_krieger_yekutieli`, `bonferroni`). Results include
  resolved groups, group summaries/normality, per-comparison raw and adjusted p-values,
  unadjusted CIs, Cohen's d, rejection flags, adjustment metadata, assumption checklist,
  and plain-language summary. Unavailable comparisons (insufficient data or zero pooled
  SE) are reported with notes and excluded from the adjustment family. BKY implements
  the published two-stage adaptive BH procedure with adjusted p-values defined as the
  smallest `q` rejecting each comparison.
- API: owner-scoped `POST /api/tables/{table_id}/analyses/multiple-t-tests` with
  optional JSON body, 422 on invalid params/wrong kinds/out-of-range control groups,
  recomputation after edits. Services expose `table_to_multiple_t_input` and
  `multiple_t_table`.
- Volcano graph family: added `VolcanoGraphParams`/`VolcanoGraphStyle` and
  `VolcanoGraphResult`/`VolcanoPointResult`, `backend/app/graphs/volcano.py`, and
  owner-scoped `POST /api/tables/{table_id}/graphs/volcano` plus `/export` and
  `GET/PUT/DELETE /graphs/volcano/settings`. The graph reuses `compute_multiple_t`;
  explicit effect metric (mean difference or Cohen's d), p-value type (raw or
  adjusted), plot alpha, effect-threshold reference lines, labels, and style are echoed.
  Unavailable comparisons are reported but not plotted; p = 0 is plotted at the finite
  `-log10` floor 300 with a note. Settings use a separate nullable
  `tables.volcano_graph_settings` JSON column (migration `0005_volcano_graph_settings.py`)
  so saving volcano options does not overwrite existing Column/Grouped graph settings.
- Frontend: added multiple-t-test client types/call and `MultipleTTestPanel.tsx` /
  `MultipleTTestResultView.tsx` with test/mode/control/alternative/adjustment/
  confidence/alpha controls, options echo, adjustment metadata, checklist, summary,
  group summaries, and comparison table. Added `VolcanoPanel.tsx` with analysis and
  plot controls, style/extra colors, saved-settings loading/persistence, Plotly
  rendering, export controls, and notes. Both render on Column and Grouped table pages
  and refresh after saves.
- Golden fixture: `backend/tests/golden/multiple_t/` (`input.csv`, base R 4.6.2
  `generate.R`, committed 10-case `expected.json`) and
  `tests/golden/test_multiple_t_golden.py`; unit/Hypothesis tests in
  `tests/unit/test_multiple_t.py`; volcano unit tests in
  `tests/unit/test_volcano_graph.py`; API tests in `tests/api/test_analyses.py` and
  `tests/api/test_volcano_graphs.py`.
- Documentation: added `docs/stats/multiple-t-tests.md` and `docs/graphs/volcano.md`;
  updated ADR 0004/0005/0007, `docs/graphs/export.md`, `README.md`, and this log.
- `ruff check`, `ruff format --check`, `mypy`, and `pytest` (198 tests) pass; frontend
  `lint` and `build` pass.

### Phase 2 — One-way ANOVA core (slice 13)

- Added pure one-way ANOVA analysis: `one_way_anova.py`, `one_way_anova_models.py`,
  `one_way_anova_checks.py`, and `one_way_anova_summary.py`. Supports Column and
  Grouped tables (shared replicate-pooling rules from `grouping.py`), ordinary
  equal-variance ANOVA and Welch ANOVA (`test = "ordinary"`/`"welch"`), and explicit
  `alpha`, all echoed in results. Results include resolved groups, group
  summaries/normality, omnibus statistics (F, df1, df2, p, sums of squares/mean squares
  for ordinary ANOVA), eta squared and omega squared (omega only for ordinary ANOVA;
  eta descriptive for Welch), Bartlett's homogeneity test, assumption checklist, and
  plain-language summary. Unavailable cases (fewer than two values in any group, zero
  variance, wrong table kinds) return explicit unavailable notes or HTTP 422 rather
  than non-finite values; power-of-two scaling keeps extreme finite data finite and
  JSON strict.
- API: owner-scoped `POST /api/tables/{table_id}/analyses/one-way-anova` with optional
  JSON body, 422 on invalid params/wrong kinds/too-few-groups, recomputation after
  edits. Services expose `table_to_one_way_anova_input` and `one_way_anova_table`.
- Frontend: added one-way ANOVA client types/call and `OneWayAnovaPanel.tsx` /
  `OneWayAnovaResultView.tsx` with test and alpha controls, options echo, assumption
  checklist, plain-language summary, omnibus/effect-size panel, Bartlett's test, and
  group summaries. Rendered on Column and Grouped table pages and refreshed after
  saves.
- Golden fixture: `backend/tests/golden/one_way_anova/` (`input.csv`, base R 4.6.2
  `generate.R` using `aov`, `oneway.test`, `bartlett.test`, `shapiro.test`, committed
  12-case `expected.json`) and `tests/golden/test_one_way_anova_golden.py`;
  unit/Hypothesis tests in `tests/unit/test_one_way_anova.py`; API tests in
  `tests/api/test_analyses.py`.
- Documentation: added `docs/stats/one-way-anova.md`; updated ADR 0004, `README.md`,
  and this log.
- `ruff check`, `ruff format --check`, `mypy`, and `pytest` (211 tests) pass; frontend
  `lint` and `build` pass.

### Phase 2 — Kruskal-Wallis core (slice 14)

- Added pure Kruskal-Wallis analysis: `kruskal_wallis.py`,
  `kruskal_wallis_models.py`, `kruskal_wallis_checks.py`, and
  `kruskal_wallis_summary.py`. Supports Column and Grouped tables (shared
  replicate-pooling rules from `grouping.py`) and explicit `alpha` echoed in results.
  Results include resolved groups; group summaries (n, missing, non-numeric, mean, SD,
  median, Q1/Q3/IQR at R type-7 quartiles, rank sum, mean rank, descriptive
  Shapiro-Wilk normality, notes); the tie-corrected Kruskal-Wallis H statistic, df,
  p-value, total N/group count, ties-present flag, tie correction, and rank epsilon
  squared `clamp(H / (N - 1), 0, 1)`; assumption checklist; and plain-language
  summary. Unavailable cases (empty groups, N < 2, all values tied, wrong table kinds,
  too few groups) return explicit unavailable notes or HTTP 422; power-of-two scaling
  preserves ranks/ties and keeps extreme finite data strict-JSON safe.
- API: owner-scoped `POST /api/tables/{table_id}/analyses/kruskal-wallis` with
  optional JSON body, 422 on invalid params/wrong kinds/too-few-groups, recomputation
  after edits. Services expose `table_to_kruskal_wallis_input` and
  `kruskal_wallis_table`.
- Frontend: added Kruskal-Wallis client types/call and `KruskalWallisPanel.tsx` /
  `KruskalWallisResultView.tsx` with alpha control, options echo, assumption
  checklist, plain-language summary, omnibus panel, and group summaries. Rendered on
  Column and Grouped table pages and refreshed after saves.
- Golden fixture: `backend/tests/golden/kruskal_wallis/` (`input.csv`, base R 4.6.2
  `generate.R` using `kruskal.test`, `shapiro.test`, and type-7 `quantile`,
  committed 13-case `expected.json`) and `tests/golden/test_kruskal_wallis_golden.py`;
  unit/Hypothesis tests in `tests/unit/test_kruskal_wallis.py`; API tests in
  `tests/api/test_analyses.py`.
- Documentation: added `docs/stats/kruskal-wallis.md`; updated ADR 0004, `README.md`,
  and this log.
- `ruff check`, `ruff format --check`, `mypy`, and `pytest` (225 tests) pass; frontend
  `lint` and `build` pass.

### Phase 2 — Dunn post-hoc comparisons (slice 15)

- Added pure Dunn post-hoc analysis: `dunn.py`, `dunn_models.py`, `dunn_checks.py`,
  and `dunn_summary.py`. Supports Column and Grouped tables (shared replicate-pooling
  rules from `grouping.py`), all-pairs comparisons using pooled average ranks and the
  tie-corrected Dunn standard error, two-sided normal raw p-values, and explicit
  `alpha` and `adjustment` (`holm` default, `bonferroni`, `benjamini_hochberg`,
  `benjamini_krieger_yekutieli`), all echoed in results. Results include resolved
  groups, group summaries with rank sums/mean ranks, per-comparison mean rank
  difference/z/raw and adjusted p-values/raw and adjusted rejection flags,
  adjustment metadata, assumption checklist, and plain-language summary. Unavailable
  comparisons (empty groups, all values tied, non-computable statistics) return notes
  and are excluded from the adjustment family; power-of-two scaling keeps extreme
  finite data strict-JSON safe.
- Shared p-value adjustments extracted to `app/stats/p_adjust.py`: one method type
  (`AdjustmentMethod`, with `BaseAdjustmentMethod` for multiple t tests, which excludes
  Holm), one `ADJUSTMENT_LABELS` map, and one `adjust_p_values` function used by both
  multiple t tests and Dunn post-hoc. `multiple_t_adjust.py` is removed.
- API: owner-scoped `POST /api/tables/{table_id}/analyses/dunn-posthoc` with optional
  JSON body, 422 on invalid params/wrong kinds/too-few-groups, recomputation after
  edits. Services expose `table_to_dunn_posthoc_input` and `dunn_posthoc_table`.
- Frontend: added Dunn post-hoc client types/call and `DunnPosthocPanel.tsx` /
  `DunnPosthocResultView.tsx` with alpha and adjustment controls, options echo,
  assumption checklist, plain-language summary, adjustment panel, pairwise comparison
  table, and group summaries. Rendered on Column and Grouped table pages and refreshed
  after saves; Kruskal-Wallis panel text now points to the Dunn panel.
- Golden fixture: `backend/tests/golden/dunn_posthoc/` (`input.csv`, R generator
  using `dunn.test` 1.4.3 and base R `p.adjust`, committed 15-case `expected.json`)
  and `tests/golden/test_dunn_posthoc_golden.py`; unit/Hypothesis tests in
  `tests/unit/test_dunn.py`; API tests in `tests/api/test_analyses.py`.
- Documentation: added `docs/stats/dunn.md`; updated ADR 0004,
  `docs/stats/kruskal-wallis.md`, `README.md`, and this log.

### Phase 2 — Tukey HSD post-hoc comparisons (slice 16)

- Added shared `shapiro_wilk` and `bartlett_homogeneity` helpers to
  `app/stats/common.py` (with `BartlettResult`). All group analyses now use the single
  `shapiro_wilk` helper (one-sample, two-group, multiple t tests, one-way ANOVA,
  Kruskal-Wallis, Tukey HSD); one-way ANOVA and Tukey HSD share
  `bartlett_homogeneity`, and `OneWayAnovaHomogeneity` is an alias of
  `BartlettResult` with the same JSON fields.
- Added pure Tukey HSD analysis after ordinary one-way ANOVA: `tukey_hsd.py`,
  `tukey_hsd_models.py`, `tukey_hsd_checks.py`, and `tukey_hsd_summary.py`. Supports
  Column and Grouped tables (shared replicate-pooling rules from `grouping.py`),
  pooled ANOVA mean square, Tukey-Kramer standard errors for unequal sample sizes,
  all-pairs mean differences, studentized range q statistics and family-wise p-values,
  simultaneous confidence intervals, Bartlett's homogeneity test, explicit `alpha` and
  `confidence_level` echoed in results, group summaries, assumption checklist, and
  plain-language summary. Unavailable cases (any group with fewer than 2 numeric
  values, zero within-group variance, non-computable critical value) return all
  comparisons with `available = false` and notes; power-of-two scaling keeps extreme
  finite data strict-JSON safe.
- API: owner-scoped `POST /api/tables/{table_id}/analyses/tukey-hsd` with optional
  JSON body, 422 on invalid params/wrong kinds/too-few-groups, recomputation after
  edits. Services expose `table_to_tukey_hsd_input` and `tukey_hsd_table`.
- Frontend: added Tukey HSD client types/call and `TukeyHsdPanel.tsx` /
  `TukeyHsdResultView.tsx` with alpha and confidence-level controls, options echo,
  assumption checklist, plain-language summary, pooled ANOVA panel, Bartlett's test,
  pairwise comparison table with confidence limits, and group summaries. Rendered
  after the one-way ANOVA panel on Column and Grouped table pages and refreshed after
  saves.
- Golden fixture: `backend/tests/golden/tukey_hsd/` (`input.csv`, base R 4.6.2
  `generate.R` using `aov`, `TukeyHSD`, `qtukey`, `shapiro.test`, `bartlett.test`,
  committed 15-case `expected.json`) and `tests/golden/test_tukey_hsd_golden.py`;
  unit/Hypothesis tests in `tests/unit/test_tukey_hsd.py`; API tests in
  `tests/api/test_analyses.py`.
- Documentation: added `docs/stats/tukey-hsd.md`; updated ADR 0004,
  `docs/stats/one-way-anova.md`, `README.md`, and this log.

### Phase 2 — Games-Howell post-hoc comparisons (slice 17)

- Added pure Games-Howell analysis for unequal sample sizes and unequal variances:
  `games_howell.py`, `games_howell_models.py`, `games_howell_checks.py`, and
  `games_howell_summary.py`. Supports Column and Grouped tables (shared
  replicate-pooling rules from `grouping.py`), unpooled Welch standard errors
  (`sqrt(s_a^2/n_a + s_b^2/n_b)`), pair-specific Welch-Satterthwaite degrees of
  freedom, all-pairs mean differences, studentized range q statistics and family-wise
  p-values (`sqrt(2) * |d| / SE`), per-pair critical q and simultaneous confidence
  intervals (`d +/- q_crit * SE / sqrt(2)`), group summaries with variance,
  Bartlett's homogeneity test for reference, explicit `alpha` and `confidence_level`
  echoed in results, assumption checklist, and plain-language summary. Pairs with two
  constant groups are unavailable with a note while other pairs stay available; any
  group with fewer than 2 numeric values makes all comparisons unavailable. Power-of-two
  scaling keeps extreme finite data strict-JSON safe.
- API: owner-scoped `POST /api/tables/{table_id}/analyses/games-howell` with optional
  JSON body, 422 on invalid params/wrong kinds/too-few-groups, recomputation after
  edits. Services expose `table_to_games_howell_input` and `games_howell_table`.
- Frontend: added Games-Howell client types/call and `GamesHowellPanel.tsx` /
  `GamesHowellResultView.tsx` with alpha and confidence-level controls, options echo,
  assumption checklist, plain-language summary, Bartlett's test reference, pairwise
  comparison table with Welch df, q, critical q, and confidence limits, and group
  summaries with variance. Rendered after the Tukey HSD panel on Column and Grouped
  table pages and refreshed after saves.
- Golden fixture: `backend/tests/golden/games_howell/` (`input.csv`, base R 4.6.2
  `generate.R` computing Games-Howell directly with `var`, `ptukey`, `qtukey`,
  `shapiro.test`, `bartlett.test`, committed 16-case `expected.json`) and
  `tests/golden/test_games_howell_golden.py`; unit/Hypothesis tests in
  `tests/unit/test_games_howell.py`; API tests in `tests/api/test_analyses.py`.
  SciPy/R studentized range differences at small fractional df and high confidence
  are documented in `docs/stats/games-howell.md`.
- Documentation: added `docs/stats/games-howell.md`; updated ADR 0004,
  `docs/stats/one-way-anova.md`, `docs/stats/tukey-hsd.md`, `README.md`, and this log.

### Phase 2 — Dunnett post-hoc comparisons (slice 18)

- Added pure Dunnett treatment-versus-control analysis: `dunnett.py`,
  `dunnett_models.py`, `dunnett_checks.py`, and `dunnett_summary.py`. Supports
  Column and Grouped tables (shared replicate-pooling rules), explicit `alpha`,
  `confidence_level`, and zero-based `control_group_index` echoed in results;
  pooled ANOVA MSE and df, treatment-minus-control mean differences and pooled
  standard errors, two-sided single-step Dunnett p-values and critical value,
  simultaneous confidence intervals, group summaries, Bartlett's homogeneity test,
  assumption checklist, and plain-language summary. Dunnett probabilities use
  deterministic Gauss-Hermite/Gauss-Laguerre quadrature over the shared control
  variate and pooled chi-square variance (160 nodes each), because SciPy's
  `dunnett` uses randomized quasi-Monte Carlo; one treatment group reduces to
  Student's t. Unavailable cases: any group with fewer than 2 numeric values,
  zero pooled within-group variance, or a non-computable critical value. Power-of-
  two scaling keeps extreme finite data strict-JSON safe.
- API: owner-scoped `POST /api/tables/{table_id}/analyses/dunnett` with optional
  JSON body, 422 on invalid params/wrong kinds/too-few-groups/out-of-range control
  index, recomputation after edits. Services expose `table_to_dunnett_input` and
  `dunnett_table`.
- Frontend: added Dunnett client types/call and `DunnettPanel.tsx` /
  `DunnettResultView.tsx` with control-group selector (from returned groups),
  alpha and confidence-level controls, options echo, assumption checklist,
  plain-language summary, pooled ANOVA panel, Bartlett's test, treatment-versus-
  control table with confidence limits, and group summaries. Rendered after the
  Games-Howell panel on Column and Grouped table pages and refreshed after saves.
- Golden fixture: `backend/tests/golden/dunnett/` (`input.csv`, R 4.6.2 `generate.R`
  using CRAN `multcomp` 1.4-32 `glht(..., mcp(g = "Dunnett"))` plus `aov`,
  `shapiro.test`, `bartlett.test`; committed 16-case `expected.json`) and
  `tests/golden/test_dunnett_golden.py`; unit/Hypothesis tests in
  `tests/unit/test_dunnett.py`; API tests in `tests/api/test_analyses.py`.
  R/mvtnorm integration tolerance differences and deterministic quadrature are
  documented in `docs/stats/dunnett.md`.
- Documentation: added `docs/stats/dunnett.md`; updated ADR 0004,
  `docs/stats/one-way-anova.md`, `docs/stats/tukey-hsd.md`,
  `docs/stats/games-howell.md`, `README.md`, and this log.

### Phase 2 — Tamhane T2 post-hoc comparisons (slice 19)

- Added pure Tamhane T2 analysis: `tamhane_t2.py`, `tamhane_t2_models.py`,
  `tamhane_t2_checks.py`, and `tamhane_t2_summary.py`. Supports Column and Grouped
  tables (shared replicate-pooling rules), explicit `alpha` and
  `confidence_level` echoed in results, unpooled Welch standard errors,
  pair-specific Welch-Satterthwaite degrees of freedom, signed Welch t
  statistics, two-sided p-values with the Dunn-Sidak adjustment over all
  `k (k - 1) / 2` pairs, matching Sidak critical t values and pairwise confidence
  intervals, group summaries with variances, Bartlett's homogeneity test (for
  reference), assumption checklist, and plain-language summary. Production logic
  matches base R 4.6.2 formulas and CRAN `PMCMRplus` 1.9.12
  `tamhaneT2Test(welch = TRUE)`; unavailable cases follow Games-Howell conventions
  (groups with fewer than 2 numeric values, pairs with both groups constant,
  non-computable pairs). Power-of-two scaling keeps extreme finite data
  strict-JSON safe.
- API: owner-scoped `POST /api/tables/{table_id}/analyses/tamhane-t2` with
  optional JSON body, 422 on invalid params/wrong kinds/too-few-groups,
  recomputation after edits. Services expose `table_to_tamhane_t2_input` and
  `tamhane_t2_table`.
- Frontend: added Tamhane T2 client types/call and `TamhaneT2Panel.tsx` /
  `TamhaneT2ResultView.tsx` with alpha and confidence-level controls, options echo,
  assumption checklist, plain-language summary, Bartlett reference panel, pairwise
  comparison table (SE, Welch df, t, critical t, Dunn-Sidak p-value, confidence
  limits, decision), and group summaries with variances. Rendered after the
  Games-Howell panel on Column and Grouped table pages and refreshed after saves.
- Golden fixture: `backend/tests/golden/tamhane_t2/` (`input.csv`, base R 4.6.2
  `generate.R` using the Tamhane T2 formula matching `PMCMRplus`, plus
  `shapiro.test`, `bartlett.test`; committed 16-case `expected.json`) and
  `tests/golden/test_tamhane_t2_golden.py`; unit/Hypothesis tests in
  `tests/unit/test_tamhane_t2.py`; API tests in `tests/api/test_analyses.py`.
- Documentation: added `docs/stats/tamhane-t2.md`; updated ADR 0004,
  `docs/stats/one-way-anova.md`, `docs/stats/tukey-hsd.md`,
  `docs/stats/games-howell.md`, `docs/stats/dunnett.md`, `README.md`, and this
  log.

- Slice 20: Friedman's repeated-measures test on Grouped tables. Backend adds
  `app/stats/friedman.py`, `friedman_models.py`, `friedman_checks.py`, and
  `friedman_summary.py`; input model `FriedmanInput`, params `FriedmanParams`
  (alpha), result `FriedmanResult`; endpoint `POST
  /api/tables/{table_id}/analyses/friedman`; services
  `table_to_friedman_input` and `friedman_table`. Golden fixture
  `backend/tests/golden/friedman/` (10 cases, base R 4.6.2
  `friedman.test`/`shapiro.test`), unit/Hypothesis tests in
  `tests/unit/test_friedman.py`, API tests in `tests/api/test_analyses.py`.
  Frontend adds `FriedmanPanel.tsx` and `FriedmanResultView.tsx`, client types
  and `computeFriedman`, rendered on Grouped table pages only. Documentation:
  `docs/stats/friedman.md`, plus ADR 0004, `docs/stats/kruskal-wallis.md`,
  `README.md`, and this log. Rows are blocks; each group must be one column;
  pooled replicate groups return HTTP 422. Incomplete rows are excluded
  listwise with counts. At least two groups and two complete rows are required;
  all-tied blocks return `available = false`. Reports the tie-corrected Friedman
  chi-squared statistic, chi-square p-value, Kendall's W, block summaries,
  treatment summaries, assumption checks, and a plain-language summary. With two
  groups it is equivalent to a sign test on paired differences.

- Slice 21: Nemenyi all-pairs post-hoc comparisons on Grouped tables. Backend adds
  `app/stats/nemenyi.py`, `nemenyi_models.py`, `nemenyi_checks.py`, and
  `nemenyi_summary.py`; input model `NemenyiInput`, params `NemenyiParams`
  (alpha), result `NemenyiResult`; endpoint `POST
  /api/tables/{table_id}/analyses/nemenyi`; services
  `table_to_nemenyi_input` and `nemenyi_table`. Golden fixture
  `backend/tests/golden/nemenyi/` (10 cases, base R 4.6.2 `ptukey`),
  unit/Hypothesis tests in `tests/unit/test_nemenyi.py`, API tests in
  `tests/api/test_analyses.py`. Frontend adds `NemenyiPanel.tsx` and
  `NemenyiResultView.tsx`, client types and `computeNemenyi`, rendered on
  Grouped table pages only. Documentation: `docs/stats/nemenyi.md`, plus ADR
  0004, `docs/stats/friedman.md`, `README.md`, and this log. Rows are blocks;
  each group must be one column; pooled replicate groups return HTTP 422.
  Incomplete rows are excluded listwise with counts. At least two groups and
  two complete rows are required. Reports q statistics, studentized range
  p-values, mean rank differences, rejection flags, group and block summaries,
  assumption checks, and a plain-language summary. Uses the standard Nemenyi
  formula without a tie correction; ties are still reported.

- Slice 22: Two-way ANOVA on Grouped tables. Backend adds
  `app/stats/two_way_anova.py`, `two_way_anova_models.py`,
  `two_way_anova_checks.py`, and `two_way_anova_summary.py`; input model
  `TwoWayAnovaInput`, params `TwoWayAnovaParams` (alpha), result
  `TwoWayAnovaResult`; endpoint `POST
  /api/tables/{table_id}/analyses/two-way-anova`; services
  `table_to_two_way_anova_input` and `two_way_anova_table`. Golden fixture
  `backend/tests/golden/two_way_anova/`, API test in
  `tests/api/test_analyses.py`. Frontend adds `TwoWayAnovaPanel.tsx` and
  `TwoWayAnovaResultView.tsx`, client types and `computeTwoWayAnova`,
  rendered on Grouped table pages only. Documentation: `docs/stats/two-way-anova.md`,
  plus ADR 0004 and this log. Factor A comes from group headers and Factor B
  from matching subcolumn titles; rows are replicates. Requires at least two
  Factor A levels, two Factor B levels, and residual degrees of freedom. Reports
  Type I sequential sums of squares, F statistics, p-values, partial eta
  squared, cell summaries, marginal means, residual normality, homogeneity,
  assumption checks, and a plain-language summary. Ordinary between-subjects
  ANOVA only; repeated measures and missing values via a mixed model are deferred.

- Slice 23: Significance brackets and stars on Column and Grouped graphs. Graph
  params for both families accept explicit `significance_brackets` objects
  (`group_a_index`, `group_b_index`, `label`, optional `p_value`). Backend
  validation rejects out-of-range indices, duplicate pairs, and brackets on QQ
  or histogram graphs. Brackets are drawn as Plotly shapes and annotations,
  stack when they overlap, and adjust the y-axis range. The frontend reads
  completed pairwise analysis results from the browser query cache and can add
  all comparisons or only significant comparisons as bracket labels. Tests:
  `backend/tests/unit/test_significance_brackets.py`, updated graph and graph
  settings API tests. Documentation: `docs/graphs/column.md`,
  `docs/graphs/grouped.md`, and this log.

- Slice 24: One-way repeated-measures ANOVA on Grouped tables. Backend adds
  `app/stats/repeated_measures_anova.py`, `repeated_measures_anova_models.py`,
  `repeated_measures_anova_checks.py`, and `repeated_measures_anova_summary.py`;
  endpoint `POST /api/tables/{table_id}/analyses/repeated-measures-anova`;
  services `table_to_repeated_measures_anova_input` and
  `repeated_measures_anova_table`. Rows are subjects and each resolved group
  must be one condition column; incomplete rows are excluded listwise and
  counted. Reports the ANOVA table (`Conditions`, `Subjects`,
  `Error (Subjects x Conditions)`, `Total`), F, df, p-value, partial eta
  squared, residual Shapiro-Wilk, condition summaries, assumption checks, and a
  plain-language summary. Sphericity diagnostics include Mauchly's W and
  Box-corrected p-value (base R `stats::mauchly.test()`), Greenhouse-Geisser
  epsilon and corrected p-value, and Huynh-Feldt epsilon and corrected p-value.
  Two conditions reduce to paired t-test equivalence; zero error variance,
  fewer than two complete subjects, insufficient subjects for sphericity, and
  singular contrast covariance are reported explicitly. Golden fixture
  `backend/tests/golden/repeated_measures_anova/` with R generator and 11 cases
  (`aov` and `mauchly.test` references), unit/Hypothesis tests in
  `tests/unit/test_repeated_measures_anova.py`, API tests in
  `tests/api/test_analyses.py`. Frontend adds `RepeatedMeasuresAnovaPanel.tsx`,
  `RepeatedMeasuresAnovaResultView.tsx`, client types and
  `computeRepeatedMeasuresAnova`, rendered on Grouped table pages only.
  Documentation: `docs/stats/repeated-measures-anova.md`, ADR 0004, `README.md`,
  and this log. No mixed-model missing-data handling, between-subject factors, or
  corrected post-hoc comparisons yet. Repeated-measures two-way ANOVA (mixed
  design) is added later in slice 33.

- Slice 25: Brown-Forsythe one-way ANOVA on Column and Grouped tables. Added
  `test = "brown_forsythe"` to the existing one-way ANOVA analysis, implementing
  Brown-Forsythe F* with Satterthwaite denominator degrees of freedom, descriptive
  eta squared, R golden cases in `backend/tests/golden/one_way_anova/`, frontend
  option/labels, and documentation. Base R has no direct Brown-Forsythe ANOVA
  function; the R generator computes the standard F* formula.

- Slice 26: Fisher LSD post-hoc comparisons on Column and Grouped tables. Added
  `fisher-lsd` analysis with pooled within-group variance, common `N - k`
  degrees of freedom, unadjusted p-values and confidence intervals, R golden
  cases, frontend panel/result view, API tests, and documentation.

- Slice 27: Dunnett T3 post-hoc comparisons on Column and Grouped tables. Added
  `dunnett-t3` analysis with Welch standard errors, pair-specific
  Welch-Satterthwaite degrees of freedom, studentized maximum modulus
  p-values and simultaneous confidence intervals over all
  `k (k - 1) / 2` pairs, R golden cases, frontend panel/result view, and
  documentation.

- Slice 28: Newman-Keuls post-hoc comparisons on Column and Grouped tables. Added
  `newman-keuls` analysis with pooled within-group variance, studentized range
  p-values and simultaneous confidence intervals using each pair's span, R
  golden cases, API tests, frontend panel/result view, and documentation.

- Slice 29: Post-test for trend after one-way ANOVA on Column and Grouped tables.
  Added `trend-test` analysis with equally spaced group scores, weighted linear
  slope and confidence interval, R squared, deviation from linearity when at
  least three groups exist, R golden cases, API tests, frontend panel/result
  view, and documentation.

- Slice 30: Backend significance brackets and stars from post-hoc results. Column
  and Grouped graph params accept explicit `bracket_source` objects discriminated by
  post-hoc analysis key (`tukey-hsd`, `games-howell`, `tamhane-t2`, `fisher-lsd`,
  `holm-sidak`, `dunnett-t3`, `newman-keuls`, `dunnett`, `dunn-posthoc`, and
  Grouped-only `nemenyi`), with explicit nested params and `only_significant`.
  Backend computes brackets and star labels, returns them in `result.brackets`,
  rejects mixing with manual brackets, and skips unavailable comparisons with notes.
  Added base R golden bracket fixture and test, all-method unit coverage, API tests,
  and frontend controls that send explicit source params instead of computing stars
  in TypeScript. Updated graph docs and ADR 0005.

- Slice 31: Post-hoc effect sizes and confidence intervals. Mean-comparison
  post-hoc methods now report Hedges' g and noncentral-t confidence intervals;
  Dunn and Nemenyi report confidence intervals for mean rank differences with
  explicit `confidence_level`. Added Column/Grouped `effect-size` interval graphs
  from `bracket_source` with returned figure axis titles `Hedges' g` and
  `Comparison`, result-table columns and controls, base R golden tests, and
  documentation updates. Effect-size graph source controls hide Alpha, show the
  confidence level and interval bounds in the graph summary and hover text, and
  support choosing the Dunnett control group.

- Slice 32: Mean-rank difference interval graphs. Added Column and Grouped
  `rank-interval` graphs from Dunn and Nemenyi `bracket_source` results, with
  mean-rank difference markers, pointwise or simultaneous confidence-interval
  bars, a zero reference line, interval labels in hover text and the graph
  summary, frontend graph type/source controls, golden and API tests, and docs.

- Slice 33: Repeated-measures two-way ANOVA (mixed design) on Grouped tables.
  Added `app/stats/repeated_measures_two_way_anova.py`,
  `repeated_measures_two_way_anova_models.py`,
  `repeated_measures_two_way_anova_checks.py`, and
  `repeated_measures_two_way_anova_summary.py`; endpoint `POST
  /api/tables/{table_id}/analyses/repeated-measures-two-way-anova`; services
  `table_to_repeated_measures_two_way_anova_input` and
  `repeated_measures_two_way_anova_table`. Factor A (between subjects) comes
  from resolved group headers; Factor B (within subjects) comes from matching
  subcolumn titles; rows within each Factor A group are subjects. Every group
  must contain one column per Factor B level; subject rows with missing or
  non-numeric cells are excluded listwise per group and counted. Reports the
  between-subjects and within-subject ANOVA table (Type I sums of squares
  matching base R `aov(y ~ A * B + Error(subject))`), F, df, p-values, partial
  eta squared, cell summaries, marginal means, residual Shapiro-Wilk, and
  pooled within-group covariance sphericity diagnostics: Mauchly's W/p
  (`stats::mauchly.test(lm(cbind(B...) ~ A))`), Greenhouse-Geisser and
  Huynh-Feldt epsilons with corrected p-values for Factor B and the A x B
  interaction. Golden fixture `backend/tests/golden/repeated_measures_two_way_anova/`
  with base R generator and 10 cases (balanced, unbalanced, alpha change,
  sphericity violation, missing/mixed rows, negative values, zero within error,
  zero between error, single subject per group, three Factor A groups); unit and
  Hypothesis tests in `tests/unit/test_repeated_measures_two_way_anova.py`; API
  tests in `tests/api/test_analyses.py`. Frontend adds
  `RepeatedMeasuresTwoWayAnovaPanel.tsx` and
  `RepeatedMeasuresTwoWayAnovaResultView.tsx`, client types and
  `computeRepeatedMeasuresTwoWayAnova`, rendered on Grouped table pages only.
  Documentation: `docs/stats/repeated-measures-two-way-anova.md`, plus ADR 0004,
  `docs/stats/repeated-measures-anova.md`, `docs/stats/two-way-anova.md`,
  `README.md`, and this log.

- Slice 34: Repeated-measures simple effects (post-hoc tests) on Grouped tables.
  Added `app/stats/repeated_measures_simple_effects.py`,
  `repeated_measures_simple_effects_models.py`,
  `repeated_measures_simple_effects_comparisons.py`,
  `repeated_measures_simple_effects_checks.py`, and
  `repeated_measures_simple_effects_summary.py`; endpoint `POST
  /api/tables/{table_id}/analyses/repeated-measures-simple-effects`; services
  `table_to_repeated_measures_simple_effects_input` and
  `repeated_measures_simple_effects_table`; shared `noncentral_t_interval`
  factored out of `app/stats/posthoc.py`. Uses the same mixed-design layout as
  slice 33 (Factor A group headers between subjects, Factor B subcolumn titles
  within subjects, complete subjects per group, listwise row exclusion). Reports
  Factor B simple main effects within each Factor A group (one-way
  repeated-measures ANOVA matching base R `aov(y ~ condition + Error(subject))`),
  Factor A simple main effects at each Factor B level (between-subjects ANOVA
  matching `aov(y ~ A)`), paired t comparisons of Factor B levels within each
  group (paired Cohen's d_z with noncentral-t CI), and equal-variance t
  comparisons of Factor A groups at each Factor B level (Hedges' g with
  noncentral-t CI). P-values are adjusted within each simple-effect family
  (per Factor A group for paired tests, per Factor B level for unpaired tests)
  with Holm (default), Bonferroni, Benjamini-Hochberg, Benjamini-Krieger-Yekutieli,
  or none; unavailable comparisons are excluded from their family. Params
  `adjustment`, `alpha`, and `confidence_level` are echoed. Golden fixture
  `backend/tests/golden/repeated_measures_simple_effects/` with base R generator
  and 11 cases (balanced 2x3, unbalanced, 3x3 BH, 3x2 Bonferroni, BKY, none,
  alpha/confidence change, missing/mixed rows, negative values, zero within error
  in one group, single subject in one group); unit and Hypothesis tests in
  `tests/unit/test_repeated_measures_simple_effects.py`; API tests in
  `tests/api/test_analyses.py`. Frontend adds
  `RepeatedMeasuresSimpleEffectsPanel.tsx` (adjustment, alpha, confidence-level
  controls) and `RepeatedMeasuresSimpleEffectsResultView.tsx`, client types and
  `computeRepeatedMeasuresSimpleEffects`, rendered on Grouped table pages only.
  Documentation: `docs/stats/repeated-measures-simple-effects.md`, plus ADR 0004,
  `docs/stats/repeated-measures-two-way-anova.md`, `README.md`, and this log.

- Slice 35: Pooled-error option for repeated-measures simple effects.
  Added `error_term` (`separate` default, `pooled`) to
  `RepeatedMeasuresSimpleEffectsParams` and the simple-effects endpoint. Pooled
  mode uses the mixed ANOVA within-subject residual error term for Factor B
  simple effects and paired comparisons, and the combined pooled within-cells
  error term (between-subjects error plus within-subject residual) for Factor A
  simple effects and unpaired comparisons; simple effects and comparison
  formulas, notes, summary, and checklist wording document the selected error
  term. Added `app/stats/repeated_measures_simple_effects_pooled.py`. No new
  endpoint was added. Golden fixture regenerated with R/emmeans: 15 cases (11
  separate plus 4 pooled: balanced 2x3 Holm, unbalanced with Bonferroni, 3x3
  with Benjamini-Hochberg, missing/mixed rows with no adjustment); generator
  uses `aov(y ~ A * B + Error(subject))`, emmeans `joint_tests` and
  `contrast(pairwise)` with explicit pooled degrees of freedom, and checks
  emmeans F against exact mixed-ANOVA sums of squares. Unit tests add pooled
  formulas, effect sizes, unavailable edges, and zero-separate-error handling;
  API tests add pooled recomputation and validation. Frontend adds the
  error-term control and pooled labels/options line in the result view.
  Documentation: `docs/stats/repeated-measures-simple-effects.md`, ADR 0004,
  `README.md`, and this log.

- Slice 36 (repeated-measures post-hoc pairwise tests): Added a separate
  on-demand analysis comparing every pair of conditions in a one-way
  repeated-measures design with paired t tests, p-value adjustment (Holm,
  Bonferroni, Benjamini-Hochberg, Benjamini-Krieger-Yekutieli), per-comparison
  confidence intervals, Cohen's d, group summaries, assumption checklist, and
  plain-language summary. Endpoint `POST /api/tables/{table_id}/analyses/repeated-measures-posthoc`;
  backend modules `app/stats/repeated_measures_posthoc.py`,
  `repeated_measures_posthoc_models.py`, `repeated_measures_posthoc_checks.py`,
  and `repeated_measures_posthoc_summary.py`; frontend adds
  `RepeatedMeasuresPosthocPanel.tsx` and `RepeatedMeasuresPosthocResultView.tsx`
  on Grouped table pages. Golden fixture
  `backend/tests/golden/repeated_measures_posthoc/` with base R `generate.R`,
  committed `expected.json`, and golden test. Documentation:
  `docs/stats/repeated-measures-posthoc.md`, ADR 0004, `README.md`, and this log.

- Slice 38: Simple linear regression and correlation on XY tables. Backend adds
  `app/stats/simple_linear_regression*.py`; endpoint `POST
  /api/tables/{table_id}/analyses/simple-linear-regression`; frontend adds
  `SimpleLinearRegressionPanel.tsx` on XY table pages. Golden fixture
  `backend/tests/golden/simple_linear_regression/` with base R generator and one
  case, including runs-test values. Assumption checks use explicit `alpha`.
  XY graphs add `graph_type = "regression"` with explicit `confidence_level`,
  fitted line, confidence and prediction bands (golden-tested against base R
  `predict`), and a residual subplot; frontend XY graph panel exposes the option.
  Optional explicit `predict_x` adds fitted Y, confidence interval, and prediction
  interval checked against base R `predict`; the panel and result view show them.
  The lack-of-fit test separates pure error from lack of fit when X has replicate
  values, checked against base R `anova(lm(y ~ x), lm(y ~ factor(x)))`, and the
  result view shows its sums of squares, degrees of freedom, mean squares, F, and
  p-value. The golden fixture includes replicated X values.
  Outlier and influence diagnostics report standardized residuals, leverage, and
  Cook's distance per valid pair, checked against base R `rstandard`,
  `hatvalues`, and `cooks.distance`, and shown in the result view. Undefined
  values (zero residual standard error or leverage 1) return `null` with a note.
  Influence guidance flags pairs when |standardized residual| > 2 or Cook's
  distance > `F(0.5; 2, n - 2)` (base R `influence.measures`), echoes both
  thresholds, and lists flagged pairs in the result and graph notes. The
  regression graph now has a standardized residual plot with ±2 threshold lines
  and a Cook's distance plot with its threshold line. The golden fixture checks
  thresholds and flags (including an outlier example) against base R
  `influence.measures`.
  Documentation: `docs/stats/simple-linear-regression.md`, `docs/graphs/xy.md`.

- Slice 39: Multiple linear regression on XY tables with at least two X columns.
  Backend adds `app/stats/multiple_linear_regression*.py`; endpoint `POST
  /api/tables/{table_id}/analyses/multiple-linear-regression`; services expose
  `table_to_multiple_linear_regression_input` and `multiple_linear_regression_table`.
  All X columns are predictors and each Y column is fitted separately with
  listwise row exclusion per Y. Results include the coefficient table (estimate,
  SE, t, p, confidence interval), R squared, adjusted R squared, residual
  standard error, overall F and p-value, residual diagnostics (Shapiro-Wilk and
  runs test), assumption checks, and a plain-language summary. Explicit options
  are `confidence_level` and `alpha`. Constant predictors, collinear predictors,
  and too few complete rows return explicit unavailable notes. Golden fixture
  `backend/tests/golden/multiple_linear_regression/` (two predictors, two Y
  columns, base R `lm`, `confint`, `shapiro.test`, and runs formula) with golden,
  unit, and API tests. Frontend adds `MultipleLinearRegressionPanel.tsx` and
  `MultipleLinearRegressionResultView.tsx`, shown on XY table pages with two or
  more X columns. Documentation: `docs/stats/multiple-linear-regression.md`.
  Review cleanup: shared cell parsing, runs test, and residual assumption-check
  helpers are reused by simple and multiple regression; the XY graph panel is
  hidden on tables with more than one X column because XY graphs require one X.

- Slice 40: One-click nonlinear regression core on XY tables with one X column.
  Backend adds `app/stats/nonlinear_regression*.py` with six equations (linear,
  exponential growth, one-phase decay, Michaelis-Menten, four-parameter logistic,
  Gaussian), deterministic data-based starting values or explicit
  `initial_values`, parameter tables (estimate, SE, t, p, Wald confidence
  interval), R squared, adjusted R squared, residual standard error, residuals,
  a 100-point fitted curve, Shapiro-Wilk and runs diagnostics, assumption checks,
  and plain-language summaries. Explicit options `equation`, `confidence_level`,
  `alpha`, and optional `initial_values` are echoed; failed fits return
  `available = false` with safe-failure notes. Endpoint `POST
  /api/tables/{table_id}/analyses/nonlinear-regression`; services expose
  `table_to_nonlinear_regression_input` and `nonlinear_regression_table`. The XY
  graph family gains a `nonlinear` graph type with an explicit `equation` field
  that draws observed points and the fitted curve. Golden fixture
  `backend/tests/golden/nonlinear_regression/` compares all six equations against
  base R 4.6.2 `nls` and `summary(nls)`, with golden, unit, Hypothesis, and API
  tests. Frontend adds `NonlinearRegressionPanel.tsx`,
  `NonlinearRegressionResultView.tsx`, and equation options, plus a nonlinear
  graph type with an equation selector in `XyGraphPanel.tsx`. Documentation:
  `docs/stats/nonlinear-regression.md`, `docs/graphs/xy.md`.

- Slice 41: Fixed parameters and bounds for nonlinear regression. Added explicit
  `fixed_values` and `bounds` params to the analysis and to nonlinear XY graph
  settings. Fixed parameters are held at their values, have `fixed = true` and
  null uncertainty fields, and do not count as fitted parameters; results add
  `fitted_parameter_count` and use `n - fitted_parameter_count` for residual
  degrees of freedom. Bounds use SciPy's trust-region reflective optimizer;
  explicit starts are validated against bounds, automatic starts outside bounds
  fail safely, and active bounds keep the Wald SE/CI with a note. All-fixed fits
  skip optimization. Golden fixture `backend/tests/golden/nonlinear_regression/`
  now covers fixed parameters, interior bounds, an active bound, fixed plus
  bounds, and all parameters fixed against base R `nls` (reduced formulas and
  `algorithm = "port"`). Frontend adds per-parameter fixed and bound controls to
  `NonlinearRegressionPanel.tsx` and `XyGraphPanel.tsx`, clears them when the
  equation changes, and shows fixed status and fitted parameter count in
  `NonlinearRegressionResultView.tsx`. Documentation:
  `docs/stats/nonlinear-regression.md`, `docs/graphs/xy.md`.

- Slice 42: Shared-parameter global fits for nonlinear regression across Y
  columns. Added optional `shared_parameters` to analysis params with
  validation for unknown names, duplicates, fixed/shared conflicts, and fewer
  than two Y columns (HTTP 422). With shared parameters, `y_results` stays empty
  and results add `global_fit` (joint fit statistics, fixed and shared
  parameters) and `global_y_results` (per-Y counts, unshared parameters, per-Y
  R squared, curve, and diagnostics). Bounds and initial values apply to shared
  and per-Y copies as approved; safe failures return an unavailable global fit
  with notes. Checks add a pooled Shapiro-Wilk normality check. Golden fixture
  `backend/tests/golden/nonlinear_regression/` adds `input_global.csv` and four
  R `nls` global cases. Unit, Hypothesis, API, and golden tests cover shared fits,
  validation, safe failures, bounds, option echo, and column-order invariance.
  Frontend adds a Shared checkbox column to `NonlinearConstraintControls.tsx`,
  includes ordered `shared_parameters` in `NonlinearRegressionPanel.tsx`, and
  renders global and per-Y results in `NonlinearRegressionResultView.tsx`.
  Documentation: `docs/stats/nonlinear-regression.md`.

- Slice 43: XY graph support for shared-parameter global nonlinear fits. The
  global fit core is separated from the analysis result wrapper so graphs reuse
  the same calculation without analysis checks. `XyGraphParams` adds optional
  `shared_parameters` with analysis-equivalent validation and settings
  persistence; separate nonlinear graphs still require one Y column, while
  shared fits require at least two. Global nonlinear graphs draw one fitted
  curve and its observed points per Y column in table order, use
  `Fitted <Y title>: <equation label>` curve names, share the single explicit
  style, and report joint failure notes on every Y series. Frontend
  `XyGraphPanel.tsx` adds shared controls, clears them on equation change, sends
  and restores ordered `shared_parameters`, and shows them in the options line.
  Golden test compares plotted curves and points against the R `nls` global
  fixture curves; unit, API, and settings tests cover traces, counts, notes,
  failures, validation, recomputation, and JSON safety. Documentation:
  `docs/graphs/xy.md`, `docs/stats/nonlinear-regression.md`.

- Slice 48: Nonlinear model comparison with explicit model specifications and
  options. Added `POST /api/tables/{table_id}/analyses/nonlinear-model-comparison`
  with required `model_a` and `model_b` specs, explicit `nested` relation
  (`none`, `a_in_b`, `b_in_a`), shared `weight_by`, `confidence_level`, and
  `alpha`. Each Y column is compared separately. Results report both model fits
  (parameter tables, weighted RSS, R squared, residual SE, AIC and AICc matching
  base R `AIC(fit)` convention), AICc differences, Akaike weights, preferred
  model, nested extra sum-of-squares F test, counts, assumption checks, notes, and
  summary. Added R golden fixture `backend/tests/golden/nonlinear_model_comparison/`
  with seven cases (nested directions, non-nested, bounded/fixed, weighted, AICc
  unavailable, multiple Y), unit/Hypothesis tests, API tests, frontend
  `NonlinearModelComparisonPanel.tsx` and result view with equation, initial,
  fixed, bound, nested, weighting, confidence, and alpha controls, and
  documentation `docs/stats/nonlinear-model-comparison.md`.

- Slice 49: Global nonlinear model comparison with shared parameters across Y
  columns. Added `POST
  /api/tables/{table_id}/analyses/global-nonlinear-model-comparison` with
  required model specifications (`equation`, required `shared_parameters` list
  that may be empty, optional `initial_values`, `fixed_values`, `bounds`),
  explicit `nested` relation, shared `weight_by`, `confidence_level`, and
  `alpha`. Requires an XY table with one X column and at least two Y columns.
  Fits both models jointly across Y columns by pooled weighted least squares,
  computes `P = shared free + per-Y free * Y count`, `df = N - P`, covariance
  `inv(J'J) * WRSS / df`, pooled R squared/residual SE, AIC/AICc via the base R
  `AIC(fit)` convention, AICc comparison, and nested extra sum-of-squares F
  test. Results report shared/fixed and per-Y parameter tables, per-Y counts
  and diagnostics, per-Y and pooled assumption checks, notes, and summary.
  Added R golden fixture
  `backend/tests/golden/global_nonlinear_model_comparison/` with seven cases
  (shared versus separate slopes both nested directions, non-nested different
  equations, bounded/fixed, weighted with excluded rows, missing pairs, AICc
  unavailable), unit tests, API tests, frontend
  `GlobalNonlinearModelComparisonPanel.tsx` and result view with equation,
  shared/fixed/initial/bound, nested, weighting, confidence, and alpha
  controls, and documentation
  `docs/stats/global-nonlinear-model-comparison.md`.

- Slice 47: Weighted nonlinear regression with explicit `weight_by` choices
  (`none`, `inverse_y`, `inverse_y_squared`, `inverse_x_squared`) on separate
  and global fits and nonlinear XY graphs. Rows with undefined or non-positive
  weights are excluded and counted in `weighted_out_pairs`; fits add a note.
  Weighted fits use `sum(w_i e_i^2)` minimization, weighted covariance
  `s^2 inv(J_w' J_w)`, weighted R squared and residual standard error, weighted
  diagnostics residuals, and raw residual points with weighted standardized
  residuals. Confidence bands and interpolation intervals use the weighted
  covariance. `NonlinearRegressionParams` and `XyGraphParams` echo `weight_by`;
  settings persist it and panels add an explicit selector and excluded-row
  count. R golden fixture adds weighted separate cases (including a two-root
  Gaussian case and an `inverse_x_squared` case with an excluded row) and a
  weighted global case using `nls(..., weights = w)`, weighted `vcov`, and
  weighted formulas. Unit, API, settings, graph, and golden tests cover weights,
  exclusions, validation, interpolation, graph notes, and JSON safety.
  Documentation: `docs/stats/nonlinear-regression.md`, `docs/graphs/xy.md`,
  `docs/adr/0005-graph-specs.md`.

- Slice 46: Nonlinear interpolation of unknown X values with delta-method
  confidence intervals. `NonlinearRegressionParams` and `XyGraphParams` add explicit
  `interpolation_y` target lists (up to 20 finite values, echoed in params). Fits
  solve `curve(X) = target_y` over the observed X range with a 1001-point scan,
  exact hits, and `brentq` refinement, return multiple roots in ascending X order,
  and add delta-method intervals `x +/- t * sqrt(g' C g) / |df/dx|`; intervals are
  omitted when covariance is missing, slope is zero, or the value is non-finite.
  Separate fit results and global per-Y results add `interpolations`; global fits use
  the joint parameter vector and covariance. Nonlinear XY graphs draw fixed-`x`
  markers at `(x, target_y)` with horizontal confidence interval bars and named
  traces. R golden fixture adds interpolation targets (including two roots and
  all-fixed no-interval case) with `nls`, `vcov`, `uniroot`, and `qt`; unit, API,
  settings, and golden tests cover roots, intervals, multiple roots, validation,
  trace order, styles, and JSON safety. Frontend panels accept comma-separated
  targets and result views show interpolation tables. Documentation:
  `docs/stats/nonlinear-regression.md`, `docs/graphs/xy.md`,
  `docs/adr/0005-graph-specs.md`.

- Slice 45: Per-series colors and marker shapes for XY graphs. `XyGraphStyle` adds
  explicit `series_styles` entries with `color` and `point_shape`, validated and
  echoed; an empty list uses the shared style, entries apply in Y-column order, and
  short lists repeat. Scatter and line graphs use the resolved style per series, and
  shared nonlinear graphs use it for each Y's band, curve, points, and residual trace.
  `XyGraphPanel.tsx` adds per-series color and shape controls with reset-to-shared;
  settings persistence reuses the existing XY settings flow. Unit, API, settings, and
  global nonlinear golden tests cover validation, order, repetition, single-series
  fallback, settings roundtrip, and trace colors/shapes. Documentation:
  `docs/graphs/xy.md`, `docs/adr/0005-graph-specs.md`.

- Slice 44: Nonlinear confidence bands and residual plots for separate and
  shared-parameter fits. Results add `confidence_band` (delta method from the
  fit covariance and central-difference gradient) and `residual_points`
  (observed X, fitted value, residual, and standardized residual) to separate
  fit results and global per-Y results. All-fixed and singular-covariance fits
  omit bands with a note. XY nonlinear graphs draw a confidence band plus a
  standardized residual panel for separate fits, and per-Y bands plus one
  residual panel per Y for global fits, with zero and `±2` threshold lines.
  Golden fixture `backend/tests/golden/nonlinear_regression/` computes band
  limits and residual points in base R from `nls` covariance for all separate
  and global cases; golden graph tests compare band and residual traces and
  panel axes. Unit, API, and golden tests cover bands, confidence-level width,
  residual order, poorly determined fits, all-fixed fits, trace order, layout,
  recomputation, and JSON safety. Frontend options text describes bands and
  residual panels. Documentation: `docs/stats/nonlinear-regression.md`,
  `docs/graphs/xy.md`.

- Slice 50: Result plots for global nonlinear fits and model comparisons. The
  global nonlinear regression result adds `global_plot`, a backend-built Plotly
  figure with one panel per Y column showing observed points, fitted curve, and
  confidence band. Both nonlinear model comparison results add `plot`, a figure
  with one panel per Y column showing observed points and both fitted model
  curves (model A and model B). Comparison results add per-Y `observations`
  once per Y column and per-model `curve` points (100 grid points over observed X), matching
  the existing global fit curve fields. Figures are attached in the analysis
  services and rendered in the result views with `PlotlyChart`. R golden
  fixtures now emit observations and predicted curves from `nls` for both
  comparisons; golden tests compare result fields and plot traces against R
  values, with unit and API tests for plots, partial failures, and JSON safety.
  Documentation: `docs/stats/nonlinear-regression.md`,
  `docs/stats/nonlinear-model-comparison.md`,
  `docs/stats/global-nonlinear-model-comparison.md`.

### Phase 3 — Nonlinear residual plots (slice 51)

- Added `residual_points` to nonlinear model comparison fit results and to
global comparison per-Y results. Nonlinear regression fits already exposed
them. Each point holds observed `x`, `fitted`, raw `residual`, and
`standardized_residual`.
- Added `backend/app/graphs/nonlinear_residual_plots.py`, which builds
Plotly figures in Python. Each Y column gets one row with two panels:
standardized residuals against X and against fitted values, with a dashed zero
line. Model comparison plots overlay model A and model B in the same two panels
with their curve colors. Failed models are omitted. Results carry the figure in
`residual_plot`; the service layer attaches it like the fit plots.
- R golden generators for both comparison fixtures now emit residual points from
`nls` fitted values, raw residuals, weights, and residual standard error, and
the regenerated `expected.json` files are checked by golden tests for fields,
curves, and residual plot traces. Nonlinear regression golden tests also check
the residual plot traces against R values. Unit and API tests cover trace
structure, colors, legend, failed-model omission, `null` plots, and option
echo.
- Frontend result views render the residual figure with `PlotlyChart`, and
`client.ts` types include `residual_plot` and `residual_points`. Docs updated:
`docs/stats/nonlinear-regression.md`, `docs/stats/nonlinear-model-comparison.md`,
`docs/stats/global-nonlinear-model-comparison.md`.

### Phase 3 — Simple linear regression residual plots (slice 52)

- Moved the shared two-panel residual plot builder from
`backend/app/graphs/nonlinear_residual_plots.py` to
`backend/app/graphs/residual_plots.py`. Nonlinear fit and comparison builders
keep their names, and the simple linear builder adds `residual_plot` to simple
linear regression and correlation results.
- Added `ResidualPoint` to `backend/app/stats/common.py` with an optional
`standardized_residual`; `NonlinearResidualPoint` stays as an alias. Simple
linear results now carry `residual_points` with observed X, fitted value, raw
residual, and the existing influence `rstandard` value. Points with an
undefined standardized residual are omitted from the plot.
- R golden generator emits residual points from `fitted`, `residuals`, and
`rstandard`; the golden test checks the point fields and the residual plot
traces and layout. Shared residual plot layout checks live in
`backend/tests/golden/residual_plot_checks.py`. Unit and API tests cover the
simple linear residual plot and endpoint.
- Frontend `client.ts` types and `SimpleLinearRegressionResultView` render the
residual figure with `PlotlyChart`. Docs updated:
`docs/stats/simple-linear-regression.md`.

### Phase 3 — Multiple linear regression residual plots (slice 54)

- Extended `MultipleLinearFit` and `MultipleLinearRegressionYResult` with
`residual_points`: `fitted`, predictor `leverage` from the existing SVD
(`hatvalues`), raw `residual`, and `standardized_residual` (`rstandard`:
residual divided by `s * sqrt(1 - h)`, `null` when residual SE is zero or
leverage is 1). Results add `residual_plot`, built in Python and attached in
`services/analyses.py`.
- Extended the shared residual plot builder in
`backend/app/graphs/residual_plots.py` so the first panel can use a different
label, axis title, and hover label. The new
`build_multiple_linear_residual_plot` uses a 2 × 2 block per Y column:
residual vs leverage, residual vs fitted, residual vs order, and normal Q-Q.
- R golden generator emits `residual_points` from `fitted`, `hatvalues`,
`residuals`, and `rstandard`, and emits `residual_order` and `normal_qq` from
base R `qnorm(ppoints)`. The golden test checks the point values and uses the
shared residual plot checks for traces and layout. Unit and API tests cover the
leverage panel, null standardized residuals, order gaps, and option echo.
- Frontend `client.ts` types and `MultipleLinearRegressionResultView` render the
residual figure with `PlotlyChart`. Docs updated:
`docs/stats/multiple-linear-regression.md`.

### Phase 3 — Multiple linear regression influence and collinearity (slice 55)

- Added per-Y influence diagnostics to multiple linear regression. Each residual
  point now has Cook's distance (`rstandard^2 * h / ((k + 1) * (1 - h))`), a
  standardized-residual flag at `|rstandard| > 2`, and a Cook's flag against
  `F(0.5; k + 1, residual df)`. Results add `influence` with thresholds,
  availability, and a note listing flagged pair numbers. Values are null when
  residual SE is zero or leverage is 1.
- Added predictor VIF (`1 / (1 - R_j^2)`) from the existing scaled SVD, with
  coefficients carrying `vif` and results echoing the fixed screening threshold
  `vif_threshold = 5`. Added one collinearity assumption check per Y (`passed`
  when all VIF <= 5, `warning` above 5, `not_applicable` when unavailable).
  Diagnostics use each Y column's own complete rows.
- R golden generator now emits Cook's distances, VIF from base R auxiliary
  regressions, `influence.measures` flags, and an outlier example with the first
  Y raised by 5. Regenerated `expected.json`; golden, unit, and API tests cover
  values, flags, thresholds, VIF scaling and per-Y rows, constant Y, unavailable
  fits, and endpoint fields.
- Frontend `client.ts` types and `MultipleLinearRegressionResultView` add a VIF
  column to the coefficient table and replace the residuals table with a
  combined residuals and influence table, thresholds, and note. Docs updated:
  `docs/stats/multiple-linear-regression.md`.

### Phase 3 — Residual order and normal Q-Q plots (slice 53)

- Extended the shared residual plot builder in
`backend/app/graphs/residual_plots.py` so each Y column gets a 2 × 2 block:
residual vs X, residual vs fitted, residual vs order, and normal Q-Q. The
three residual panels keep dashed zero lines; the Q-Q panel adds a dashed
`y = x` line. Order uses fitted-point positions, so skipped null standardized
residuals leave gaps. Normal Q-Q uses R `qnorm(ppoints(m))` conventions
(`a = 3/8` for `m <= 10`, else `a = 1/2`).
- R golden generators for simple linear regression, nonlinear regression
(separate and global), nonlinear model comparison, and global nonlinear model
comparison now emit `residual_order` and `normal_qq` coordinates from base R
`qnorm(ppoints)`. Shared golden checks compare those trace values, and the
layout helper checks all four panels and matched Y axes.
- Unit tests cover the R `ppoints` rule, order gaps, sorted Q-Q points, trace
order, colors, failed-model omission, and null plots. API tests check the new
panel and trace counts. Result views update their residual plot caption.
- Docs updated: `docs/stats/simple-linear-regression.md`,
`docs/stats/nonlinear-regression.md`,
`docs/stats/nonlinear-model-comparison.md`, and
`docs/stats/global-nonlinear-model-comparison.md`.

### Phase 3 — Analysis figure and diagnostic table exports (slice 56)

- Added `backend/app/services/exports.py` and `backend/app/api/exports.py` with
  `POST /api/exports/figure` and `POST /api/exports/table`. Figure export reuses
  `render_graph_export` with the displayed `FigurePayload`, `GraphExportParams`,
  filename sanitization, and echoed response headers. Table export produces RFC
  4180 UTF-8 CSV with full numeric precision, null cells as empty strings, booleans
  as `true`/`false`, formula-safe text cells, validation limits, and sanitized
  filenames. Shared export headers now also serve graph exports.
- Added analysis figure export controls under figures in the simple linear
  regression, multiple linear regression, nonlinear regression, nonlinear model
  comparison, global nonlinear model comparison, and repeated-measures mixed-model
  result views. Added CSV export buttons for diagnostic tables: simple linear
  influence, multiple linear residuals and influence per Y, nonlinear residuals,
  and mixed-model residuals and influence. Analysis figure controls use fixed
  built-in defaults and do not reuse saved graph export defaults.
- Refactored shared export draft validation and download helpers into
  `frontend/src/tables/exportParams.ts`, reused by `GraphExportControls` and the new
  `AnalysisFigureExportControls`; added `AnalysisTableExportButton` and client
  helpers in `client.ts`.
- Tests: CSV unit tests and export API tests cover formats, headers, validation,
  503 renderer failure, and authentication; existing graph export tests still pass.
  Browser check verified figure export controls, diagnostic CSV button, successful
  exports, and no console errors.
- Docs updated: `docs/graphs/export.md`.

### Phase 3 — Saved analyses and pinned result cards (slice 57)

- Added the `saved_analyses` table (migration `0006_saved_analyses`) with table ownership,
  analysis key, title, resolved params, deferred result snapshot, summary, table content
  fingerprint, pin state, and timestamps. Cascade delete follows the table. Each table allows
  at most 50 saved analyses.
- Added `backend/app/services/analysis_registry.py`, mapping every analysis key to its label,
  params model, and existing service runner. Save and recompute requests always validate params
  and compute on the server from the current table; client result data is never stored.
- Added saved-analysis routes for list, create, detail, title/pin update, recompute, and delete.
  Lists return summaries without result/params, put pinned cards first, and mark `stale` when
  the table content fingerprint changes. Stale results keep their snapshot until recompute;
  failed recomputes return 422 and keep the previous snapshot.
- Added frontend client calls, a shared `SaveAnalysisControl`, saved/pinned cards section with
  expand, rename, pin/unpin, recompute, and delete actions, and a key-to-result-view registry.
  Save controls are wired into every analysis panel. Every backend analysis key has a full
  saved-card result view, including one-sample and ROUT results.
- Added table-level bulk stale recompute: `POST
  /api/tables/{table_id}/saved-analyses/recompute-stale` starts a background job for all stale
  saved analyses and returns 202. `GET` on the same path reports progress and finished item
  status, changed top-level result sections, previous and new summaries, and keeps the old
  snapshot for failed items. The saved section shows a button when stale cards exist, polls
  progress, and shows a summary of changed, unchanged, and failed results after the job ends.
  Job state is stored in `saved_analysis_recompute_jobs` (migration `0009_recompute_jobs`) and
  runs on a small app-level thread pool; see ADR 0009. The worker copies the table state
  when the job starts, so edits made during the run leave recomputed results stale against
  the current table. Saved analyses now carry an integer `version` column (migration
  `0010_saved_analysis_version`) that changes on edits, single recomputes, and undo; the
  bulk worker writes only when the version still matches the job start, so concurrent
  changes or deletes are not overwritten; those items are reported as skipped, not
  failed, with a `skip_reason` of `changed` or `deleted`, and the job records a `skipped`
  count (migration `0012_recompute_job_skipped`). Failed and changed skipped items in the
  summary have a Recompute button for a single saved analysis.
  Undo uses the same version check and skips saved
  analyses changed after the bulk job. Bulk jobs store a `claimed` flag (migration
  `0011_recompute_job_claims`); the start request claims atomically and a worker must claim
  the job before running, so two workers cannot run one table job at once. On backend
  startup, any job left in the `running`
  state is marked `failed` with an interrupted message, so a restart cannot leave polling
  and undo blocked. If the executor rejects a worker submission, the start request marks
  the job `failed` with the error message.
- Added cancel for a running bulk stale recompute job: `POST
  /api/tables/{table_id}/saved-analyses/recompute-stale/cancel` sets `cancel_requested`
  (migration `0013_recompute_job_cancel`). The worker stops before the next saved analysis
  and marks the job `cancelled`, keeping committed progress and the partial undo batch.
  The saved section shows a Cancel button while the job runs and a cancelled summary.
- Added one-click undo for bulk stale recompute: `POST
  /api/tables/{table_id}/saved-analyses/recompute-stale/undo` restores the previous result,
  summary, and fingerprint stored in `saved_analysis_recompute_batches` (migration
  `0007_saved_recompute_batches`). The bulk response includes `undo_available`; the summary
  shows an “Undo recompute” button and reports the restored and skipped counts. A failed
  recompute item was not changed, so it is not stored in the undo batch.
- Changed staleness to use an input fingerprint per saved analysis (migration
  `0008_input_fingerprints` backfills existing rows). Two-group comparisons read only the
  rows of their selected groups, so edits to unrelated columns do not mark them stale; all
  other analyses still read every row. Column headers remain in every fingerprint.

- Tests: unit tests for the registry and fingerprint; API tests for CRUD, staleness, recompute,
  failed recompute, background bulk recompute progress, undo, pinned order, validation,
  limits, cascade delete, authentication, and multi-user ownership. With
  `REFRACT_TEST_DATABASE_URL` set, the analyses, project, table, auth, graph-settings, graph,
  graph-export, health, analysis-export, acceptance, migration, SPA, and saved-analysis API
  modules run on both SQLite and Postgres, plus Postgres-specific simultaneous-request tests. Docs: ADR 0008, ADR 0009, and ADR 0004 update.

### Phase 3 — Process-pool analysis execution and result cache (slice 58)

- Added `backend/app/jobs/analysis_pool.py` with lazy spawned workers, a hard
  per-analysis timeout, a per-worker memory limit, worker replacement after timeout
  or crash, and clear timeout/worker/memory failures.
- Added `backend/app/jobs/analysis_executor.py` and the `analysis_cache` table
  (migration `0014_analysis_cache`). Successful results are stored as JSON under a
  SHA-256 key built from the analysis key, resolved params, table id and name, and
  the analysis input fingerprint. Cache hits update the last-used time. Entries
  above the configured limit are evicted least-recently-used first.
- Analysis API routes and saved-analysis create, single recompute, and bulk
  recompute paths now run through the executor. Existing response shapes stay the
  same. Timeouts return 504; memory or worker failures return 503; input errors
  still return 422.
- Added explicit settings `ANALYSIS_POOL_WORKERS=2`, `ANALYSIS_TIMEOUT_SECONDS=60`,
  `ANALYSIS_MEMORY_LIMIT_MB=1024`, and `ANALYSIS_CACHE_MAX_ENTRIES=500`.
  See ADR 0010.
- Tests cover child-process execution, timeout replacement, memory-limit failure,
  cache keys, cache hits, cache eviction, typed errors, API timeout/cache behavior,
  and migrations on SQLite and Postgres.

## Next

1. Phase 2 is complete through slice 37, and Phase 3 is in progress. Phase 3
   analyses are complete through slice 50: simple linear regression and
   correlation, multiple linear regression, nonlinear regression, fixed values
   and bounds, shared-parameter global fits, XY graph support for global fits,
   confidence bands and residual plots, per-series XY styles, interpolation,
   weighting, model comparison, and result plots. Residual plots and regression
   diagnostics are complete through slice 55, and Deming regression is complete in
   slice 61.
2. Cross-cutting work is complete through slice 60: figure and diagnostic table
   exports (slice 56), saved analyses with pinned result cards (slice 57),
   process-pool analysis execution with a result cache (slice 58), async
   analysis jobs with SSE progress (slice 59), and graph analyses and exports
   through the executor (slice 60).
3. Phase 3 is complete through slice 68: Deming regression (slice 61), comparing
   slopes and intercepts (slice 62), 20 nonlinear equations (slice 63),
   nonlinear prediction bands (slice 64), nonlinear profile-likelihood confidence
   intervals (slice 65), ROUT robust nonlinear fitting with outlier removal
   (slice 66), nonlinear parameter comparison between two datasets (slice 67),
   and user-defined equations through the safe evaluator (slice 68).
4. Phase 4 is complete: parts-of-whole tables with pie/donut graphs, ROC curves, and Bland-Altman plots. Phase 5 is in progress: the Multiple variables table kind, logistic regression, calculated columns, table subsets, table reshape, table value reshape, principal component analysis, and N-way ANOVA are complete.
5. Track Mean/SD/N summary-statistic entry as a later product slice.

## Known issues / follow-ups

- No login rate limiting or account lockout yet in `multi_user` mode.
- `single_user` mode is unauthenticated; it binds to `127.0.0.1` in compose and logs a
  warning, but does not block non-local clients if the bind is changed.
- Multi-user Postgres API behavior is covered for projects, tables, auth, graph settings,
  and saved analyses; the remaining API test modules still use SQLite in pytest.
- Grid chosen (Glide Data Grid, ADR 0002). Table editing, Column descriptive
  statistics, one-sample t/Wilcoxon tests, two-group comparisons, multiple t tests with
  FDR/Bonferroni adjustment, one-way/repeated-measures/two-way/mixed ANOVA,
  Kruskal-Wallis, Friedman, Nemenyi, post-hoc comparisons, simple and multiple linear
  regression, Deming regression, nonlinear curve fitting and model comparison, and
  graphs for Column
  (dot/bar/box/violin/QQ/histogram), XY (scatter/line/nonlinear), Grouped (bar), and
  Volcano tables work. Saved analyses, async analysis jobs, process-pool execution,
  and content-hash result caching are implemented. Graph core/style settings and
  export defaults persist per table. Table write concurrency is last-write-wins (no
  version token yet). Transient analysis results and unsaved graph output are not
  persisted; saved analyses keep their inputs and results. Replicate entry uses
  side-by-side subcolumns; a Mean/SD/N summary-entry table mode is a tracked
  follow-up. Remaining analyses and graphs come from the roadmap.
- Kolmogorov-Smirnov p-values use fitted mean/SD without Lilliefors correction (matches
  R/SciPy; documented in `docs/stats/descriptive.md`). Shapiro-Wilk p-values for
  `n > 5000` rely on SciPy's asymptotic approximation.
- One-sample/Wilcoxon edge-case conventions and R differences are documented in
  `docs/stats/one-sample.md` (Hodges-Lehmann with ties, tiny-sample exact CI,
  constant/zero-variance columns). ROUT supports the constant model (`K = 1`) only and
  treats zero robust spread as unavailable; see `docs/stats/rout.md`. Two-group
  conventions and R differences (Mann-Whitney tied exact/asymptotic CI, KS asymptotic
  formula with ties, paired pooled-group rejection) are documented in
  `docs/stats/two-group.md`. Multiple-t-test conventions (unavailable comparisons
  excluded from the adjustment family, unadjusted CIs, BKY two-stage adaptive adjusted
  p-values) are documented in `docs/stats/multiple-t-tests.md`; volcano plot point,
  threshold, and p = 0 floor conventions are documented in `docs/graphs/volcano.md`.
  One-way ANOVA conventions (minimum two values per group, Welch descriptive eta
  squared with omega squared null, Bartlett's test reference for Welch) are documented
  in `docs/stats/one-way-anova.md`. Kruskal-Wallis conventions (minimum one value per
  group, all-tied unavailable, asymptotic chi-square p with small-group warning,
  tie-corrected rank epsilon squared, descriptive Shapiro-Wilk field, deferred
  post-hoc comparisons) are documented in `docs/stats/kruskal-wallis.md`.   Friedman conventions (Grouped tables only, one column per treatment, listwise row exclusion,
  two-treatment sign-test equivalence, all-tied and single-block unavailability,
  asymptotic chi-square p with small-block warning, Kendall's W) are documented in
  `docs/stats/friedman.md`. Nemenyi conventions (Grouped tables only, one column per
  treatment, listwise row exclusion, all-pairs comparisons, standard formula without
  tie correction, studentized range p-values with infinite df, at least two groups
  and two complete rows) are documented in `docs/stats/nemenyi.md`. Dunn post-hoc
  conventions (tie-corrected average-rank standard error, unavailable comparisons
  excluded from the adjustment family, Holm default, no confidence intervals) are
  documented in `docs/stats/dunn.md`. Tukey HSD and Games-Howell conventions
  (minimum two values per group, family-wise studentized range p-values,
  unavailable zero-variance cases, and SciPy/R quantile differences) are documented
  in `docs/stats/tukey-hsd.md` and `docs/stats/games-howell.md`; Games-Howell uses
  pair-specific Welch degrees of freedom and unpooled standard errors. Dunnett
  conventions (explicit zero-based control group index, treatment minus control,
  pooled MSE, deterministic quadrature versus R multcomp's randomized integration
  tolerance, two-sided only) are documented in `docs/stats/dunnett.md`. Tamhane
  T2 conventions (pairwise Welch df, signed t, Dunn-Sidak over all `k (k - 1) / 2`
  pairs including unavailable ones, pairwise Sidak-t intervals, no raw p-value)
  are documented in `docs/stats/tamhane-t2.md`. Holm-Sidak conventions (pairwise Welch df, signed t, Holm-Sidak
  step-down p-values over all `k (k - 1) / 2` pairs including unavailable ones,
  pairwise Sidak-t confidence intervals, Welch standard errors) are documented
  in `docs/stats/holm-sidak.md`. Dunnett T3 conventions (pairwise Welch df,
  signed t, studentized maximum modulus p-values and simultaneous intervals
  over all `k (k - 1) / 2` pairs including unavailable ones, Welch standard
  errors) are documented in `docs/stats/dunnett-t3.md`. Newman-Keuls conventions
  (pooled within-group variance, studentized range p-values and simultaneous
  intervals using each pair's span, unequal sample sizes via harmonic mean)
  are documented in `docs/stats/newman-keuls.md`. Trend-test conventions
  (equally spaced group scores, pooled MSE, weighted linear slope and
  deviation-from-linearity F test, minimum three groups for linearity)   are documented in `docs/stats/trend-test.md`. Repeated-measures ANOVA
  conventions (Grouped tables only, one column per condition, listwise complete
  subjects, Mauchly/Greenhouse-Geisser/Huynh-Feldt diagnostics, two-condition
  paired-t equivalence, zero error variance and insufficient-sphericity
  unavailability, no mixed-model missing-data handling) are documented in
  `docs/stats/repeated-measures-anova.md`. Repeated-measures two-way ANOVA
  conventions (Grouped tables only, Factor A from group headers, Factor B from
  matching subcolumn titles, one column per Factor B level per group, listwise
  complete subjects per Factor A group, model-based sums of squares matching
  base R `aov(y ~ A * B + Error(subject))`, pooled within-group covariance
  sphericity diagnostics with mixed-design Huynh-Feldt, zero error variance
  unavailability, no mixed-model missing-data handling) are documented in
  `docs/stats/repeated-measures-two-way-anova.md`. Repeated-measures simple-effects
  conventions (per-family Holm/Bonferroni/BH/BKY/none adjustment excluding
  unavailable comparisons, separate or pooled mixed-ANOVA error terms, paired
  d_z / pooled d and Hedges' g with noncentral-t intervals, sphericity assumed
  without recomputation, equal variances assumed) are documented in
  `docs/stats/repeated-measures-simple-effects.md`. Repeated-measures post-hoc
  conventions (Grouped tables only, one column per condition, pairwise deletion
  per comparison, paired t tests, Holm/Bonferroni/BH/BKY adjustment excluding
  unavailable comparisons, per-comparison unadjusted confidence intervals,
  Cohen's d) are documented in `docs/stats/repeated-measures-posthoc.md`.
- Column graph conventions and limitations (backend-computed violin KDE, fixed Scott
  bandwidth, no jitter, full Plotly.js bundle) are documented in `docs/graphs/column.md`.
- `fitting` is reserved for later phases; `jobs` holds the analysis process pool, executor, job manager, and saved-analysis recompute. Remaining analyses and graphs come from the roadmap.

- Slice 37 (repeated-measures mixed model): Added random-intercept mixed model
  for missing repeated measures. Endpoint
  `POST /api/tables/{table_id}/analyses/repeated-measures-mixed-model`; backend
  modules `app/stats/repeated_measures_mixed_model*.py`. The result includes the
  likelihood-ratio test, variance components, estimated marginal means with
  standard errors and tests, pairwise contrasts with Holm or Bonferroni
  adjustment and confidence intervals,   residuals, per-subject influence checks (Cook's distance and largest standardized
  residual), conditional residuals, subject random effects (BLUPs), residual normality
  (Shapiro-Wilk), residual variance by condition (Bartlett), and missing-data patterns
  by subject and condition. A residual plot is
  built in Python as a Plotly figure. Golden fixture
  `backend/tests/golden/repeated_measures_mixed_model/` covers the LRT, variances,
  EMMs, contrasts, conditional residuals, BLUPs, normality, and homogeneity against
  R `nlme`; frontend panel and result view show the results, residual plot, and
  influence table. Golden, unit, Hypothesis, API tests pass; ruff and mypy pass.

### Phase 3 — Async analysis jobs and SSE (slice 59)

- Added an in-memory `AnalysisJobManager` with queued, running, completed, and failed
  states. Finished jobs expire after `ANALYSIS_JOB_TTL_SECONDS=600`; the store keeps
  at most `ANALYSIS_JOB_MAX_JOBS=500` jobs, evicts the oldest finished job, and
  rejects a new job with 503 when all jobs are running. Jobs are owner-scoped and
  lost on restart. Each job freezes its table snapshot at creation.
- Added async routes: `POST /api/tables/{table_id}/analysis-jobs` (202),
  `GET /api/analysis-jobs/{job_id}`, `GET /api/analysis-jobs/{job_id}/result`, and
  `GET /api/analysis-jobs/{job_id}/events` (SSE `status` events, then one `result`
  or `error` event). Validation errors return 422 at creation; data errors, timeout,
  and memory or worker failures map to 422, 504, and 503 in the job result and SSE
  error event. Sync analysis routes and saved-analysis paths are unchanged.
- Added `frontend/src/api/http.ts` for shared fetch helpers and
  `frontend/src/api/analysisJobs.ts` for job creation, SSE listening, and status
  polling fallback. All 30 analysis `compute*` helpers in `client.ts` now use it
  with the same signatures. Cancellation is deferred; a client disconnect does not
  cancel a running job.
- Updated ADR 0010, README, and `.env.example`. Unit and API tests cover the manager
  and routes; frontend lint and build pass.



### Phase 3 — Graph analyses through the executor (slice 60)

- Moved Column, Grouped, and Volcano graph analyses and their exports through
  `AnalysisExecutor`. Column graphs run one descriptive analysis and an optional
  post-hoc source analysis. Grouped graphs run one pooled-group descriptive
  analysis per group and an optional post-hoc source analysis. Volcano graphs run
  one multiple-t-tests analysis. Results use the existing analysis cache.
- Changed the pure graph builders to take precomputed analysis results. XY
  regression and nonlinear fitting stay in the graph builder.
- Graph and export routes now map analysis input errors to 422, timeouts to 504,
  and memory or worker failures to 503.
- Added graph API tests for worker execution, cache reuse, per-group grouped
  calls, bracket sources, exports, timeout, and memory failure. Updated unit and
  golden graph tests for the precomputed-result builders. Updated ADR 0005,
  ADR 0010, and the Column, Grouped, Volcano, and export docs.


### Phase 3 — Deming regression (slice 61)

- Added unweighted Deming regression for XY tables with exactly one X and one Y
  column. The explicit `error_variance_ratio` is Y error variance divided by X
  error variance and defaults to 1.0. Results echo the confidence level, alpha,
  and ratio. Standard errors and confidence intervals use leave-one-out jackknife
  estimates. Results include assumption checks on
  vertical residuals and a plain-language summary.
- Added `POST /api/tables/{table_id}/analyses/deming-regression`, registered the
  analysis for saved analyses and async jobs, and added the Deming regression
  panel and result view on XY tables with one X and one Y column.
- Added R golden fixture `backend/tests/golden/deming_regression/` checked against
  `mcr` 1.3.3.1 `mcreg` with Deming regression and jackknife intervals. Added unit
  and API tests for reference values, error variance ratios, negative slopes,
  missing and non-numeric rows, unavailable cases, validation, worker execution,
  and saved analyses. Updated ADR 0004, README, and `docs/stats/deming-regression.md`.

### Phase 3 — Compare slopes and intercepts (slice 62)

- Added `compare-slopes-intercepts` for XY tables with exactly one X and exactly two
  Y columns. The explicit `alpha` parameter controls the residual assumption checks.
  Separate, parallel, and common ordinary least-squares models give two extra
  sum-of-squares F tests: slopes (separate vs parallel) and intercepts (parallel vs
  common). Both tests are always returned, and the intercept test carries the note
  that it assumes equal slopes. Results include per-column fits, pair counts,
  residual diagnostics, the parallel fit, unavailable notes, and a summary.
- Added `POST /api/tables/{table_id}/analyses/compare-slopes-intercepts`, registered
  saved analyses and async jobs, and added the panel and result view for XY tables
  with one X and two Y columns.
- Added base R golden fixture `backend/tests/golden/compare_slopes_intercepts/`
  using `lm` and `anova`, plus unit and API tests for equal and unequal slopes,
  intercepts, missing and non-numeric rows, unavailable cases, perfect fits,
  validation, worker execution, and saved analyses. Updated README,
  `docs/stats/compare-slopes-intercepts.md`, and ADR 0004.

### Phase 3 — More nonlinear equations (slice 63)

- Expanded the one-click nonlinear equation list from 6 to 20 equations by adding
  `two_phase_decay`, `three_parameter_logistic`, `logistic_growth`, `gompertz`,
  `hill`, `one_site_binding`, `power`, `logarithmic`, `quadratic`,
  `exponential_decay`, `weibull`, `inhibitor_dose_response`, `inverse_x`, and
  `sine_wave`. The equation code is split into definitions, a guarded evaluator,
  and deterministic starting values; existing one-Y, shared-parameter, model
  comparison, XY graph, and saved-analysis paths reuse the same table.
- Added `domain_out_pairs` to Y results and fits. Rows with `X <= 0` are excluded
  and counted for `power` and `logarithmic`; rows with `X = 0` are excluded and
  counted for `inverse_x`. A plain-language note describes each exclusion.
- Added one noisy R `nls` golden fixture per new equation (generated by
  `generate.R`), unit tests for clean parameter recovery with automatic starts,
  guarded evaluation, domain exclusions, and API tests for every new equation.
  Updated the frontend equation options, result view, and
  `docs/stats/nonlinear-regression.md`.

### Phase 3 — Nonlinear prediction bands (slice 64)

- Added delta-method prediction bands for nonlinear fits: `yhat +/- t * sqrt(s^2 + g' C g)`
  on the same 100-point curve grid as the confidence band. `prediction_band` is
  returned for separate and global fits and Y results. It is empty with a note when
  the fit is weighted or has no parameter covariance (all parameters fixed or
  singular covariance).
- The XY nonlinear graph draws prediction bands with alpha `0.12` (always when
  available, no new option), and the global fit plot draws them per Y column. Updated
  the frontend types, description text, R golden fixture, unit, API, graph, and plot
  tests, and the nonlinear regression and XY graph docs.

### Phase 3 — Nonlinear profile-likelihood confidence intervals (slice 65)

- Added an explicit `ci_method` option (`wald` default or `profile`) echoed in
  nonlinear regression results. Profile-likelihood intervals follow base R
  `confint.nls`: fix each free parameter, minimize the residual sum of squares over
  the other parameters with the same bounds, and solve for the `t` cutoff. Applied
  to separate and global fits (joint and per-Y free parameters). Bound-limited or
  failed profiles return `null` limits for that parameter with a note.
- Added `app/stats/nonlinear_regression_profile.py`; updated fit models, separate
  and global fits, frontend client types, panel control, and parameter table labels;
  extended the R golden fixture with five separate and two global profile cases;
  added unit and API tests; updated `docs/stats/nonlinear-regression.md` and this
  log.

### Phase 3 — Nonlinear ROUT robust fitting and outliers (slice 66)

- Added explicit `robust_method` (`none` default or `rout`) and `rout_q` (default
  `0.01`) options. ROUT follows Motulsky and Brown (2006): robust nonlinear IRLS
  under the Lorentzian merit with `RSDR = P68(|r|) * n / (n - K)`, Benjamini-Hochberg
  flagging over the largest 30% of residuals with `df = n - K`, removal of flagged
  rows, and an ordinary least-squares refit on kept rows. Zero robust spread makes
  the fit unavailable with a note. Result adds `fit.rout` with robust estimates,
  RSDR, counts, and per-point test details, plus a per-Y `ROUT outliers` assumption
  check.
- Separate unweighted fits only: `rout` with weights or shared parameters returns
  HTTP 422. The XY nonlinear graph and model comparison stay ordinary least squares.
  Shared ROUT helpers moved to `app/stats/rout_common.py` and are reused by the
  Column ROUT analysis and the new `app/stats/nonlinear_regression_rout.py`.
- Extended the R golden fixture with six ROUT cases and updated the golden test,
  unit and API tests, frontend types/panel/result view, and
  `docs/stats/nonlinear-regression.md`, `docs/stats/rout.md`, and this log.

### Phase 3 — User-defined nonlinear equations (slice 68)

- Added `equation = "custom"` with `custom_equation = {expression, parameters}`
  for ordinary separate nonlinear regression. Expressions use a safe AST
  evaluator (`app/fitting/safe_expr.py`) with explicit limits (500 characters,
  100 nodes, depth 20, 1–8 unique parameters), allowed arithmetic, `X`, `pi`,
  and a fixed function list. Required initial values are enforced for every free
  parameter. Fixed values, bounds, weighting, and Wald confidence intervals work.
- Profile confidence intervals, ROUT, interpolation, shared parameters, global
  fits, model comparison, parameter comparison, and XY nonlinear graphs reject
  custom equations with HTTP 422. Runtime non-finite curves use the existing
  safe-failure note.
- Added an R `nls()` golden fixture (`backend/tests/golden/nonlinear_custom/`)
  with four custom cases, unit and API tests, frontend types and controls, and
  `docs/stats/safe-equations.md` plus nonlinear regression and comparison doc
  updates.

### Phase 3 — Nonlinear parameter comparison between datasets (slice 67)

- Added a dedicated analysis for one XY table with exactly one X column and two
  Y columns. It fits the selected equation separately to both columns with
  ordinary unweighted least squares, optional shared fixed values and bounds, and
  automatic starting values. It compares one selected free parameter with the
  Prism FAQ 1765 t test: difference `A - B`, `SE = sqrt(SE_A^2 + SE_B^2)`,
  `df = df_A + df_B`, two-sided t p-value, and confidence interval at
  `confidence_level`. The comparison is unavailable with a note when either fit
  fails or a standard error is not positive and finite. Per-dataset residual
  checks use `alpha`; all options are echoed.
- Added `app/stats/nonlinear_parameter_comparison.py`, models, API route
  `POST /api/tables/{table_id}/analyses/nonlinear-parameter-comparison`, service
  and registry entries, the R golden fixture with four cases, unit and API tests,
  frontend types/panel/result view, and
  `docs/stats/nonlinear-parameter-comparison.md`.

### Phase 4 — User-defined equations in XY nonlinear graphs (slice 69)

- Added `custom_equation` to `XyGraphParams` for single-Y nonlinear XY graphs.
  Custom graph curves use the shared safe evaluator and nonlinear fit, with fixed
  values, bounds, weighting, required initial values, and Wald bands. The graph
  rejects `shared_parameters` and `interpolation_y` with HTTP 422.
- Moved shared custom option validation into
  `app/stats/nonlinear_regression_custom.py` so regression and graph params use
  the same rules. Passed custom equations through the XY figure builder, updated
  the graph panel with custom expression, parameter, and initial-value controls,
  and extended graph settings and exports.
- Added an XY graph check to the R `nls()` custom golden test plus unit, API,
  settings, and export tests. Updated `docs/graphs/xy.md`,
  `docs/stats/safe-equations.md`, and `docs/stats/nonlinear-regression.md`.

### Phase 4 — Custom equations in shared-parameter XY graphs and global fits (slice 70)

- Enabled shared parameters for custom equations in nonlinear regression global
  fits and shared-parameter XY nonlinear graphs. Global fits now resolve custom
  labels, formula, parameter names, and the safe evaluator; interpolation,
  profile intervals, and ROUT remain HTTP 422 for custom equations.
- Added an R `nls()` golden fixture (`backend/tests/golden/nonlinear_custom_global/`)
  with three custom global cases covering shared and per-Y parameters, fixed
  values, bounds, and weighting. Added global and shared XY graph golden tests,
  unit and API tests, settings coverage, frontend shared-parameter controls, and
  updated the nonlinear regression, safe equation, and XY graph docs.

### Phase 4 — Custom equations in separate nonlinear model comparison (slice 71)

- Added `custom_equation` to each nonlinear model comparison specification.
  Model A and model B can use built-in or custom equations, including mixed and
  custom/custom comparisons, with existing fixed values, bounds, weighting,
  nested F test, AIC/AICc, plots, residual plots, and saved analyses. Custom
  equations require safe expressions and initial values for every free
  parameter. Global nonlinear model comparison and nonlinear parameter
  comparison still reject custom equations with HTTP 422.
- Extended the R `nls()` model comparison golden fixture with three custom cases
  (custom versus built-in, weighted custom versus custom, and bounded custom)
  and added unit and API tests. Frontend model comparison controls now offer
  user-defined equations for either model and results show the custom
  expression. Updated the nonlinear model comparison, safe equation, and
  nonlinear regression docs.

### Phase 4 — Custom equations in global nonlinear model comparison (slice 72)

- Added `custom_equation` to global nonlinear model comparison model
  specifications. Either or both global models can use custom equations with
  fixed values, bounds, shared parameters, weighting, and required initial
  values (one value per free parameter name for all Y columns). Global fits now
  resolve custom labels, formulas, parameter names, and the safe evaluator.
  Nonlinear parameter comparison still rejects custom equations with HTTP 422.
- Extended the R `nls()` global model comparison golden fixture with three
  custom cases (custom versus built-in with shared and fixed parameters,
  weighted custom versus custom, and bounded custom) and added unit and API
  tests. Frontend global comparison controls now offer user-defined equations
  for either model, share the start-parsing helper, and results show the custom
  expression. Updated the global comparison, safe equation, nonlinear
  regression, and model comparison docs.

### Phase 4 — Custom equations in nonlinear parameter comparison (slice 73)

- Added `custom_equation` and optional `initial_values` to nonlinear parameter
  comparison. Custom equations require initial values for every free parameter;
  one set of fixed values, bounds, and starts applies to both dataset fits.
  Built-in equations keep automatic starts when initial values are omitted.
  Comparisons keep unweighted OLS, Wald standard errors, and the Prism FAQ 1765
  t test; weighting, shared parameters, profile intervals, and interpolation are
  still outside this analysis. Profile intervals, ROUT, and interpolation still
  reject custom equations in other analyses.
- Extended the R `nls()` parameter comparison golden fixture with two custom
  cases (custom linear slopes and custom decay with fixed plateau and bounds on
  `k`) and added unit and API tests. Frontend parameter comparison controls now
  offer user-defined equations with expression, parameter, and start fields;
  results show the custom expression. Updated the parameter comparison, safe
  equation, nonlinear regression, and progress docs.

### Phase 4 — Custom equations in profile confidence intervals (slice 74)

- Enabled `ci_method = "profile"` for custom equations in separate and
  shared-parameter global nonlinear fits. The existing profile-likelihood engine
  now runs with custom starts, fixed values, bounds, and weighting. ROUT and
  interpolation still reject custom equations with HTTP 422.
- Extended the R `nls()` custom golden fixtures with a separate custom line
  profile case and a shared-slope global profile case (five and four cases).
  Added unit and API tests for custom profile intervals, bound-limited `null`
  endpoints with notes, and JSON safety. Updated the nonlinear regression, safe
  equation, XY graph, and progress docs.

### Phase 4 — Custom equations in nonlinear interpolation (slice 75)

- Enabled `interpolation_y` for custom equations in separate and shared-parameter
  global nonlinear fits and XY nonlinear graphs. Removed the custom interpolation
  rejection from shared validation. The existing interpolation engine now runs
  with resolved custom evaluators, fixed values, bounds, weighting, global
  covariance, and custom starts. ROUT still rejects custom equations with HTTP
  422.
- Extended the R `nls()` custom golden fixtures with a separate custom line
  interpolation case and a shared-slope global interpolation case (six and five
  cases). Both use base R `uniroot()` roots and delta-method intervals from
  `vcov()` and numeric gradients. Added unit and API tests for separate, global,
  fixed, bounded, XY graph, and no-root interpolation cases.
- Frontend nonlinear regression and XY graph panels now accept interpolation
  targets for custom equations and keep the interpolation draft when switching
  equations. Fixed stale XY custom-equation docs. Updated the nonlinear
  regression, safe equation, and progress docs.

### Phase 4 — ROUT robust fitting for custom equations (slice 76)

- Enabled `robust_method = "rout"` for custom equations in separate,
  unweighted nonlinear regression. ROUT still rejects weighting and shared
  parameters for every equation. ROUT apply now uses resolved custom evaluators
  and parameter names from the fit, and passes the custom equation to the
  outlier refit.
- Added a custom line ROUT case to the R `nls()` custom golden fixture (seven
  cases), comparing the IRLS fit, Benjamini-Hochberg flags, robust residuals,
  and kept-row refit against base R. Added unit and API tests for custom ROUT,
  fixed parameters, bounds, option validation, and JSON safety.
- Fixed stale nonlinear parameter comparison custom-support notes in the global
  model comparison doc. Updated the nonlinear regression, safe equation, and
  progress docs, and the nonlinear regression panel copy.

### Phase 4 — Saved reusable custom equations per project (slice 77)

- Added project-level saved custom equations with migration
  `0015_saved_custom_equations`. Entries store a name, safe expression, and
  ordered parameter names. Names are unique per project (case-insensitive), and
  a project can store up to 50 entries. Added owner-scoped CRUD endpoints and a
  project model relationship with cascade delete.
- Added `ProjectCustomEquationsPanel` on the project page for create, edit, and
  delete. Added a shared saved-equation selector to nonlinear regression, XY
  nonlinear graphs, separate and global nonlinear model comparison, and
  nonlinear parameter comparison. Selection copies the expression and
  parameters and clears old constraint, shared, and initial drafts. Initial
  values and fit options stay manual.
- Saved analyses and XY graph settings keep their own copy of
  `custom_equation`; editing or deleting a saved entry does not change them.
- Added API tests for CRUD, validation, duplicate names, owner checks, cascade
  delete, copy isolation, and the project limit, plus migration assertions.
  Updated AGENTS, safe equation, nonlinear regression, and progress docs, and
  the custom-equation form copy.

### Phase 4 — Contingency tables (slice 78)

- Added table kind `contingency` with a first row-label column (role `label`) and
  at least two whole-number count columns (role `value`). New tables default to
  `Row`, `Column 1`, `Column 2` and two rows. Bad count cells return HTTP 422 on
  table create/update, cell updates, and CSV import; blank counts count as zero.
- Added `app.stats.contingency` and `contingency_models`: Pearson chi-square for
  all table sizes with optional Yates correction (2 by 2 only), Fisher exact
  two-sided for 2 by 2 tables, and sample odds ratio and relative risk with Woolf
  log confidence intervals for 2 by 2 tables. Zero cells make effect sizes
  unavailable with notes; zero row/column totals or single-row/single-column
  tables return unavailable notes. Explicit `alpha`, `yates_correction`, and
  `confidence_level` are echoed in results.
- Added `POST /api/tables/{table_id}/analyses/contingency`, registered the
  `contingency` analysis key for saved analyses and async jobs, and added the
  frontend `ContingencyPanel` and `ContingencyResultView` on Contingency tables
  plus Contingency options for table create and CSV import.
- Added R golden fixture `backend/tests/golden/contingency/` (ten cases), golden
  tests against R, unit tests, and API tests for validation, analysis, owner
  scoping, saved analyses, and async jobs. Documented formulas, references, and
  limits in `docs/stats/contingency.md`. The contingency count graph remains
  planned for slice 79.

### Phase 4 — Contingency count graph: stacked and 100% stacked bars (slice 80)

- Added explicit echoed `graph_type` (`grouped` default, `stacked`, `percent`)
  to `ContingencyGraphParams` and the contingency graph builder. Grouped bars
  keep raw counts and `outside` labels; stacked bars stack raw counts; `percent`
  bars stack row percentages `100 * count / row_total` computed in Python, with
  labels and hover text showing the percentage and raw count. Zero-total rows
  plot zero percentages and add a note that names the row. Layout sets explicit
  `barmode` (`group` or `stack`) and `auto` label placement for stacked bars.
- Extended the R contingency golden test, unit tests, and API tests (defaults,
  echo, percent values, zero-total row notes, invalid `graph_type`, settings
  roundtrip) to cover the new bar types. Frontend adds a graph-type selector and
  shows the type in "Options used"; `docs/graphs/contingency.md` and ADR 0005
  document the option, row-percentage definition, and limits.
- Panel color list follows current count columns: added columns get the style
  color or next saved color, removed columns drop out of the submitted list
  after **Update graph**, and "Options used" shows the current column count.
  Added an API test for color reconciliation after count columns change.
- Browser check fixes: the panel now reads current count columns from the latest
  graph result so added, removed, or renamed columns update the pickers and
  "Options used" before **Update graph**; the legend uses normal trace order;
  switching to 100% stacked bars changes a default `Count` y-axis title draft
  to `Percent of row` (and back when leaving that type).
- Table headers now follow structure edits: `TableEditor` reports current
  columns and row count on add/remove/rename/undo/redo/resync, and `TablePage`
  uses that state for the header, graph panel column titles, and XY column
  counts. The contingency graph panel uses the page's current columns directly
  instead of reading them from the graph result.
- Added a **Reset to defaults** action to the contingency graph panel. It calls
  the existing `DELETE .../graphs/contingency/settings` route, restores default
  params and form state, updates the settings cache, and shows an error without
  changing state if the request fails. Extended the API clearing test to cover
  repeated clears and reading defaults after a clear; updated the graph doc.

### Phase 4 — Contingency graph percent base (slice 81)

- Added explicit echoed `percent_base` (`row` default, `column`) to
  `ContingencyGraphParams`. For `graph_type = "percent"`, bar values are
  `100 * count / row_total` or `100 * count / column_total` computed in Python;
  zero-total rows or columns plot zero percentages with a note that names them.
- Frontend adds a **Percent base** selector for 100% stacked bars, a matching
  default y-axis title draft (`Percent of row` or `Percent of column`), the base
  in "Options used", and resets the base with **Reset to defaults**.
- Extended the R contingency golden test, unit tests, and API tests for column
  percentages, zero-total columns, invalid `percent_base`, and settings
  roundtrip. Updated `docs/graphs/contingency.md`, ADR 0005, and the contingency
  stats doc; progress log updated.

### Phase 4 — Contingency count graph (slice 79)

- Added grouped vertical count bars for Contingency tables: rows on the x-axis and
  one bar series per count column, built in Python from the shared contingency
  count parser with no statistical test and no analysis worker call. Supports all
  valid contingency table sizes, including 1-row and larger-than-2-by-2 tables; a
  zero-row table returns an empty figure with a note, blank counts plot as zero,
  and all-zero counts plot zero-height bars.
- Added `ContingencyGraphParams`/`ContingencyGraphStyle` (`show_labels`, `Rows`/
  `Count` axis-title defaults, optional up to 50 `series_colors` with repetition
  around `style.color`) and `ContingencyGraphResult` echoing params, figure,
  row/column labels, counts, and notes. Added owner-scoped
  `POST /api/tables/{table_id}/graphs/contingency`,
  `POST /api/tables/{table_id}/graphs/contingency/export` (filename stem
  `<table name>-contingency`, PNG/SVG/PDF), and
  `GET/PUT/DELETE /api/tables/{table_id}/graphs/contingency/settings` stored in
  the existing `tables.graph_settings` column (no migration).
- Added frontend `ContingencyGraphPanel.tsx` above `ContingencyPanel` on
  Contingency table pages, with labels toggle, shared style controls, per-column
  colors, `PlotlyChart`, `GraphExportControls`, and settings load/save.
- Added golden test against the R contingency fixture counts, unit tests, and API
  tests (defaults/echo, recompute, errors, settings, owner scoping, export same
  figure). Added `docs/graphs/contingency.md`; updated ADR 0005/0006/0007,
  `docs/graphs/export.md`, `docs/stats/contingency.md`, and this log.

### Phase 4 — Contingency panel color hex fields

- Added a hex text field beside each contingency panel per-column color picker,
  matching the shared style color and XY per-series controls. Invalid hex text
  shows a form error on submit and is not sent, like the XY per-series controls.
  Updated `docs/graphs/contingency.md` and this log.

### Phase 4 — Contingency graph hover expected counts and residuals (slice 82)

- Added explicit echoed `show_expected_residuals` (default `false`) to
  `ContingencyGraphParams`. When true, hover text shows the expected count
  `R_i * C_j / N` and the Pearson residual `(O_ij - E_ij) / sqrt(E_ij)` for
  grouped, stacked, and percent bars, formatted with 6 significant digits.
  These values come from shared Python helpers (`expected_counts`,
  `pearson_residuals` in `app/stats/contingency.py`) that the contingency
  analysis also uses. When a row or column total is zero, hover shows
  `not available` and a note explains why. The graph runs no statistical test.
- Extended the R golden generator and committed fixture with expected counts
  and Pearson residuals from `chisq.test()` and `residuals(..., type =
  "pearson")`; added golden, unit, and API tests for the hover option.
- Frontend adds a **Show expected counts and residuals on hover** checkbox to
  `ContingencyGraphPanel.tsx`, includes the option in **Options used**, and
  restores the default with **Reset to defaults**. Updated
  `docs/graphs/contingency.md`, `docs/stats/contingency.md`, ADR 0005, and
  this log.

### Phase 4 — Contingency percent graph default y-axis title

- Percent contingency graphs now use `Percent of row` or `Percent of column`
  as the figure y-axis title when `style.y_axis_title` has the default value
  `Count`, matching `percent_base`. Any other `y_axis_title` is kept as given.
  The rule depends only on echoed params, so it is stable across settings
  save/load. Updated the golden, unit, and API tests and
  `docs/graphs/contingency.md`.

### Phase 4 — Contingency percent graph fixed percent y-axis

- Percent contingency graphs now have a fixed y-axis range from 0 to 100 with
  ticks at 0%, 20%, 40%, 60%, 80%, and 100%. Grouped and stacked count graphs
  keep the automatic y-axis range and no fixed ticks. Updated the golden,
  unit, and API tests and `docs/graphs/contingency.md`.

### Phase 4 — Contingency bar label contrast colors

- Contingency bar labels now choose black or white by the higher WCAG 2
  contrast ratio. Labels inside stacked and percent bars contrast with that
  trace's bar color. Labels outside bars contrast with the background color.
  This keeps labels readable on light bar colors. Updated the golden, unit,
  and API tests and `docs/graphs/contingency.md`.

### Phase 4 — Contingency graph note for more than 50 count columns

- A contingency table with more than 50 count columns now adds a plain-language
  note. The graph shows all columns, but only the first 50 can have their own
  series color, so later columns repeat colors. The 50-color limit now uses one
  shared constant in the style model and the graph builder. Updated the unit and
  API tests and `docs/graphs/contingency.md`.

### Phase 4 — Contingency >50-column note wording

- The note for more than 50 count columns now matches what the graph shows. With
  `series_colors` set, it says the color list covers only the first 50 count
  columns and later columns repeat colors. With no color list, it says all
  columns show in one bar color and only the first 50 can have their own series
  color. Updated the unit and API tests and `docs/graphs/contingency.md`.

### Phase 4 — Contingency bar labels checkbox wording

- The contingency graph panel checkbox now matches the selected graph type. It
  says **Show count labels** for grouped and stacked bars and **Show percentage
  labels** for 100% stacked bars. The **Options used** line uses the same wording.
  Updated `docs/graphs/contingency.md` and this log. Checked in the browser on a
  contingency table: grouped bars show **Show count labels**, and switching to
  100% stacked bars changes it to **Show percentage labels**.

### Phase 4 — Contingency graph horizontal bars

- Added explicit echoed `orientation` (`"vertical"` or `"horizontal"`, default
  `"vertical"`) to `ContingencyGraphParams`. Horizontal bars draw row labels on
  the y-axis and counts or percentages on the x-axis. Grouped, stacked, and
  percent behavior, colors, labels, hover text, and notes stay the same.
- The style field names stay the same in both orientations: `y_axis_title` is
  the value axis title (default `Count`, or the percent default on percent
  graphs) and `x_axis_title` is the category axis title (default `Rows`). The
  percent value-axis range and ticks move to the x-axis for horizontal bars.
- Frontend adds an **Orientation** selector (**Vertical bars**, **Horizontal
  bars**) and shows the orientation in **Options used**. The contingency panel
  labels the two title fields **Category axis title** and **Value axis title**;
  they mean the same in both orientations. Changing the graph type updates the
  value-axis title default the same way as before.
- Extended the golden, unit, and API tests. Updated `docs/graphs/contingency.md`
  and this log.

### Phase 4 — Contingency graph chi-square annotation

- Added explicit echoed `show_chi_square` (default `false`) and
  `chi_square_yates_correction` (default `false`) to `ContingencyGraphParams`.
  When `show_chi_square` is true, the figure shows the Pearson chi-square
  statistic, df, and p-value as a text annotation above the plot on the left.
  The values come from the existing `compute_contingency` analysis with the
  selected Yates correction, and `ContingencyGraphResult.chi_square` echoes that
  analysis result. When the test is not available, the annotation reads
  `Chi-square test: not available` and the notes list gives the reason. An empty
  table adds no annotation. The graph runs no separate statistical code.
- Made the analysis number and p-value formatters public (`format_statistic`,
  `format_p_value` in `app/stats/contingency.py`) so the graph and the analysis
  summary format numbers the same way.
- Frontend adds **Show chi-square test on graph** and, when checked, **Use Yates
  continuity correction** checkboxes, includes the option in **Options used**,
  and restores the defaults with **Reset to defaults**.
- Extended the R golden test (statistic, df, p-value, including Yates and
  unavailable cases), unit tests, and API tests. Updated
  `docs/graphs/contingency.md` and this log.
- Fixed the horizontal percent default value-axis title rule to test
  `y_axis_title == "Count"` like the vertical rule, so custom category titles
  do not block the percent default and custom value titles are kept. Added a
  unit test for both cases.

### Phase 4 — Contingency panel Yates checkbox for 2 by 2 tables only

- The contingency graph panel now shows the **Use Yates continuity correction
  (2 by 2 tables)** checkbox only when **Show chi-square test on graph** is on
  and the table has 2 rows and 2 count columns. For larger tables, a short note
  says the correction is off because the table is not 2 by 2. The panel submits
  `chi_square_yates_correction = false` for those tables. The table page passes
  the current row count into the panel so structure edits update it at once.
  Updated `docs/graphs/contingency.md` and this log. No frontend test runner
  exists in this project, so the wording was checked in the browser instead.
- Review of `1471f48`: the graph chi-square annotation now says
  `Chi-square (Yates-corrected)` only when the table is 2 by 2 (`df = 1`). A
  requested or saved `chi_square_yates_correction = true` on a larger table is
  still echoed, but the statistic and annotation stay uncorrected, matching
  the panel note and **Options used** line; the next **Update graph** saves
  `false`. Added unit and API tests for request and saved settings on a
  non-2x2 table, and documented the saved-settings behavior in
  `docs/graphs/contingency.md`.

### Phase 4 — Contingency analysis panel Yates behavior on non-2x2 tables

- The contingency analysis panel now shows the **Yates correction** checkbox
  only for tables with 2 rows and 2 count columns. For larger tables it hides
  the checkbox and shows the note `Yates continuity correction is off because
  this table is not 2 by 2.` The panel submits `yates_correction = false` for
  those tables. The table page passes the current row count and count-column
  count into the panel.
- The analysis summary now says `with Yates correction` only for a 2 by 2
  table with `yates_correction = true`; larger tables say `uncorrected`, even
  when the request echoes true. The result view shows Yates correction on/yes
  only for a 2 by 2 table, so saved or requested true on a larger table is
  shown as off/no. Added unit and API tests and updated
  `docs/stats/contingency.md`. No frontend test runner exists in this project,
  so the wording was not checked in the browser.
- Review of `0322a69`: removed the redundant `(2 by 2 only)` from the analysis
  panel checkbox label, since the checkbox only shows for 2 by 2 tables, and
  added an API test for a saved contingency analysis on a non-2x2 table with
  `yates_correction = true`.

### Phase 4 — Contingency graph annotation and legend layout

- Moved the contingency graph legend to a centered horizontal band below the
  plot area (`xref`/`yref` `container`, `y = 0`) so it no longer shares the top
  band with the chi-square annotation or the title. The bottom margin grows
  with the estimated number of wrapped legend rows, which fixes overlap for
  wide legends and long column titles. The top margin grows for the title band
  and the annotation band, which keeps long titles clear of the chi-square
  annotation.
- Added layout tests in
  `backend/tests/unit/test_contingency_graph_layout.py` and updated
  `docs/graphs/contingency.md`. Verified rendered PNGs for a wide 8-column
  legend with a long title and for a 20-column legend. The panel frontend was
  not changed.
- Review of `02e6f58`: rewrapped and clarified the layout docs, and removed an
  unreachable empty-legend branch from the legend row estimate.

### Phase 4 — Contingency graph Fisher exact annotation

- Added explicit echoed `show_fisher_exact` (default `false`) to
  `ContingencyGraphParams` and `fisher_exact` to `ContingencyGraphResult`. When
  `show_fisher_exact` is true and the table has rows, the graph reuses the
  existing contingency analysis to get the Fisher exact two-sided result and
  shows `Fisher exact (two-sided) p = ...` above the plot on the left. Tables
  that are not 2 by 2, or 2 by 2 tables with a zero row or column total, show
  `Fisher exact test: not available` and add the reason to the notes. An empty
  table has no annotation.
- When both `show_chi_square` and `show_fisher_exact` are true, the annotations
  stack in the shared upper band with chi-square on the top line and Fisher
  exact below it; the top margin grows for both lines. The legend band is
  unchanged.
- Frontend adds **Show Fisher exact p-value on graph** only for 2 by 2 tables,
  shows a note for larger tables, includes the test in **Options used**, resets
  it with **Reset to defaults**, and submits `show_fisher_exact = false` for
  non-2x2 tables. Saved settings with `show_fisher_exact = true` on a non-2x2
  table show the unavailable annotation and save `false` on the next **Update
  graph**.
- Added an R golden test for Fisher exact annotations across all contingency
  fixture cases, unit tests (2x2 match, stacked annotations, unavailable and
  empty cases), a layout test for two stacked annotations, and API tests for
  echo, both annotations, and non-2x2 unavailability. Updated
  `docs/graphs/contingency.md`. No frontend test runner exists in this project,
  so the wording was not checked in the browser.
- Review of `469b5bd`: added an API test for saved `show_fisher_exact = true`
  settings on a non-2x2 table and rewrapped the saved-settings docs paragraph.

### Phase 4 — Contingency graph long row label wrapping

- Long contingency row labels on the category axis now wrap at word boundaries
  at 20 characters per line with `<br>` line breaks. This applies to both
  vertical bars (x-axis) and horizontal bars (y-axis). A single word longer
  than 20 characters is split into 20-character chunks. Each line is
  HTML-escaped, and short labels are unchanged. `row_labels`, hover text, and
  other result fields keep the full label.
- Added a golden check using the R fixture counts with long row labels on both
  axes, and unit tests for both orientations, long words, line escaping, hover
  text, and `automargin`. Updated `docs/graphs/contingency.md`. No frontend test
  runner exists in this project, so the panel was not changed or checked in the
  browser.
- Review of `8c9caad`: kept short row labels fully unchanged even when they
  contain tabs or newlines, added a test for short labels with whitespace and
  escaping, and rewrapped the validation docs.

### Phase 4 — Contingency graph title wrapping

- At the default 14 px font size, long contingency figure titles wrap at word
  boundaries at 60 characters per line with `<br>` line breaks. A single word
  longer than 60 characters is split into 60-character chunks. Each line is
  HTML-escaped, titles within the line limit are unchanged, and
  `params.style.title` keeps the full title. The title is anchored at the top
  of the figure with at least 30 px top padding, and the top margin grows by
  one title line height for each extra title line, both with and without
  annotations, so wrapped titles do not overlap the annotations or plot area.
- Added a golden check using the R fixture counts with a long title, layout
  tests for title wrapping, top-margin growth, escaping, long words, and short
  titles, and updated `docs/graphs/contingency.md`. No frontend test runner
  exists in this project, so the panel was not changed or checked in the
  browser.
- Made title wrapping width and top spacing scale with the font size. The line
  limit is `max(1, round(60 * 14 / font_size))` characters, the title top
  padding is `max(30, round(2.1 * font_size))` px, and the top margin uses the
  scaled title padding and font size. Added a 36 px font test and updated
  `docs/graphs/contingency.md`.
- Review of `24f04d5`: clarified default-font wording in the earlier title
  PROGRESS bullet and docs, and removed a redundant line-length assertion from
  the font-size layout test.

### Phase 4 — Contingency graph annotation wrapping

- Contingency annotation text (chi-square, Fisher exact, and unavailable lines)
  now wraps at word boundaries using the same font-scaled line limit as titles
  (`max(1, round(60 * 14 / font_size))` characters, for example 23 at 36 px).
  Each line is HTML-escaped. Annotations stack by wrapped line count, and the
  top margin reserves room for the total wrapped annotation lines plus padding,
  so large-font annotations do not clip at the sides or crowd the title or
  plot.
- Added a layout test at 36 px for wrapped chi-square and Fisher exact lines,
  line-count shifts, and margin growth, and updated
  `docs/graphs/contingency.md`. No frontend test runner exists in this project,
  so the panel was not changed or checked in the browser.
- Review of `447361f`: removed a redundant shared-y assertion from the
  large-font annotation test and updated docs for wrapped annotation stacking.

### Phase 4 — Contingency graph rendered layout check

- Added a rendered-image layout test at 36 px with a long wrapped title and
  both wrapped annotations. The test renders the figure to PNG with Kaleido,
  decodes it with the standard library, and checks that the 8 expected text
  lines stay separate, do not touch the image edges or top border, and end
  above the plot area. Updated `docs/graphs/contingency.md`.
- Review of `4b05d5c`: checked only the rendered image width and height so
  valid RGB and RGBA renders both pass.
- Treated transparent RGBA pixels as white background in the dark-text mask,
  so a transparent background cannot look like dark text. Added a helper test
  for transparent pixels.
- Extended the rendered-image check to cover bottom row labels, the x-axis
  title, and the legend at 36 px. It finds the x-axis line, checks that the
  three bottom text bands stay separate, clear the axis and image edges, and
  do not clip at the bottom. Updated `docs/graphs/contingency.md`.
- Review of `169c874`: renamed the rendered layout test to match its full
  top-and-bottom coverage.
- Extended the rendered-image layout check to a wide 8-row legend with long
  column titles at 36 px. It verifies 10 separate bottom text bands, clearance
  below the axis, and side and bottom image edges. Updated
  `docs/graphs/contingency.md`.
- Review of `298dd65`: shared the PNG render setup between rendered tests and
  clarified the rendered-check docs wording.
- Review of `d201b53`: split rendered-image test notes into their own docs
  bullet and named the rendering test file.
- Extended the rendered-image layout check to cover the y-axis title, y-axis
  tick labels, and bar value labels at 36 px. It checks left-edge clearance,
  separation between the y-axis title and tick labels, bar-label bounds, and
  separation between value-label rows and columns. Updated
  `docs/graphs/contingency.md`.
- Review of `496f483`: confirmed the y-axis and bar-label checks and shared
  helpers; no code changes needed.
- Added side-by-side text gap checks for row labels and single-row legends, and
  added a 36 px rendered test with a long wrapped row label. Bottom labels now
  must stay inside the plot area and not touch adjacent labels. Updated
  `docs/graphs/contingency.md`.
- Review of `beda3f4`: confirmed the side-by-side gap checks and long wrapped
  row-label test; no code changes needed.
- Added a rendered-image layout check through `render_graph_export` at 10 by 9
  inches and 144 dpi (1440 by 1296 px). The top, bottom, y-axis, and bar-label
  pixel checks scale their edge and gap thresholds with the export DPI and run
  against the exported PNG. Updated `docs/graphs/contingency.md`.
- Review of `3c87f59`: confirmed the export PNG layout test and scale-aware
  helpers; no code changes needed.

### Phase 4 — Shared rendered layout checks for column and XY graphs

- Moved the generic rendered-image layout helpers out of the contingency
  rendering test into `backend/tests/unit/rendered_layout.py`. The shared module
  covers PNG decoding, RGB compositing, text runs and blocks, plot geometry from
  axis lines or gridlines, figure rendering, and top, bottom, and left-axis
  layout assertions.
- Updated the shared graph layouts: `style_layout` now anchors the title at the
  top with font-scaled padding and top margin, and `continuous_layout` adds
  room for one horizontal legend row when `showlegend` is true. Moderate
  large-font column and XY graphs no longer clip titles or overlap title and
  legend.
- Added `backend/tests/unit/test_column_xy_graph_rendering.py` with 36 px
  rendered checks for a column bar graph (title and axis labels), a column
  histogram (title, legend, and axis labels), and a two-series XY scatter
  graph (title, legend, and axis labels). Updated `docs/graphs/column.md`,
  `docs/graphs/xy.md`, `docs/graphs/contingency.md`, and this log.
- No frontend files changed; browser rendering was not viewed.
- Changed the large-font column bar fixture x-axis title to `Groups` so the
  rendered check catches bottom clipping from descenders. Scaled the shared
  bottom margin with the font size (`max(75, round(4 * font_size + 15))` px),
  which keeps x-axis titles clear of the bottom edge at large fonts and leaves
  the default 14 px layout unchanged. Updated `docs/graphs/column.md` and
  `docs/graphs/xy.md`.
- Review of `c492353`: reduced the bottom margin at 36 px from 180 px to
  159 px, giving 11 px bottom clearance instead of 32 px. The `Groups` fixture
  clips at the earlier 75 px margin, so it still catches the bug. Updated the
  formula in this log.
- Added `backend/tests/unit/test_graph_layout_matrix.py`: browser and PNG export
  layout checks for Column, XY, Grouped, Volcano, and Contingency graphs at 15,
  16, and 48 px fonts. Browser checks load the backend figure JSON with the local
  Plotly.js bundle in headless Chrome and inspect screenshot pixels, avoiding
  line-box padding that differs from visible text. Shared checks run top, bottom,
  and left-axis assertions for Column, XY, Grouped, and Contingency; Volcano uses
  edge-clearance bounds because wrapped legend rows and rotated tick labels make
  fixed text-run counts brittle. Updated the shared axis-line detector to find
  the bottom-most full-width line and added a left-axis bounds check for the
  matrix while keeping the stricter left-axis block checks for existing tests.
  No new dependency was added.

### Repeated-measures mixed-model overflow guard

- Guarded the repeated-measures mixed-model profile likelihood against
  overflow, invalid values, and singular covariance matrices by trapping NumPy
  floating-point errors and returning an unavailable fit; exact-fit boundary
  solutions with zero residual variance, constant data, and inputs with too few
  observations no longer report a likelihood-ratio test. Negative or non-finite
  likelihood-ratio statistics are reported as unavailable instead of being
  clamped or shown.
- Added regression tests in `backend/tests/unit/test_repeated_measures_mixed_model.py`
  that treat `RuntimeWarning` as an error for zero, constant, single-row, tiny,
  huge, and ordinary inputs. Updated `docs/stats/repeated-measures-mixed-model.md`.

### Phase 4 — Survival tables: Kaplan-Meier and log-rank

- Added table kind `survival` with a time column first (`role` = `time`), an
  event column second (`event`), and an optional group column third (`group`).
  New tables default to `Time`, `Event`, `Group` and ten rows. Negative or
  non-numeric times and events other than 0 or 1 return HTTP 422 on table
  create/update, cell updates, and CSV import; blank cells are allowed.
- Added `app.stats.survival` and `survival_models`: Kaplan-Meier curves with
  number at risk, events, censored counts, Greenwood standard errors, log
  confidence intervals, medians with confidence limits, and restricted mean
  survival time to the largest observed time; log-rank test for two or more
  groups. Blank groups join `All`; rows with time 0 are excluded with a note.
  Explicit `alpha` and `confidence_level` are echoed in results.
- Added `POST /api/tables/{table_id}/analyses/survival`, registered the
  `survival` analysis key for saved analyses and async jobs, and added the
  frontend `SurvivalPanel` and `SurvivalResultView` on survival tables plus
  Survival options for table create and CSV import.
- Added R golden fixture `backend/tests/golden/survival/` (ten cases, generated
  by `generate.R` with R survival 3.8.13), golden tests against R, unit tests,
  and API tests for validation, analysis, owner scoping, saved analyses, and
  async jobs. Documented formulas, references, and limits in
  `docs/stats/survival.md`. Cox proportional hazards remains a follow-up slice.

### Phase 4 — Survival tables: Kaplan-Meier graph with censor marks

- Added `app.graphs.survival` and `survival_models`: `SurvivalGraphParams`
  with `SurvivalGraphStyle` (title, axis titles, fonts, background, line width,
  censor tick size, and repeating group colors).
  The pure builder emits explicit step curves per group and short vertical
  censor tick traces at `(time, S(time))`, with the y axis from 0 to 1.02.
- Added `POST /api/tables/{table_id}/graphs/survival` plus export and settings
  endpoints. The service runs the survival analysis through `AnalysisExecutor`
  and passes the validated result to the builder. Wrong table kinds return 422
  and unowned tables return 404.
- Added frontend `SurvivalGraphPanel` with censor tick size, shared style
  controls, per-group colors, export, and saved settings. The panel sits above
  the survival analysis panel on Survival tables.
- Added golden graph tests against the existing R `survfit` fixture (step
  coordinates and censor marks), unit tests, and API tests for defaults, style,
  recomputation after edits, validation, settings, export, and owner scoping.
  Updated `docs/stats/survival.md` and ADR 0005. Confidence bands and an
  at-risk table remain follow-up work.

### Phase 4 — Survival tables: log-rank test for trend

- Added explicit `trend_scores` to `SurvivalParams`. A null mapping uses
  `1, 2, ...` in first-seen group order; an explicit mapping must name every
  group and contain finite numbers. Resolved scores are echoed in
  `log_rank_trend.scores`.
- Added `log_rank_trend` to `SurvivalResult`: 1-df chi-square from the group
  score contrast on the log-rank observed-minus-expected vector and covariance
  matrix. Unavailable for fewer than two groups, no events, equal scores, or a
  zero or non-finite variance. Added a plain-language trend sentence.
- Extended the R golden generator to compute the trend statistic from
  `survdiff` `$obs`, `$exp`, and `$var` values, with default and custom score
  cases and an equal-score unavailable case. Added unit tests for invariance,
  unavailable cases, validation, and API tests for defaults, explicit scores,
  invalid mappings, saved analyses, and async jobs.
- Updated the frontend survival params and result types, added per-group trend
  score inputs to `SurvivalPanel`, and added a trend result section to
  `SurvivalResultView`. Updated `docs/stats/survival.md`.

### Phase 4 — Survival tables: Cox proportional hazards

- Extended Survival tables with `covariate` columns after the event column.
  At most one `group` column is allowed; Kaplan-Meier ignores covariates; CSV
  import marks columns after the third as covariates; the table editor offers
  Group/Covariate roles for columns after event.
- Added pure Cox regression in `app.stats.cox` with `cox_fit`, `cox_models`,
  `cox_checks`, and `cox_summary`: Efron or Breslow ties, numeric and
  categorical covariates with first-seen reference levels, listwise exclusion
  of rows with missing covariates, time-0 and missing time/event notes,
  coefficient table with hazard ratios and confidence intervals, overall
  likelihood-ratio test, log-likelihood, AIC, and global plus per-term
  proportional-hazards score tests matching R `cox.zph(transform = "km")`.
- Added `POST /api/tables/{table_id}/analyses/cox`, registered the `cox`
  saved-analysis and async-job key, and added `CoxPanel` and `CoxResultView`
  on Survival table pages.
- Added R golden fixture `backend/tests/golden/cox/` generated by `generate.R`
  using `coxph` and `cox.zph` (11 cases covering group only, numeric only,
  mixed predictors, Efron/Breslow ties, missing covariates, confidence level,
  and unavailable cases), plus unit tests and API tests for table roles,
  validation, saved analyses, jobs, and owner scoping.
- Documented formulas, reference, and limits in `docs/stats/cox.md`; updated
  `docs/stats/survival.md` and ADR 0004.

### Phase 4 — Survival tables: Kaplan-Meier confidence bands and at-risk table

- Added `show_confidence_bands` and `show_at_risk_table` to
  `SurvivalGraphParams`, both defaulting to `false`. Bands reuse the survival
  analysis `ci_lower`/`ci_upper` as shaded step bands with no separate
  confidence level. The at-risk table is a Plotly table trace under a shortened
  y-axis domain.
- Added checkboxes and state for both options in `SurvivalGraphPanel`, and
  updated `SurvivalGraphParams` in the frontend API client.
- Added unit and API tests for band and table traces, updated golden graph
  tests and default-params checks, and updated `docs/stats/survival.md` and
  ADR 0005.

### Phase 4 — Survival tables: Kaplan-Meier annotations

- Added `show_median_annotations` and `show_log_rank_annotation` to
  `SurvivalGraphParams`, both defaulting to `false`. The annotations reuse the
  survival analysis medians and log-rank result and sit at the top-left in
  paper coordinates, with the median above the log-rank line. Unreached medians
  show `not reached`; an unavailable log-rank test shows
  `Log-rank test: not available`. Annotation text reuses the existing
  statistic and p-value formatters.
- Added annotation checkboxes to `SurvivalGraphPanel`, unit tests for
  annotation text, defaults, unreached medians, and unavailable log-rank
  results, and updated API tests, `docs/stats/survival.md`, and ADR 0005.
- Fixed double escaping of group names in the median annotation: the text is
  built unescaped and the annotation helper escapes each line once. Added a
  test with a group name containing `&` and angle brackets.

### Phase 4 — Parts-of-whole tables: analysis and pie/donut graphs

- Added table kind `parts_of_whole` with a label column first and one
  non-negative numeric value column. Table create/update, cell updates, and CSV
  import validate value cells and return HTTP 422 for negative, non-numeric, or
  non-finite values. The table editor hides column add/remove for this kind and
  the frontend offers Parts of whole tables for create and import.
- Added `app.stats.parts_of_whole` and `parts_of_whole_models`: pure analysis
  with explicit empty `PartsOfWholeParams` echoed in results, blank-row ignoring,
  `Row N` labels, blank values as zero, slice value, proportion (`x / sum(x)`
  matching base R `prop.table`), and percent, totals, notes, checks, and a
  plain-language summary. A zero total makes proportions unavailable.
- Added R golden fixture `backend/tests/golden/parts_of_whole/` generated by
  `generate.R` with base R `prop.table` (six cases), plus golden tests, unit
  tests, and API tests.
- Added `POST /api/tables/{table_id}/analyses/parts-of-whole`, registered the
  `parts-of-whole` key for saved analyses and async jobs, and added
  `PartsOfWholePanel` and `PartsOfWholeResultView` on Parts-of-whole tables.
- Added `app.graphs.pie` and `pie_models`: `PieGraphParams` (`graph_type` in
  `pie`/`donut`, `hole`, `show_labels`, `show_legend`, `PieGraphStyle` with a
  default 10-color `series_colors` palette that repeats for extra slices). The
  builder plots one pie trace from the validated parts-of-whole analysis in slice
  order, escapes labels, handles zero-total and more-than-50-slice notes, and
  uses `tables.graph_settings`.
- Added `POST /api/tables/{table_id}/graphs/pie` plus export and settings
  endpoints, and frontend `PieGraphPanel` above the parts-of-whole analysis panel.
  Added unit and API tests for defaults, style, donut hole, export, settings,
  validation, recomputation, and owner scoping. Documented formulas and limits
  in `docs/stats/parts_of_whole.md` and `docs/graphs/pie.md`; updated ADR 0004,
  0005, 0006, and 0007.

### Phase 4 — ROC curves: analysis and graph

- Added `app.stats.roc` and `roc_models`: pure ROC analysis for Column and
  Grouped tables with explicit `RocParams` (`positive_group` default 1,
  `negative_group` default 0, `alpha` default 0.05, `confidence_level` default
  0.95; groups must be distinct). Higher values indicate the positive group.
  Groups reuse `resolve_grouped_columns` and `parse_pooled_group`; results echo
  all groups, the selected negative and positive groups, availability, AUC,
  DeLong standard error, DeLong confidence interval, z statistic and p-value for
  AUC = 0.5, ROC curve points (threshold, sensitivity, specificity with `null`
  for `±Inf`), notes, checks, and a plain-language summary.
- Added R golden fixture `backend/tests/golden/roc/` generated by `generate.R`
  using `pROC` 1.19.1 (`roc`, `auc`, `var`, `ci.auc(method = "delong")`) with 11
  cases covering ties, perfect and reversed separation, a low AUC with an
  interval clamped at 0, a 90% interval with alpha 0.01, one value per group,
  all-tied values, missing/non-numeric cells, and an empty group. The golden
  test was written first and compares group counts, availability, AUC, SE, CI,
  z, p-value, and every curve point to R.
- Added `POST /api/tables/{table_id}/analyses/roc`, registered the `roc` key for
  saved analyses and async jobs, and added `RocPanel` and `RocResultView` to
  Column and Grouped table pages.
- Added `app.graphs.roc` and `roc_models`: `RocGraphParams` (`analysis`,
  `show_diagonal`, `show_auc_annotation`, `RocGraphStyle` with
  `1 - specificity`/`Sensitivity` axis titles and `line_width`). The builder
  plots the ROC curve from the validated analysis against a dashed chance line,
  fixes axes to `[0, 1.02]`, and adds an optional AUC annotation.
- Added migration `0016_roc_graph_settings` with `tables.roc_graph_settings`,
  `POST /api/tables/{table_id}/graphs/roc` plus export and settings endpoints,
  and frontend `RocGraphPanel` above the ROC analysis panel on Column and
  Grouped table pages. Settings are isolated from primary Column/Grouped and
  volcano settings on the same table.
- Added unit and API tests for ROC analysis, grouped pooling, validation,
  DeLong edge cases, graph defaults/style/annotation/unavailability, export,
  settings, saved analyses, jobs, and owner scoping. Documented formulas,
  reference, and limits in `docs/stats/roc.md` and `docs/graphs/roc.md`; updated
  ADR 0004, 0005, 0006, and 0007.

### Phase 4 — Bland-Altman plots: analysis and graph

- Added `app.stats.bland_altman` and `bland_altman_models`: pure Bland-Altman
  agreement analysis for XY tables with exactly one X (reference) and one Y
  (comparison) column, with the difference fixed as `Y - X` and the pair mean
  `(X + Y) / 2`. Explicit `BlandAltmanParams` (`confidence_level` default 0.95,
  `alpha` default 0.05). Results echo the X/Y columns, pair counts, availability,
  bias, sample SD of differences, bias standard error, bias CI, t/df/p-value,
  limits of agreement and their CIs, points, notes, checks, and a summary.
  Handles `n < 2`, zero SD, non-numeric pairs, and extreme-value scaling.
- Added R golden fixture `backend/tests/golden/bland_altman/` generated by
  `generate.R` using base R 4.6.2 (`t.test`, `qnorm`, `qt`, `sd`) plus the
  Bland and Altman (1999) limit-of-agreement interval formula, with 9 cases. The
  golden test was written first and compares bias, SD, SE, CIs, t, df, p-value,
  limits of agreement, limit CIs, points, checks, and summary to R.
- Added `POST /api/tables/{table_id}/analyses/bland-altman`, registered the
  `bland-altman` key for saved analyses and async jobs, and added `BlandAltmanPanel`
  and `BlandAltmanResultView` to XY table pages with one X and one Y column.
- Added `app.graphs.bland_altman` and `bland_altman_models`:
  `BlandAltmanGraphParams` (`analysis`, `show_bias_line`, `show_loa_lines`,
  `show_zero_line`, `show_annotations`, and `BlandAltmanGraphStyle` with
  `Mean of measurements`/`Difference (Y - X)` axis titles and `line_width`). The
  builder plots pair means against differences from the validated analysis with
  zero, bias, and limit-of-agreement lines and an optional summary annotation.
- Added migration `0017_bland_altman_graph_settings` with
  `tables.bland_altman_graph_settings`, `POST /api/tables/{table_id}/graphs/bland-altman`
  plus export and settings endpoints, and frontend `BlandAltmanGraphPanel` above
  the analysis panel. Settings are isolated from primary XY and ROC settings on
  the same table.
- Added unit and API tests for Bland-Altman analysis, validation, edge cases,
  graph defaults/style/options/unavailability, export, settings isolation, saved
  analyses, jobs, and owner scoping. Documented formulas, reference, and limits in
  `docs/stats/bland-altman.md` and `docs/graphs/bland-altman.md`; updated ADR 0004,
  0005, 0006, and 0007.

### Phase 4 — Bland-Altman proportional bias check

- Added a proportional bias check to `compute_bland_altman`: ordinary least
  squares regression of the differences on the pair means with slope, intercept,
  slope standard error, slope confidence interval, t, df `n - 2`, and p-value
  for zero slope, using the existing `confidence_level` and `alpha`.
  `proportional_available` is false with a note when there are fewer than three
  pairs, the pair means have zero variance, or values overflow. Zero residuals
  keep slope, intercept, and interval with slope SE 0 and null t/p. Added a
  Proportional bias check and summary sentence.
- Extended the R golden fixture with `proportional_bias.csv`, `equal_means.csv`,
  and `three_pairs.csv`; `generate.R` uses base R `lm`, `summary`, and `confint`.
  The golden test was extended first and now covers 12 cases.
- Added `show_proportional_bias_annotation` (default false) to
  `BlandAltmanGraphParams` and the graph annotation, with a checkbox in
  `BlandAltmanGraphPanel`. Added the proportional bias table to
  `BlandAltmanResultView` and updated unit, graph, and API tests and
  `docs/stats/bland-altman.md`, `docs/graphs/bland-altman.md`, ADR 0004, and
  ADR 0005.

### Phase 4 — Area under the curve for XY tables

- Added `app.stats.area_under_curve` and `area_under_curve_models`: trapezoidal
  area under the curve for XY tables with exactly one X column and at least one Y
  column, using `np.trapezoid` (`ys - baseline` against `xs`) to match R
  `pracma::trapz`. `AreaUnderCurveParams` has `baseline` (default 0.0), plus
  `x_from`/`x_to` for partial AUC over an X range, `interpolate_boundaries`
  for optional linear interpolation at the boundaries, `normalize` for AUC
  divided by the X span, and `bootstrap_replicates` (capped at 10,000),
  `bootstrap_seed`, and `confidence_level` for a seeded bootstrap confidence
  interval (percentile method, resampling pairs and sorting within each
  replicate) with a two-sided p-value for `AUC = 0`. Results echo the X/Y
  columns, pair counts (including missing and non-numeric pairs), AUC per Y
  column (or a note), normalized AUC, AUC CI bounds, bootstrap p-value,
  assumption checks, and a plain-language summary. Handles fewer than two
  paired observations and zero-variance X.
- Added R golden fixture `backend/tests/golden/area_under_curve/` with cases for
  baseline 0 (AUC 16.0) and baseline 1 (AUC 12.0), plus missing and non-numeric
  pairs and a partial-AUC case (AUC 8.5). Golden test compares pair counts, AUC,
  notes, checks, and summary.
- Added `POST /api/tables/{table_id}/analyses/area-under-curve`, registered the
  `area-under-curve` key for saved analyses and async jobs, and added
  `AreaUnderCurvePanel` and `AreaUnderCurveResultView` to XY table pages with one
  X column. The panel supports saving the analysis.
- Added unit and API tests for AUC, validation, edge cases, partial AUC,
  bootstrap reproducibility and CI bounds, saved analyses, and owner scoping.
  Documented formulas and reference in `docs/stats/area-under-curve.md`.
- Added a backend-built AUC curve graph with shaded area, baseline, and selected
  X range, plus export and saved settings; added frontend panel and API tests.

### Phase 5 — Multiple variables table kind

- Added the `multiple_variables` table kind for mixed numeric and text columns.
  Columns keep role `value`; cells accept any text with no row-level type checks.
  New tables default to three value columns (`Column 1` to `Column 3`) and 10 rows.
  Create, rename, delete, structural patches, cell updates, and CSV/TSV import work
  with the existing table routes; CSV import assigns role `value` to every column.
- Added migration `0018_widen_table_kind` to grow `tables.kind` from 16 to 32
  characters, and updated the model and API schema.
- Added API tests for defaults, role validation, mixed numeric/text cells, CSV
  import, rename/delete, and owner scoping, plus a migration column-length check.
- Added the kind to the frontend table creation and import selectors, table page
  label, and kind routing (no analysis or graph panels yet). Updated ADR 0003.

### Phase 5 — Logistic regression on Multiple variables tables

- Added analysis `logistic-regression` for `multiple_variables` tables. The user picks
  one binary outcome column and one or more predictor columns. Columns are detected as
  numeric when every non-missing value parses as a finite number; otherwise they are
  categorical. Every categorical column, including the outcome, needs an explicit
  reference level. The result echoes the outcome levels, predictor coding, levels,
  reference levels, listwise row counts, coefficients (log odds, standard error, Wald
  z, p-value, confidence interval, odds ratio and interval), log-likelihoods,
  deviances, AIC, McFadden pseudo-R squared, and the likelihood-ratio test.
- Fit uses statsmodels 0.15.0 `Logit` (BSD-3-Clause, added to dependencies and
  `docs/licenses.md`). Complete or quasi-complete separation and non-convergence
  return an unavailable result with a note. Assumption checks cover complete rows,
  binary outcome, both classes, reference levels, events per coefficient (warning
  below 10), convergence/separation, and independence.
- Added golden fixture `backend/tests/golden/logistic_regression/` from base R 4.6.2
  `glm(family = binomial())` with 8 cases (numeric predictors, narrow CI, single
  predictor, outcome not first, categorical reference, two categorical references,
  missing rows, complete separation). The golden test checks both R values and a
  statsmodels `Logit` fit on the same encoded design. Added unit and API tests,
  including saved analyses and input validation, and added the analysis to the
  registry, service, and `/api/tables/{table_id}/analyses/logistic-regression`.
- Added `LogisticRegressionPanel` and `LogisticRegressionResultView` and showed the
  panel on Multiple variables table pages. Added `docs/stats/logistic-regression.md`
  and updated ADR 0004.

### Phase 5 — Calculated columns on Multiple variables tables

- Added optional `formula` on Multiple variables `value` columns. Formulas use
  same-row `[Column title]` references, the safe AST evaluator operators and functions,
  and an optional leading `=`. Unknown or ambiguous references, unsafe syntax, blank
  formulas, cycles, and formulas on other table kinds return HTTP 422.
- Added `app/services/calculated_columns.py` for normalization, dependency order,
  cycle detection, vectorized evaluation, 12-significant-digit formatting, and blank
  cells for missing, text, or non-finite row results. Computed values are stored in
  rows and recomputed on create, cell updates, row/column patches, and batch cell
  updates. Calculated cells are read-only through the cell update endpoint, and
  renaming or deleting a referenced column is rejected.
- Added frontend formula input for the active column on Multiple variables tables,
  read-only calculated cells, paste skipping of calculated cells, and server refresh
  of calculated cells after source edits and structure changes. Updated ADR 0003 and
  added `docs/formulas/calculated-columns.md`.
- Added unit tests for formula parsing and evaluation, safe syntax rejection,
  references, formatting, dependencies, forward references, and cycles, plus API tests
  for creation, recompute, read-only cells, formula changes, rename/delete rejection,
  cycles, unsafe and blank formulas, and wrong table kinds.

### Phase 5 — Table subsets (data wrangling, part 1)

- Added `POST /api/tables/{table_id}/subset` to create a new table in the same project
  from explicit selected column indices, explicit row selection (`all`, zero-based
  half-open `range`, or unique ordered `indices`), and AND conditions. Conditions use
  structured operators (`equals`, `not_equals`, ordering comparisons, `contains`) and
  text values; missing cells never match, numeric comparisons require finite numbers,
  and ordering operators reject non-numeric values. Conditions apply after row
  selection and may use unselected columns.
- Added `app/services/table_subset.py` and `create_table_subset` in the tables service.
  Selected columns are validated for the table kind, calculated columns keep formulas
  only when all referenced columns are selected, and kept formulas are recomputed on
  the new rows. The source table is unchanged; zero-row results are allowed.
- Added `SubsetPanel` on the table page with column checkboxes, row mode controls,
  condition rows, a new-table link, and project table-list invalidation. Added
  `docs/tables/table-subsets.md`, updated ADR 0003 and AGENTS.md.
- Added unit tests for column/row validation, all condition operators, missing cells,
  AND conditions, unselected condition columns, and formula references, plus API tests
  for creation, source immutability, listing, formula retention/rejection, validation,
  table-kind column rules, and owner scoping.

### Phase 5 — Table reshape (data wrangling, part 2)

- Added `POST /api/tables/{table_id}/reshape` to create a new table in the same project
  with a chosen table kind, which may be the same as the source kind. The request sets
  an explicit `name`, `target_kind`, and one mapping per source column
  (`source_column_index`, `title`, `role`, `group`). Each source column must be mapped
  exactly once; titles are trimmed and must not be blank, and blank group text becomes
  `null`. Rows and cell text are copied in the mapped column order, so this slice
  changes the table kind and column metadata, not the values (no pivot, unpivot, or
  transpose).
- Added `app/services/table_reshape.py` and `create_table_reshape` in the tables
  service. The new columns use the target kind rules, target kind cell rules are
  validated (contingency counts, survival time/event, parts-of-whole values), and
  calculated columns keep formulas only for `multiple_variables` targets, where they
  must still refer to the same source columns and are recomputed on the new rows. The
  source table is unchanged; zero-row results are allowed.
- Added `ReshapePanel` on the table page with new name, target kind, and per-column
  title, role, and group inputs, a new-table link, and project table-list invalidation.
  Added `docs/tables/table-reshape.md`, updated ADR 0003 and AGENTS.md.
- Added unit tests for mapping order, title/group trimming, role assignment, formula
  metadata and reference checks, and mapping validation, plus API tests for creation,
  source immutability, listing, formula retention/recompute/reference rejection/
  target-kind rejection, target-kind column and cell rules, validation errors, and
  owner scoping.

### Phase 5 — Table value reshape (data wrangling, part 3)

- Added `POST /api/tables/{table_id}/wide-to-long` to create a Multiple variables
  table by stacking chosen value columns into one value column with an explicit
  label column and explicit name and value column titles. Key columns are copied
  as value columns. Added `POST /api/tables/{table_id}/long-to-wide` to create a
  Grouped table where unique name values become columns (title and group equal to
  the name, first-appearance order) and unique key tuples become rows. Rows and key
  cells are copied as they are; missing cells stay `null`. Keys and names are
  compared as trimmed text, and an empty cell is one `null` key.
- Added `app/services/table_value_reshape.py` (`build_wide_to_long`,
  `build_long_to_wide`, `TableValueReshapeError`) and `create_table_wide_to_long`
  and `create_table_long_to_wide` in the tables service. Both operations reject
  invalid indices, repeats, key/value overlaps, unlisted source columns, blank
  labels or titles, duplicate value labels, blank name cells, and duplicate key
  and name pairs with HTTP 422. Results are limited to 10,000 rows and 500 columns. Source calculated
  columns are copied as plain values without formulas. The source table is
  unchanged.
- Added `ValueReshapePanel` on the table page with a layout switch, new name,
  key and value column choices, label and title inputs, a new-table link, and
  project table-list invalidation. Added `docs/tables/table-value-reshape.md`;
  updated `docs/tables/table-reshape.md`, ADR 0003, and AGENTS.md.
- Added unit tests for row and column order, labels, `null` cells, empty keys,
  trimmed matching, formula removal, limits, and validation, plus API tests for
  creation, source immutability, listing, calculated value copy, validation
  errors, and owner scoping.

### Phase 5 — Principal component analysis on Multiple variables tables

- Added analysis `pca` for `multiple_variables` tables. The user picks two or more
  value columns, the number of components to report, and whether to run Horn's
  parallel analysis with explicit replicates, percentile, and seed. Rows with a blank
  or non-numeric selected value are excluded listwise and counted. PCA uses the
  correlation matrix (columns centered and scaled by sample SD).
- Results report variable means and sample standard deviations, all positive-component
  eigenvalues, variance proportions and cumulative proportions, Kaiser retention
  (eigenvalue > 1), Horn parallel-analysis thresholds and retention, and loadings and
  scores for the reported components. Eigenvector signs use the deterministic rule
  that the largest absolute loading is positive, with the first selected variable
  breaking ties. Components with zero variance are omitted; reported component count
  is capped at the number of positive components.
- Added `app/stats/pca.py`, `pca_models.py`, `pca_checks.py`, `pca_summary.py`, and
  `pca_parallel.py`. Parallel analysis draws seeded standard-normal samples, compares
  observed eigenvalues with component-wise percentile thresholds (linear
  interpolation), and rejects requests over 50,000,000 row-column-replicate cells with
  HTTP 422. Added `app/graphs/pca_plots.py` for scree, loading heatmap, and distance
  biplot figures (raw scores and unit-length loading arrows, matching R
  `biplot(prcomp(...), scale = 0)`).
- Added the analysis to `services/analyses.py`, `services/analysis_registry.py`, the
  selected-column input fingerprint, and `/api/tables/{table_id}/analyses/pca`.
- Added golden fixture `backend/tests/golden/pca/` with a base R 4.6.2 generator using
  `prcomp(..., scale. = TRUE)` and `eigen(cor(...))` for four cases (basic with
  parallel analysis, small n, missing/non-numeric rows, two columns). Parallel-analysis
  thresholds are cross-checked with a fixed shared normal matrix; seeded production
  reproducibility is tested separately. Added unit, plot, fingerprint, and API tests,
  including saved analyses, validation, constant-column unavailable results, and owner
  scoping.
- Added `PcaPanel` and `PcaResultView` on Multiple variables table pages, client types
  and `computePca`, saved-analysis result rendering, and analysis table/figure exports.
  Added `docs/stats/pca.md` and updated ADR 0004 and AGENTS.md.

### Backend numerical robustness fixes

- Descriptive coefficient of variation now scales the reported mean consistently, so
  cancellation no longer makes `cv_percent` depend on row order or become `null`.
  Added a fixed cancellation unit test and documented the behavior in
  `docs/stats/descriptive.md`.
- Multiple linear regression now sorts rows into a canonical order for the fit and
  restores input row order in all per-row outputs. Near-collinear fits therefore give
  row-order-invariant standard errors, and shuffled rows keep per-row outputs aligned.
  Added fixed unit tests and documented the behavior in
  `docs/stats/multiple-linear-regression.md`.
- Simple linear regression now clamps `r_squared` to at least zero, so floating-point
  rounding noise cannot produce a value below the valid lower bound. Added a fixed
  unit test for the failing case `[1e-12, 1.5, 0.0]` and documented the clamp in
  `docs/stats/simple-linear-regression.md`.
- Multiple linear regression now clamps R squared to at least zero. Weighted
  nonlinear R squared clamps only tiny negative rounding values to zero, because
  nonlinear models can legitimately fit worse than the weighted mean. Added fixed
  unit tests for a 5-row multiple regression design and for the nonlinear linear
  equation on the cancellation data, and updated the multiple linear regression,
  nonlinear regression, and nonlinear model comparison docs.
- Multiple linear regression now computes the inverse diagonal and intercept
  factor as nonnegative SVD sums of squares. This fixes a square-root domain
  error on valid near-collinear inputs. Added a fixed 4-row test that checks for
  finite, positive standard errors.
- Multiple linear regression now clamps tiny negative F statistics from the R
  squared rounding cancellation to zero. Added a fixed 5-row test that checks
  `f_statistic == 0` and `f_p_value == 1`.
- The full backend test suite passes on commit `09ac8f3`.
- Nonlinear regression, shared-parameter global nonlinear regression, and global
  nonlinear model comparison now compute parameter standard errors and covariance
  from the Jacobian SVD (`J = U S V^T`, covariance `V S^-2 V^T * sigma^2`) through
  the shared `jacobian_covariance` helper. Near-collinear fits above the rank
  threshold keep finite positive standard errors instead of failing on a negative
  rounding term from `inv(J^T J)`. Added near-collinear unit tests for all three
  fits with nearly equal two-phase decay rates, and updated the nonlinear regression
  and global nonlinear model comparison docs.
- Added an R golden case with near-collinear X values (`input_near_collinear_linear.csv`)
  that checks the SVD covariance standard errors, t statistics, p-values, and
  confidence intervals against base R `nls`. Poorly determined fits are covered
  by `test_poorly_determined_fit_omits_confidence_band_with_note`. Added a
  direct unit test for the `max(n, p) * machine_epsilon * largest_singular_value`
  rank-tolerance boundary.
- Audited the remaining matrix inverse, solve, and square-root sites in `app/stats`:
  all are guarded (LinAlgError handling, nonnegative variance checks, clamping);
  no unguarded square-root site was found.
- Generalized the SVD helper into `app/stats/stable_linear_algebra.py` with
  `svd_scaled_basis`, `svd_inverse`, and `svd_solve` sharing one rank tolerance;
  nonlinear regression now calls `svd_scaled_basis` through its covariance helper.
- Cox regression now uses the SVD helpers for Newton steps, the covariance
  inverse, and proportional-hazards quadratic forms. Added an R golden case with
  near-collinear numeric covariates (`near_collinear.csv`) and unit tests for the
  shared helper and near-collinear finite standard errors.
- Repeated-measures mixed model now uses the SVD helpers for per-subject
  covariance inverses, the fixed-effect gram solve and inverse, and residual and
  Cook-distance solves. Added a near-collinear R golden case (`near_collinear.csv`),
  an analytic profile-likelihood gradient, and full-precision variance extraction
  in the golden generator (since `VarCorr()` rounds to 7 significant digits).
  Added a unit test for near-collinear finite standard errors and updated the
  mixed-model doc.
- Survival analysis now uses the shared SVD helper for the log-rank covariance
  solve. Added an R golden case with a near-collinear reduced log-rank covariance
  (`near_collinear.csv`, condition number about 2.1e4), a unit test for the finite
  statistic, and updated the survival doc.
- Repeated-measures ANOVA sphericity diagnostics now check the reduced QR contrast
  basis for rank and finite values, guard the symmetric eigenvalue decomposition
  against `LinAlgError` and non-finite values, and share one singular-matrix
  unavailable result. Added an R golden case with a near-collinear contrast
  (one condition almost an exact linear combination of the other three,
  smallest-to-largest contrast eigenvalue ratio about `2.8e-7`), a unit test for
  finite sphericity values, and updated the repeated-measures ANOVA doc.

- Slice: Rank-aware repeated-measures two-way ANOVA sphericity. Applied the same compact QR finite/rank checks, guarded `eigvalsh`, and shared `singular()` helper as the one-way repeated-measures ANOVA slice to `repeated_measures_two_way_anova.py` and its R generator. Added the `near_collinear_sphericity` golden case (2x4, smallest-to-largest contrast eigenvalue ratio about `2.7e-7`) and a unit test; raised golden case count to `>= 11`. Updated `docs/stats/repeated-measures-two-way-anova.md`.
- Slice: Trim low-value numerical guards and centralize regression SVD. Removed the added PCA, Dunnett, and repeated-measures mixed-model linear-algebra guards and their mock-only tests. Centralized multiple linear regression SVD through `svd_scaled_basis` in `stable_linear_algebra.py`. Kept repeated-measures and regression guards. Full backend suite passed. Commits: `158a132`, `0a492aa`, `7824cc8`.
- Slice: Shared sphericity helper. Added `repeated_measures_sphericity.py` with `sphericity_eigenvalues()` and used it in both repeated-measures ANOVA modules. Added a focused unit test. Ruff, mypy, and affected tests passed.

- Slice: Audit linear-algebra rank tolerances. Reviewed all call sites in `app/stats`: `svd_scaled_basis`/`svd_inverse`/`svd_solve` (shared tolerance `max(rows, cols) * eps * largest singular value`), `np.linalg.lstsq(rcond=None)` (two-way ANOVA, nonlinear equation starts, compare slopes/intercepts), and `np.linalg.matrix_rank` (logistic). All use the same default tolerance. Aligned `logistic_regression_fit` to call `svd_scaled_basis` instead of `np.linalg.matrix_rank`, so the collinearity gate shares one rank tolerance and LinAlgError handling. Ruff, mypy (278 files), and logistic unit tests passed.

- Slice: Real-data degenerate tests for regression guards. Added helper-level tests using actual collinear/non-finite data (not monkeypatching) for `fit_cox` (collinear and non-finite designs raise `CoxFitError`), `fit_multiple_linear` (collinear and zero-variance predictors return unavailable), and `fit_logistic` (collinear design returns unavailable). Ruff, mypy, and affected tests passed.

- Slice: Direct one-sample Wilcoxon golden fixture. Added `backend/tests/golden/one_sample_wilcoxon/` with `input.csv`, base R 4.6.2 `generate.R` calling `wilcox.test`, committed `expected.json`, and `test_one_sample_wilcoxon_golden.py` that calls `compute_wilcoxon_test` directly for exact/asymptotic paths, zeros, ties, alternatives, and continuity correction. Updated `docs/stats/one-sample.md`. Ruff and the focused golden test passed.

- Slice: Spot-audit field-level golden coverage for repeated measures, PCA, and nonlinear regression. Added mixed-model golden fields and comparisons for group summaries, log-likelihoods, AIC/BIC, omnibus, variance components, and random effects. Fixed the mixed-model scaling error so reported log-likelihood, AIC, and BIC use original data units. Added PCA parallel-retention flag and count comparisons, two-way repeated-measures cell-note comparisons, nonlinear echoed-params comparisons, and nonlinear parameter-comparison estimate/SE/df field comparisons. Updated `docs/stats/repeated-measures-mixed-model.md`. Golden tests passed.

- Slice: Remaining nonlinear golden coverage. Extended the nonlinear parameter-comparison and global nonlinear model-comparison R generators and tests to compare each dataset's full fit results and residual diagnostics against base R. Nonlinear parameter comparison now checks all fit parameters (t, p-value, confidence limits), R squared, residual standard error, Shapiro-Wilk, sign-runs statistics, and the residual sequence. Global model comparison now checks per-Y diagnostics. Also added residual diagnostics comparisons for the custom nonlinear and custom global nonlinear fixtures. Updated `docs/stats/nonlinear-parameter-comparison.md`, `docs/stats/global-nonlinear-model-comparison.md`, and `docs/stats/nonlinear-regression.md`. Focused golden tests passed.

- Slice: Custom nonlinear fields and plot traces. Extended the custom nonlinear and custom global R generators with confidence bands, prediction bands, residual points, residual order, and normal Q-Q values. Golden tests now compare those fields and the global fit, residual plot, and XY graph traces against base R values. Extracted shared uncertainty helpers and reused them in the main nonlinear generator. Updated `docs/stats/nonlinear-regression.md`. Focused golden tests passed.

- Slice: Consolidate nonlinear golden test helpers. Moved repeated nonlinear assertions (`_assert_close`, `_assert_rout`, `_assert_parameters`, `_assert_curve`, `_assert_interpolations`, `_assert_residual_points` helpers) into `backend/tests/golden/nonlinear_golden_checks.py` with optional tolerance overrides. Reused shared helpers in main, custom, custom-global, and global model comparison tests. Added `assert_trace_points` for plot traces. Type-hinted shared helper modules. Full golden suite passed.

- Slice: Shared golden helpers for ANOVA, regression, and PCA tests. Added `backend/tests/golden/golden_checks.py` with shared `assert_close`, `assert_normality`, and `load_rows` helpers. Migrated local close and normality helpers in ANOVA, posthoc, regression, and PCA golden tests to delegate to the shared helpers with their original tolerances. `nonlinear_golden_checks.py` now re-exports the shared helpers. Full golden suite passed.

- Slice: Shared golden helpers for survival, ROC, parts-of-whole, effect-sizes, and graph tests. Migrated local close helpers in those golden tests to delegate to `golden_checks.assert_close` with their original tolerances. Full golden suite passed.

- Slice: Shared golden sequence checks. Added `golden_checks.assert_close_sequence` with per-index labels and length checks. Moved all remaining direct `pytest.approx` checks in golden tests onto shared close helpers with their original tolerances. Full golden suite passed.

- Slice: Golden CI gate. Added a dedicated `golden` CI job that runs ruff on golden tests, mypy strict on `tests/golden`, regenerates golden fixtures and checks for drift, and runs the full golden suite. Typed the remaining golden test helpers so mypy strict passes on all golden test files. Full golden suite passed.

- Slice: Shared golden CSV loading. Added `golden_checks.load_table` for normalized header-and-rows CSV loading and made `load_rows` delegate to it. Removed the repeated `_load_input`/`_load_table` CSV readers from golden tests; input-model builders now call the shared loader. Coverage and tolerances are unchanged. Full golden suite passed.

- Slice: Shared golden expected JSON loading. Added `golden_checks.load_expected` and migrated golden tests from inline `json.loads((GOLDEN_DIR / "expected.json").read_text(...))` and local `_load_expected` helpers to the shared loader. Removed now-unused `json` imports. Coverage and tolerances are unchanged. Full golden suite passed.

- Slice: Golden fixture guard. Added `scripts/check_golden_fixtures.py` and wired it into CI and pre-commit so every golden fixture directory must contain `expected.json` and at least one CSV input before the suite runs. The guard also checks that every CSV file referenced by `expected.json` and every CSV or JSON fixture named in golden test code exists, and that each test's `GOLDEN_DIR` exists.

- Slice: Golden guard tests. Added focused unit tests for the golden fixture guard and shared-loader guard. They cover missing fixture files, missing referenced CSV files, and direct CSV or expected JSON reads. Unit tests passed.

- Slice: Shared JSON fixture loader. Added `golden_checks.load_json` and moved the PCA parallel-analysis samples onto it. Extended the shared-loader guard to reject any direct fixture read, not only CSV and `expected.json`. Added focused guard tests and a `load_json` unit test. Unit tests and the PCA golden test passed.

- Slice: Golden fixture content guard. Extended `scripts/check_golden_fixtures.py` to validate fixture content before pytest: JSON files must parse and have an object root, `expected.json` cases must be a list of objects with unique string names when names are present, and CSV files must be non-empty with rows of equal width. Added focused guard tests for bad JSON, bad expected shapes, uneven CSV rows, and empty CSV files. Unit tests and both guard scripts passed.

- Slice: Unused golden fixture guard. Extended `scripts/check_golden_fixtures.py` to report fixture directories that no golden test uses and CSV or JSON fixture files that no test, default loader call, or `expected.json` reference uses. Added focused guard tests for unused fixture files and directories. Unit tests and both guard scripts passed.

- Slice: Fixture name scope guard. Restricted fixture-name detection in `scripts/check_golden_fixtures.py` to shared loader calls and `GOLDEN_DIR` `/` path joins, so strings in test messages and unrelated path joins do not require fixture files. Added focused guard tests for ignored message strings, unrelated path joins, and path-join fixtures. Unit tests and both guard scripts passed.

- Slice: JSON expected references. Extended `scripts/check_golden_fixtures.py` so JSON fixture files referenced by `expected.json` must exist and count as used, not only CSV references. Added focused guard tests for missing JSON references and used JSON references. Unit tests and both guard scripts passed.

- Slice: Broader shared-loader guard. Extended `scripts/check_golden_shared_loaders.py` to catch `read_*` methods, extra NumPy and SciPy readers, reader imports, helper references, and `getattr` reader calls. Added a named `EXEMPTIONS` map keyed by relative file and read name, with focused tests. Unit tests and both guard scripts passed.

- Slice: Shared loader shape checks. Extended `backend/tests/golden/golden_checks.py` so `load_table` rejects empty and uneven CSV files and `load_json` rejects non-object JSON roots, with the file path in each error. Added focused loader tests and verified the golden suite. Unit tests, golden suite, and mypy passed.

- Slice: Shared golden shape rules. Moved the CSV non-empty and row-width rules and the JSON object-root rule into `backend/tests/golden/golden_shapes.py`. Both `scripts/check_golden_fixtures.py` and `backend/tests/golden/golden_checks.py` now call these helpers, so guard and loader checks share one set of messages. Updated focused guard tests. Unit tests and both guards passed.

- Slice: Golden generator guard. Extended `scripts/check_golden_fixtures.py` so every golden fixture directory must contain a non-empty `generate.R`. Added focused guard tests for a missing generator and blank generator content. Updated guard tests and fixture setup. Both guard scripts and focused tests passed.

- Slice: Golden generator input guard. Extended `scripts/check_golden_fixtures.py` so generator input references must point inside the fixture directory and exist as files. Added focused guard tests for existing, missing, and outside inputs, plus ignored comments. Both guard scripts and focused tests passed.

- Slice: Local golden guard order. Updated `scripts/check_golden.sh` to run both golden guard scripts before the R generators, so local golden runs fail early on broken fixtures or bypassed loaders. Updated README golden check notes. Shell syntax check and both guards passed.

- Slice: Helper fixture usage guard. Extended `scripts/check_golden_fixtures.py` to scan all golden Python files, not only `test_*.py`, and to resolve module-level string constants used as fixture names. Helper fixture names now count as used, and constants are checked like literal fixture names. Added focused guard tests for helper and constant references. Both guard scripts and focused tests passed.

- Slice: Generator CSV coverage guard. Extended `scripts/check_golden_fixtures.py` so every CSV in a fixture directory must be read by that directory's `generate.R`. Added a focused guard test for an unread CSV and updated fixture test setup. Both guard scripts and focused tests passed.

- Slice: Golden test loader guard. Extended `scripts/check_golden_fixtures.py` so every golden `test_*.py` file must call a shared loader, not only define `GOLDEN_DIR`, and added `load_expected` to the loader calls. Added focused guard tests. Both guard scripts and focused tests passed.

- Slice: Stale shared-loader exemptions guard. Extended `scripts/check_golden_shared_loaders.py` so each `EXEMPTIONS` entry must match a detected direct read, and stale entries fail the guard. Added a focused guard test. Unit tests and both guards passed.

- Slice: Missing or empty golden test set guard. Extended both golden guards to fail early with a clear message when the golden directory is missing or has no `test_*.py` files. Added focused tests for both guards. Unit tests and both guards passed.

- Slice: Full golden regeneration change check. Updated `scripts/check_golden.sh` to fail when any golden fixture file changes after regeneration, not only `expected.json`. This catches generated files such as `parallel_normals.json`. Shell syntax check, path check, and both guards passed.

- Slice: Nested golden Python guard. Extended `scripts/check_golden_shared_loaders.py` to fail with a clear message when Python files exist below the golden directory, because the shared-loader check only scans top-level files. Added a focused guard test. Unit tests and both guards passed.

- Slice: Golden R and subprocess guard. Extended `scripts/check_golden_shared_loaders.py` to block `subprocess` and `rpy2` imports and process calls such as `os.system`, `os.popen`, and `os.spawn*`, including `getattr` calls. Added focused guard tests. Unit tests and both guards passed.

- Slice: Golden Python read and parse errors. Extended both golden guards to report clear messages when a golden Python file cannot be read or has invalid syntax, instead of raising a traceback. Added focused tests for both guards. Unit tests and both guards passed.

- Slice: Golden R package setup docs. Documented the R packages that the golden generators need (`mcr`, `multcomp`, `dunn.test`, `emmeans`, `pROC`, `survival`, `nlme`) and the install command in `README.md`. Full `scripts/check_golden.sh` run passed after installing the missing packages.

- Slice: N-way ANOVA on Multiple variables tables. Added `app/stats/n_way_anova*.py` for one response column and 2 to 5 ordered factor columns with all interactions, Type I sequential sums of squares, partial eta squared, observed cell summaries, factor marginal means, checks, and summary. Added `POST /api/tables/{table_id}/analyses/n-way-anova`, saved-analysis registry and fingerprint support, frontend panel/result view, and `docs/stats/n-way-anova.md`. Golden fixture `backend/tests/golden/n_way_anova/` compares 3-way balanced/unbalanced/empty-cell, factor-order, and missing-data cases against base R `aov`. Unit, API, golden tests, ruff, and mypy passed.

- Slice: N-way ANOVA design-column limit. Added a 10,000-column limit on the N-way design matrix with a clear input error before building the matrix, plus a focused unit test and a docs note in `docs/stats/n-way-anova.md`.

- Slice: N-way ANOVA model-adjusted means. Added `app/stats/n_way_anova_means*.py` and shared `n_way_anova_fit.py` for model-adjusted means with proportional weights, residual-based standard errors, residual-df confidence intervals, non-estimable rows reported as unavailable with notes, checks, and summary. Added `POST /api/tables/{table_id}/analyses/n-way-anova-means`, saved-analysis registry and fingerprint support, frontend panel/result view, and `docs/stats/n-way-anova-means.md`. Golden fixture `backend/tests/golden/n_way_anova_means/` compares balanced, unbalanced, reordered, empty-cell, and missing-data cases against R `emmeans` 2.0.5. Unit, API, and golden tests passed.

- Slice: N-way ANOVA pairwise and simple-effect comparisons. Shared adjusted-mean calculations moved to `app/stats/n_way_anova_means_core.py`. Added `app/stats/n_way_anova_comparisons*.py` for pairwise margin comparisons and simple-effect comparisons within by groups, proportional weights, Holm adjustment within each by group over available comparisons, plain confidence intervals, non-estimable rows reported as unavailable with notes, a 10,000-comparison limit, checks, and summary. Added `POST /api/tables/{table_id}/analyses/n-way-anova-comparisons`, saved-analysis registry and fingerprint support, frontend panel/result view, and `docs/stats/n-way-anova-comparisons.md`. Golden fixture `backend/tests/golden/n_way_anova_comparisons/` compares balanced, unbalanced, reordered, empty-cell, missing-data, and three-level cases against R `emmeans` 2.0.5. Unit, API, and golden tests passed.

- Slice: N-way ANOVA adjusted-mean graphs. Added `app/graphs/n_way_anova_means.py` and `_models.py` for one-margin point-and-error plots built from validated adjusted means, with plain confidence intervals and optional Holm comparator brackets from the comparisons analysis for the same margin. Added `POST /api/tables/{table_id}/graphs/n-way-anova-means`, `/export`, and `/settings` routes, executor-backed means and optional comparisons, per-table settings in the shared `graph_settings` slot, frontend `NAwayAnovaMeansGraphPanel`, and `docs/graphs/n-way-anova-means.md`. Unit and API tests cover plotting, CI bars, bracket mapping/filtering/limits, export figure parity, settings, validation, and owner scoping; the golden means test checks plotted values and error bars against R `emmeans`. Ruff, mypy, focused backend tests, and frontend lint/build passed. The panel was checked in local preview on a sample Multiple variables table: the default graph rendered and enabling significant brackets drew one Holm bracket. Review simplified the panel draft state, removed raw-p fallback for brackets, fixed the no-significant note when comparisons were skipped, and kept reset blank for tables with fewer than 3 columns.

- Slice: N-way ANOVA adjusted-mean graph simple-effect brackets. Added `bracket_by` to `NWayAnovaMeansGraphParams`: a non-empty proper subset of the plotted margin's factor positions, in increasing order. The service then sends one comparisons request with margin equal to the remaining plotted margin factors and `by = bracket_by`, so brackets are simple effects with Holm adjustment within each by group. The builder validates the comparison request, combines margin and by level indices in plotted margin order, and raises the existing `GraphInputError` on mismatch or more than 100 brackets. Settings and export use the same params without changes. Frontend graph draft and panel add by-group checkboxes for multi-factor margins and keep the selection aligned with factor and margin changes. Unit, API, and docs were updated (`docs/graphs/n-way-anova-means.md`, `docs/stats/n-way-anova-comparisons.md`, AGENTS.md).

- Slice: Poisson regression on Multiple variables tables. Added `app/stats/poisson_regression*.py` for a non-negative count outcome, numeric or categorical predictors, explicit categorical reference levels, incidence rate ratios, overdispersion reported as a warning only, checks, and summary. Added `POST /api/tables/{table_id}/analyses/poisson-regression`, saved-analysis and fingerprint support, frontend `PoissonRegressionPanel` and `PoissonRegressionResultView`, and `docs/stats/poisson-regression.md`. Golden fixture `backend/tests/golden/poisson_regression/` compares cases against base R `glm(family = poisson())` and statsmodels. Unit, API, golden tests, ruff, mypy, frontend lint/build, and golden guards passed.

- Slice: Bubble plots on Multiple variables tables. Added `app/graphs/bubble_models.py` and `app/graphs/bubble.py` for position/color/size bubble plots, `app/services/bubble_graphs.py` and `app/api/bubble_graphs.py`, frontend `BubbleGraphPanel.tsx`, client types/functions, TablePage wiring, and `docs/graphs/bubble.md`. Graphs support numeric/categorical color columns, square-root size scaling, skipped-row notes, validation, and PNG/SVG/PDF export. Ruff, mypy, frontend lint/build passed. Review fixes added a legend for categorical colors and applied the selected point shape; the panel was checked in local preview.

- Slice: Bubble size legend layout with a numeric color column. Moved the inset size legend to the left margin when a colorbar is shown, removed the unused colorbar x setting, and added a unit test for the numeric-color layout. Ruff, formatting, mypy, and bubble tests passed.

- Slice: Bubble plot color scale controls. Added explicit color palette, automatic or fixed color range, and colorbar title parameters with validation, backend tests, frontend controls, and docs. Ruff, formatting, mypy, bubble tests, and frontend lint/build passed.

- Review: Simplified bubble color range. Removed the separate range mode; both bounds set means fixed, both null means automatic. Updated frontend, tests, and docs.

- Slice: Bubble plot point labels. Added explicit label_source, label_column, and label_position parameters with validation, backend tests, frontend controls, and docs. Labels can use a text column, row number, or case label and sit above, right, below, or left of bubbles.

- Review: Simplified bubble point label rendering with one shared trace option helper and a single row/case label branch. Tests and docs still match.

- Slice: Bubble plot size controls. Added explicit bubble_min_size, bubble_max_size, size_range_min, and size_range_max with validation, zero-size row skipping with notes, updated sizing math, frontend controls, backend tests, and docs.

- Review: Simplified bubble size scale by removing unreachable zero/range guards and documenting that size controls apply only with a size column.

- Slice: Bubble plot opacity and outline controls. Added explicit bubble_opacity, bubble_outline_color, and bubble_outline_width parameters for data and size legend bubbles, frontend controls and validation, backend tests, and docs.

- Review: Simplified bubble opacity and outline rendering by reusing the data bubble marker base for size legend reference bubbles. Tests and docs still match.

- Slice: Bubble plot axis controls. Added explicit x_axis_scale, y_axis_scale, x_reference_lines, and y_reference_lines with validation, log-axis row skipping with notes, backend tests, frontend controls, and docs.

- Review: Simplified bubble axis layout application by using existing axis dicts and one shape/annotation guard. Tests and docs still match.

- Slice: Bubble plot categorical color controls. Added explicit category_order and category_colors mapping with validation, ordered trace and legend assignment with custom colors, frontend fields and parsing, backend tests, and docs.

- Review: Simplified bubble category ordering into one ordered loop. Tests and docs still match.

- Slice: Bubble plot label overlap handling. Added label_overlap_mode show/stagger/hide with staggered placements and hidden labels, frontend selector, tests, and docs.

- Review: Simplified bubble label position cycling into one loop, added a single-trace stagger unit test, and recorded in the docs that local preview confirmed show, stagger, and hide change the rendered labels.

- Slice: Bubble size legend corner control. Added explicit size_legend_position with auto, top-left, top-right, bottom-left, and bottom-right choices, a note when a right-side choice moves left for a continuous colorbar, frontend selector, backend tests, and docs.

- Slice: Bubble categorical color legend clearance. Moved a top-side size legend down when a categorical color legend is shown so the color legend strip above the plot does not overlap the size legend title or bubbles. Added unit tests and docs.

- Review: Simplified bubble color legend clearance with one top-corner branch and a shorter shift constant name. Tests and docs still match.

- Slice: Bubble explicit color column type. Added color_column_type auto/numeric/categorical with backend handling, frontend selector, unit and API tests, and docs.

- Review: Simplified bubble color type detection with one color-column guard and a direct parsed-value check. Tests and docs still match.

- Slice: Bubble explicit axis ranges. Added x_axis_min, x_axis_max, y_axis_min, and y_axis_max with validation, layout ranges, frontend fields, unit and API tests, and docs.

- Review: Simplified bubble axis range validation and frontend parsing. Removed repeated axis setup in the builder and duplicate optional-number ternaries. Added a one-bound Y test and aligned docs and panel text. Tests and docs match.

- Slice: Bubble plot linear trend line. Added explicit trend_line none/linear with an ordinary least squares line behind bubbles, an equation and R² annotation, notes for missing fits and constant Y, log-axis sampling, unit and API tests, a frontend checkbox, and docs.

- Review: Simplified bubble trend line code. Replaced the append loop and skipped counter with a filtered point list, simplified equation sign formatting, removed the unused trace name, generalized the no-line note, added an overflow-fit test, and aligned docs. Tests and docs match.

- Slice: Bubble plot X and Y error bar columns. Added nullable, distinct `x_error_column` and `y_error_column` parameters with range validation, symmetric Plotly `error_x`/`error_y` bars on single and categorical traces, row skipping for negative, missing, or non-numeric error values with notes, unit and API tests, frontend pickers and distinct-column checks, and docs. Ruff, formatting, mypy, bubble tests, and frontend lint/build passed.

- Review: Fixed categorical bubble error bars to use each category color instead of the default style color, and added a unit test. Ruff, mypy, and bubble tests passed.

- Slice: Bubble error bars on log axes. Added detection and notes for X and Y error bars whose lower bound reaches zero or below on a log axis, instead of leaving Plotly clipping silent. Added a unit test and a docs note. Ruff, mypy, and bubble tests passed.

- Slice: Bubble per-category trend lines. Added `linear_by_category` to `trend_line`, fitting one ordinary least squares line per categorical color category with category-colored traces and annotations, prefixed per-category notes, a note when no categorical color column is selected, frontend selector, unit tests, and docs. Ruff, mypy, bubble tests, and frontend lint/build passed.

- Slice: Bubble asymmetric error bars. Added `x_error_lower_column`, `x_error_upper_column`, `y_error_lower_column`, and `y_error_upper_column` with validation, mode checks, asymmetric Plotly `error_x`/`error_y` bars on single and categorical traces, row skipping and clipped-bar notes, unit and API tests, frontend pickers, and docs. Ruff, mypy, bubble tests, API tests, and frontend lint/build passed.

- Slice: Split `backend/app/graphs/bubble.py` into focused `bubble_helpers.py`, `bubble_axes.py`, and `bubble_size_legend.py` modules, then moved trend handling into `bubble_trend.py`; `bubble.py` is 493 lines. Ruff, mypy, and bubble tests passed.
- Slice: Diverging bubble color scale. Added `color_midpoint` and diverging palettes (`rdbu`, `rdylgn`, `spectral`, `bluered`) with validation, `cmid` on numeric color markers, notes for ignored midpoints, tests, docs, and frontend controls. Ruff, mypy, bubble tests, API tests, and frontend lint/build passed.
- Slice: Bubble trend line results. Added `trend_line_results` to `BubbleGraphResult` with label, slope, intercept, R², and point count for global and per-category trend lines, plus tests and docs. Ruff, mypy, and bubble tests passed.

- Slice: Bubble trend line statistics. Added standard error, p-value, and 95% confidence intervals for slope and intercept to `BubbleTrendLineResult`, computed with `scipy.stats.linregress` and `scipy.stats.t`, with golden tests against scipy and updated docs and frontend types. Ruff, mypy, bubble unit/API tests passed.

- Slice: Bubble trend line confidence level. Made `trend_line_confidence_level` a validated `BubbleGraphParams` field (default 0.95), threaded it through trend fitting and results, added a frontend control, tests, and docs. Ruff, mypy, bubble unit/API tests, and frontend lint/build passed.
- Slice: Bubble trend line residual diagnostics. Added `residual_sum_of_squares`, `residual_standard_error`, and `residual_degrees_of_freedom` to `BubbleTrendLineResult`, computed from the OLS fit, with golden tests against the R reference, frontend types, and docs. Ruff, mypy, bubble unit/API/golden tests, and frontend lint/build passed.
- Slice: Bubble trend line outlier and influence diagnostics. Added `influence` diagnostics to `BubbleTrendLineResult` (standardized residuals, leverage, Cook's distance, flags, thresholds, note) for global and per-category, unweighted and size-weighted fits, with golden tests against R `influence.measures`, frontend types, and docs. Ruff, mypy, bubble unit/API/golden tests, and frontend lint/build passed.
- Slice: Bubble trend influence plot leverage panel. Added a third leverage row to `result.influence_plot`, with a leverage threshold line at `3 * p / n` (matching R `influence.measures`), colored high-leverage points, updated unit and golden influence-plot assertions, and docs. Ruff, mypy, bubble unit/golden tests passed.
- Slice: Bubble trend influence diagnostics leverage flags. Added `leverage_flagged` to `BubbleTrendInfluencePoint` and `leverage_threshold` to `BubbleTrendInfluenceDiagnostics`, threaded R `influence.measures` hat flags through backend, frontend types, golden fixtures, and tests. Ruff, mypy, bubble unit/golden tests, and frontend lint/build passed.

- Slice: Multiple linear regression influence diagnostics leverage flags. Added `leverage_flagged` to `MultipleLinearResidualPoint` and `leverage_threshold` to `MultipleLinearInfluenceDiagnostics`, computed as `3 * (k + 1) / n` matching R `influence.measures`, threaded through backend, golden fixtures regenerated from R, frontend types and view, and docs. Ruff, mypy, MLR unit/golden tests, and frontend lint/build passed.

- Slice: Simple linear regression influence diagnostics leverage flags. Added `leverage_flagged` to `InfluencePoint` and `leverage_threshold` to `InfluenceDiagnostics`, computed as `3 * 2 / n` matching R `influence.measures`, threaded through backend, golden fixtures regenerated from R, frontend types and view, and docs. Ruff, mypy, simple linear regression unit/golden tests, and frontend lint/build passed.

- Slice: Bubble trend refit omitting flagged points. Added `trend_line_refit_omitting_flagged` to `BubbleGraphParams`, refitting each trend line after dropping all flagged points and reporting the refit as an additional trend line result with a dashed trace, omitted-point note, and frontend toggle. Ruff, mypy, bubble unit/golden tests, and frontend lint/build passed.

- Slice: Bubble trend refit no-refit notes. Added notes for cases where no refit is possible (no flagged points, fewer than two points remain, unavailable influence or trend line), plus a shared `_attempt_refit` helper and `_RefitOutcome` dataclass to remove duplicated refit logic. Ruff, mypy, and bubble unit/golden tests passed.

- Slice: Bubble trend refit comparison. Added `BubbleTrendRefitComparison` (nested original/refit stats) and `trend_line_refit_comparisons` to `BubbleGraphResult`, populated for global and per-category refits, with a comparison table in the bubble panel. Ruff, mypy, bubble unit/golden tests, and frontend lint/build passed.

- Slice: Bubble trend iterative refit. Added `trend_line_refit_max_rounds` (default 5, capped at 10) and reworked `_attempt_refit` to omit flagged points repeatedly until none remain or the cap is reached, reporting rounds and cap exhaustion in notes. Added frontend control and docs. Ruff, mypy, bubble unit/golden tests, and frontend lint/build passed.

- Slice: Simple and multiple linear regression refit omitting flagged points. Added `refit_omitting_flagged` and `refit_max_rounds` params, iterative refit reusing existing leverage/Cook's/residual flags, `refit_omitted_indices`/`refit_regression`/`refit_influence` result fields, frontend controls and comparison display, unit and golden tests against R, and docs. Ruff, mypy, SLR/MLR unit/golden tests, and frontend lint/build passed.

- Slice: Single refit of user-selected flagged points in SLR and MLR. Replaced automatic iterative refit with one refit of user-selected omitted indices, added a warning when more than 20% of points are flagged, recorded the robust regression evaluation in ADR 0011, and updated backend, frontend, tests, and docs. Browser verification of the omitted-indices control and refit comparison passed. Ruff, mypy, affected tests, and frontend build passed.

- Slice: Added a "Use flagged points" button to the SLR and MLR panels. It fills the omitted-indices field with the currently flagged point indices. Frontend lint and build passed.

- Slice: Showed the refit line and marked omitted points on XY regression graphs. Added `refit_omitting_flagged` and `refit_max_rounds` to `XyGraphParams`, refit line drawing, omitted-point markers, frontend controls, and tests. Ruff, mypy, XY graph unit tests, frontend lint/build passed.

- Slice: XY regression refit parity with SLR/MLR. Added `refit_omitted_indices` manual override mode (takes precedence over automatic iterative mode), complete no-refit notes, an original-vs-refit comparison (`XyRefitStats`/`XyRefitComparison`, `refit_comparisons`), exposed `refit_flagged_indices` for the frontend "Use flagged points" button, and frontend state/input/button/comparison table with settings roundtrip. Ruff, mypy, XY graph unit/API/settings tests, and frontend lint/build passed.

- Slice: Removed auto-iterative refit mode from XY regression graphs. Dropped `refit_omitting_flagged` and `refit_max_rounds` from `XyGraphParams`, removed round tracking (`round_omitted_indices`) from `XyRefitComparison`, and kept manual omitted indices plus the comparison. Unified the duplicated manual-refit logic across simple linear regression, multiple linear regression, and XY graphs into a shared `run_manual_refit` helper in `backend/app/stats/refit_common.py`. Updated tests, golden fixture, frontend, and docs. Ruff, mypy, focused unit/golden/API tests, and frontend build passed.

### Reproducibility bundle (slice)

- Added GET /api/projects/{id}/bundle returning a deterministic zip with project,
  tables, analyses, custom equations, graph settings, and a manifest.json of file hashes.

### Import wizard (backend slice)

- Added Excel (.xlsx) parsing via openpyxl and column-type inference.
- Added POST /api/projects/{id}/tables/import/preview and /import/file endpoints (base64 upload).
- Import wizard now supports optional column title/role overrides (with common field aliases), server-side payload limits, and finite-only numeric inference.

### Layouts (multi-graph figures) slice

- Added project-scoped layouts: `layouts` table, CRUD API, validation of panel
  positions/references and graph-family/table-kind compatibility.
- Bundle export/import now includes layouts with table-id remapping and count
  verification.
- Frontend: project layouts panel creates/deletes layouts, arranges panels in a
  grid, and renders each panel's graph from saved settings.
- Tests: backend layouts API, bundle round-trip for layouts, frontend create/render tests.

### Layouts combined export and read-only panels (slice)

- Backend: added `POST /api/layouts/{layout_id}/export` that composes all panels of a
  saved layout into one Plotly figure via `make_subplots`, mapping each panel's saved
  settings to its graph-table builder, then exports via Kaleido. Pie panels use a domain
  subplot type.
- Frontend: replaced CSS compact mode with a real `readOnly` prop on each graph panel;
  `LayoutGraphPanel` passes `readOnly={true}`. Project layouts panel has an Export button.
- Tests: backend export tests cover multi-panel grids, spanning panels, and every graph
  family; frontend read-only tests verify controls hide and show for all 11 panels.
- Checks: backend and frontend test suites, lint, and build pass.


### Phase 6 — Power and sample size (t tests) slice

- Backend: added `app/stats/power_ttest.py` and models implementing R 4.6.2
  `power.t.test` for one-sample, paired, and two-sample t tests (solve for n or power).
- API: added `POST /api/projects/{project_id}/power/t-test`.
- Frontend: added `ProjectPowerPanel.tsx` on the project detail page.
- Tests: golden tests against R and an API smoke test.
- Checks: ruff, mypy, tests, frontend lint and build pass.

- Power: added chi-square power/sample-size (Cohen's w, noncentral chi-square), endpoint `POST /api/projects/{project_id}/power/chi-square`, frontend panel, golden tests, and API smoke test.

- Power: added ANOVA power/sample-size (Cohen's f), endpoint `POST /api/projects/{project_id}/power/anova`, frontend panel, golden tests, API smoke test, and unit tests.

- Power: added correlation power/sample-size (Pearson r via R `pwr::pwr.r.test`), endpoint `POST /api/projects/{project_id}/power/correlation`, frontend panel, golden tests, API smoke test, and unit tests.

### Nested tables slice (nested t test / nested one-way ANOVA)

- Backend: added `app/stats/nested.py` and `nested_models.py` implementing a
  random-intercept mixed model for Grouped tables, with fixed condition
  effects, subcolumn random intercept, variance components, LRT, pairwise
  contrasts, checks, and summary. Registered `nested` analysis and API route.
  Fit now uses statsmodels `MixedLM` instead of a hand-rolled optimizer.
- Frontend: added `NestedPanel`, `NestedResultView`, `NestedGraphPanel`, client
  types, and wired into `TablePage` and saved-analysis registry. Graph shows
  per-condition subcolumn spread from `NestedGroupSummary.subcolumn_spread`.
- Tests: R golden test `tests/golden/test_nested_golden.py` against `nlme::lme`,
  plus golden fixture guard.
- Docs: `docs/stats/nested.md`.
- Checks: ruff, mypy, backend golden tests, and frontend build pass.
- REML: added `reml` parameter to `NestedParams`, fit with statsmodels
  `MixedLM` REML, disable LRT under REML, and add REML golden cases. Updated
  R generator and docs for ML versus REML. Frontend exposes a REML toggle.
- Summary entry: added backend parser `app/stats/summary_entry.py` for
  Mean/SD/N (or SEM) column tables, with unit tests and docs.
- Summary entry: added table `entry_mode` and `summary_sd_kind`, UI selector,
  descriptive stats and column graph support, executor propagation, and API
  end-to-end test.
- Summary entry: included entry mode and SD kind in analysis cache key and added
  CSV/Excel import support with UI controls.
