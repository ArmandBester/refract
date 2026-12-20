# Refract progress

_Last updated: 2026-12-20_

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

## Next

1. Push and confirm the CI workflow (including both compose smoke paths) is green.
2. Phase 1 slice 3 (graphs portion): first graphs (dot/scatter, bar with error bars,
   box-and-whisker, violin, XY scatter/line, grouped bars) with Plotly figures built
   from backend graph specs and shared rendering/exports.

## Known issues / follow-ups

- No login rate limiting or account lockout yet in `multi_user` mode.
- `single_user` mode is unauthenticated; it binds to `127.0.0.1` in compose and logs a
  warning, but does not block non-local clients if the bind is changed.
- `multi_user` Postgres mode has API coverage via SQLite in pytest and a compose smoke
  path; a dedicated Postgres service-container pytest job is not set up yet.
- Grid chosen (Glide Data Grid, ADR 0002). Table editing and Column descriptive
  statistics, one-sample t/Wilcoxon tests, and ROUT outlier detection work; graphs and
  other analyses do not exist yet. Table write concurrency is last-write-wins (no
  version token yet). Analysis results are not cached/persisted.
- Kolmogorov-Smirnov p-values use fitted mean/SD without Lilliefors correction (matches
  R/SciPy; documented in `docs/stats/descriptive.md`). Shapiro-Wilk p-values for
  `n > 5000` rely on SciPy's asymptotic approximation.
- One-sample/Wilcoxon edge-case conventions and R differences are documented in
  `docs/stats/one-sample.md` (Hodges-Lehmann with ties, tiny-sample exact CI,
  constant/zero-variance columns). ROUT supports the constant model (`K = 1`) only and
  treats zero robust spread as unavailable; see `docs/stats/rout.md`.
- `fitting`, `graphs`, `jobs`, and the remaining analyses are reserved packages only.
