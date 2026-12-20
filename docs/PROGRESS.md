# Refract progress

_Last updated: 2026-12-20_

## Done

### Phase 0 — Foundations (mostly complete)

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

## Next

1. **Spreadsheet grid spike** (Phase 0 remaining item): build `spikes/grid/` prototypes
   for Glide Data Grid and react-datasheet-grid against the checklist in the playbook,
   verify AG Grid Community's clipboard-range support, and write
   `docs/adr/0002-spreadsheet-grid.md`.
2. Push and confirm the CI workflow (including both compose smoke paths) is green.
3. Start Phase 1: table model (Column, XY, Grouped), data-entry grid slice, CSV import,
   descriptive statistics with golden tests.

## Known issues / follow-ups

- No login rate limiting or account lockout yet in `multi_user` mode.
- `single_user` mode is unauthenticated; it binds to `127.0.0.1` in compose and logs a
  warning, but does not block non-local clients if the bind is changed.
- `multi_user` Postgres mode has API coverage via SQLite in pytest and a compose smoke
  path; a dedicated Postgres service-container pytest job is not set up yet.
- Grid choice not yet made; no table/analysis/graph UI exists yet.
- R golden-data tooling and the statistical modules (`stats`, `fitting`, etc.) are
  reserved packages only.
