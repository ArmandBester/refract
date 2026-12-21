# syntax=docker/dockerfile:1

FROM node:20-alpine AS frontend
RUN corepack enable && corepack prepare pnpm@9.15.0 --activate
WORKDIR /src/frontend
COPY frontend/package.json frontend/pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile
COPY frontend/ ./
RUN pnpm build

FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS backend-builder
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
WORKDIR /app/backend
COPY backend/pyproject.toml backend/uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev --no-install-project

FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/app/backend/.venv/bin:$PATH" \
    STATIC_DIR="/app/backend/static"

RUN apt-get update \
    && apt-get install -y --no-install-recommends chromium fonts-liberation \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system refract \
    && useradd --system --gid refract --home-dir /app --create-home refract \
    && mkdir -p /data /app/backend/static \
    && chown -R refract:refract /app /data

WORKDIR /app/backend
COPY --from=backend-builder --chown=refract:refract /app/backend/.venv /app/backend/.venv
COPY --chown=refract:refract backend/app /app/backend/app
COPY --chown=refract:refract backend/migrations /app/backend/migrations
COPY --chown=refract:refract backend/alembic.ini /app/backend/alembic.ini
COPY --from=frontend --chown=refract:refract /src/frontend/dist /app/backend/static
COPY --chown=refract:refract docker/entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh

USER refract
EXPOSE 8080
VOLUME ["/data"]

HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=5 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/api/health', timeout=2)"

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
