# ADR 0001: Session-based auth and dual auth modes

- **Status:** Accepted
- **Date:** 2026-12-20

## Context

Refract must work in two modes with one codebase and one schema:

- `single_user`: zero-setup local mode (`docker compose up` → land directly in the app),
  SQLite storage, no login.
- `multi_user`: registration and login, Postgres storage, projects isolated per user,
  usable remotely behind HTTPS.

Both modes should share the same project and ownership model so later features (tables,
analyses, graphs) never need mode-specific authorization logic.

## Decision

- **One schema:** `users`, `sessions`, `projects`. Every project has an `owner_id` and
  every query is scoped by the authenticated user's id. In `single_user` mode a fixed
  local user (`local`) is created at startup and injected by the auth dependency.
- **Server-side opaque sessions for `multi_user`:** a 256-bit random token is generated
  with `secrets.token_urlsafe(32)` and sent in an `HttpOnly`, `SameSite=Lax` cookie
  (`Secure` via `COOKIE_SECURE`). Only the SHA-256 hash of the token is stored in
  `sessions`; expiry (`SESSION_TTL_HOURS`, default 168) and logout revoke it. No JWT:
  server-side rows allow immediate revocation and avoid signing-key rotation.
- **Passwords:** Argon2id via `argon2-cffi`, with a dummy verification on unknown
  usernames to reduce timing differences.
- **CSRF:** `SameSite=Lax` cookie plus a middleware check in `multi_user` mode that
  rejects state-changing requests (`POST`/`PATCH`/`DELETE`) whose `Origin` header does not
  match `Host`. Same-origin only; no wildcard CORS.
- **Single-user exposure:** `single_user` is unauthenticated and logs a warning.
  `compose.yaml` publishes the port on `127.0.0.1` by default; remote deployment should
  use `multi_user` behind HTTPS with `REFRACT_BIND` and `COOKIE_SECURE` set explicitly.
- **Migrations:** Alembic owns the schema. The container entrypoint runs
  `alembic upgrade head` before starting Uvicorn.

## Consequences

- Both modes use the same routes and project model; single-user tests cover the no-login
  path and multi-user tests cover registration, session expiry, logout, and cross-user
  isolation.
- Sessions require a database table and cleanup on expiry (expired rows are deleted on
  lookup).
- Cookie `Secure` must be enabled when serving over HTTPS; this is environment-driven.
- Rate limiting on login and account lockout are not implemented in Phase 0; they are
  tracked in `docs/PROGRESS.md`.
