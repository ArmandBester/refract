from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException, Request, Response, status
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api import (
    analyses,
    analysis_jobs,
    auc_graphs,
    auth,
    bland_altman_graphs,
    bubble_graphs,
    contingency_graphs,
    custom_equations,
    exports,
    graphs,
    health,
    layouts,
    n_way_anova_means_graphs,
    pie_graphs,
    power,
    projects,
    roc_graphs,
    saved_analyses,
    survival_graphs,
    tables,
)
from app.core.config import Settings
from app.db.session import create_engine_from_url, make_session_factory
from app.jobs.analysis_executor import AnalysisExecutor
from app.jobs.analysis_jobs import AnalysisJobManager
from app.jobs.analysis_pool import AnalysisPool
from app.services.auth import ensure_single_user
from app.services.saved_analyses import interrupt_running_recompute_jobs

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = create_engine_from_url(resolved.database_url)
        app.state.settings = resolved
        app.state.engine = engine
        app.state.session_factory = make_session_factory(engine)
        with app.state.session_factory() as db:
            if resolved.auth_mode == "single_user":
                ensure_single_user(db, resolved.single_user_username)
            interrupt_running_recompute_jobs(db)
        recompute_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="refract-job")
        analysis_pool = AnalysisPool(
            workers=resolved.analysis_pool_workers,
            timeout_seconds=resolved.analysis_timeout_seconds,
            memory_limit_mb=resolved.analysis_memory_limit_mb,
        )
        analysis_executor = AnalysisExecutor(
            analysis_pool, cache_max_entries=resolved.analysis_cache_max_entries
        )
        analysis_job_manager = AnalysisJobManager(
            analysis_executor,
            app.state.session_factory,
            max_workers=resolved.analysis_pool_workers,
            max_jobs=resolved.analysis_job_max_jobs,
            ttl_seconds=resolved.analysis_job_ttl_seconds,
        )
        app.state.recompute_executor = recompute_executor
        app.state.analysis_pool = analysis_pool
        app.state.analysis_executor = analysis_executor
        app.state.analysis_job_manager = analysis_job_manager
        try:
            yield
        finally:
            recompute_executor.shutdown(wait=True)
            analysis_job_manager.close()
            analysis_executor.close()
            engine.dispose()

    app = FastAPI(title="Refract", version="0.1.0", lifespan=lifespan)

    @app.middleware("http")
    async def check_cross_origin(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        if resolved.auth_mode == "multi_user" and request.method not in SAFE_METHODS:
            origin = request.headers.get("origin")
            if origin is not None:
                origin_host = urlparse(origin).netloc
                request_host = request.headers.get("host", "")
                if origin_host != request_host:
                    return JSONResponse(
                        status_code=status.HTTP_403_FORBIDDEN,
                        content={"detail": "Cross-origin request rejected"},
                    )
        return await call_next(request)

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(projects.router)
    app.include_router(custom_equations.router)
    app.include_router(tables.router)
    app.include_router(analyses.router)
    app.include_router(analysis_jobs.router)
    app.include_router(graphs.router)
    app.include_router(layouts.router)
    app.include_router(power.router)
    app.include_router(n_way_anova_means_graphs.router)
    app.include_router(contingency_graphs.router)
    app.include_router(survival_graphs.router)
    app.include_router(pie_graphs.router)
    app.include_router(roc_graphs.router)
    app.include_router(auc_graphs.router)
    app.include_router(bland_altman_graphs.router)
    app.include_router(bubble_graphs.router)
    app.include_router(exports.router)
    app.include_router(saved_analyses.router)

    static_dir = Path(resolved.static_dir)
    assets_dir = static_dir / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa_fallback(full_path: str) -> FileResponse:
        if full_path.startswith("api/"):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
        if static_dir.is_dir():
            root = static_dir.resolve()
            candidate = (root / full_path).resolve()
            if full_path and candidate.is_file() and root in candidate.parents:
                return FileResponse(candidate)
            index = root / "index.html"
            if index.is_file():
                return FileResponse(index)
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")

    return app


app = create_app()
