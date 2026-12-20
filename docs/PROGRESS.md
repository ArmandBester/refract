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

## Next

1. Push and confirm the CI workflow (including both compose smoke paths) is green.
2. Phase 1 slice 2: descriptive statistics for Column tables (with golden tests against
   SciPy/R references), analysis result API, and plain-language summaries.

## Known issues / follow-ups

- No login rate limiting or account lockout yet in `multi_user` mode.
- `single_user` mode is unauthenticated; it binds to `127.0.0.1` in compose and logs a
  warning, but does not block non-local clients if the bind is changed.
- `multi_user` Postgres mode has API coverage via SQLite in pytest and a compose smoke
  path; a dedicated Postgres service-container pytest job is not set up yet.
- Grid chosen (Glide Data Grid, ADR 0002). Table editing works; no analyses or graphs
  exist yet. Table write concurrency is last-write-wins (no version token yet).
- R golden-data tooling and the statistical modules (`stats`, `fitting`, etc.) are
  reserved packages only.
