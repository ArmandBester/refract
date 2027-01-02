"""Run analyses through the process pool and cache successful results."""

from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol

from pydantic import BaseModel, ValidationError
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.jobs.analysis_pool import (
    AnalysisError,
    AnalysisPoolClosedError,
    AnalysisTimeoutError,
    AnalysisWorkerError,
)
from app.models import AnalysisCache, DataTable
from app.services.analysis_inputs import analysis_input_fingerprint
from app.services.analysis_registry import ANALYSIS_SPECS

ANALYSIS_CACHE_VERSION = 1


class AnalysisInputError(AnalysisError):
    """Raised when analysis parameters or input data are invalid."""


class AnalysisMemoryLimitError(AnalysisError):
    """Raised when an analysis exceeds the worker memory limit."""


class AnalysisTaskPool(Protocol):
    def run(
        self, task: dict[str, Any], *, timeout_seconds: float | None = None
    ) -> dict[str, Any]: ...

    def close(self) -> None: ...


@dataclass(frozen=True)
class AnalysisExecution:
    params: dict[str, Any]
    result: dict[str, Any]
    summary: str
    cached: bool
    worker_pid: int | None


def analysis_cache_key(
    analysis_key: str,
    params: dict[str, Any],
    table: DataTable,
) -> str:
    payload = {
        "cache_version": ANALYSIS_CACHE_VERSION,
        "analysis_key": analysis_key,
        "params": params,
        "table_id": table.id,
        "table_name": table.name,
        "entry_mode": getattr(table, "entry_mode", "raw"),
        "summary_sd_kind": getattr(table, "summary_sd_kind", None),
        "input_fingerprint": analysis_input_fingerprint(
            table.kind, table.columns, table.rows, analysis_key, params
        ),
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _cache_hit(db: Session, content_hash: str, params: dict[str, Any]) -> AnalysisExecution | None:
    row = db.get(AnalysisCache, content_hash)
    if row is None:
        return None
    row.last_used_at = datetime.now(UTC)
    db.commit()
    result = copy.deepcopy(row.result)
    summary = result.get("summary")
    return AnalysisExecution(
        params=params,
        result=result,
        summary=summary if isinstance(summary, str) else "",
        cached=True,
        worker_pid=None,
    )


def _evict_cache(db: Session, max_entries: int) -> None:
    count = db.scalar(select(func.count()).select_from(AnalysisCache)) or 0
    excess = count - max_entries
    if excess <= 0:
        return
    hashes = db.scalars(
        select(AnalysisCache.content_hash)
        .order_by(
            AnalysisCache.last_used_at.asc(),
            AnalysisCache.created_at.asc(),
            AnalysisCache.content_hash.asc(),
        )
        .limit(excess)
    ).all()
    if hashes:
        db.execute(delete(AnalysisCache).where(AnalysisCache.content_hash.in_(list(hashes))))
        db.commit()


def _cache_store(
    db: Session,
    content_hash: str,
    analysis_key: str,
    result: dict[str, Any],
    max_entries: int,
) -> None:
    if max_entries <= 0:
        return
    now = datetime.now(UTC)
    row = db.get(AnalysisCache, content_hash)
    if row is None:
        db.add(
            AnalysisCache(
                content_hash=content_hash,
                analysis_key=analysis_key,
                result=result,
                last_used_at=now,
            )
        )
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            return
    else:
        row.last_used_at = now
        db.commit()
    _evict_cache(db, max_entries)


class AnalysisExecutor:
    """Execute analyses in the pool, using the database cache when possible."""

    def __init__(self, pool: AnalysisTaskPool, *, cache_max_entries: int = 500) -> None:
        self.pool = pool
        self.cache_max_entries = cache_max_entries

    def run(
        self,
        db: Session,
        table: DataTable,
        analysis_key: str,
        params_payload: BaseModel | dict[str, Any],
    ) -> AnalysisExecution:
        spec = ANALYSIS_SPECS.get(analysis_key)
        if spec is None:
            raise AnalysisInputError(f"Unknown analysis key: {analysis_key}")
        try:
            resolved = spec.params_model.model_validate(params_payload)
        except ValidationError as exc:
            first = exc.errors()[0]["msg"] if exc.errors() else str(exc)
            raise AnalysisInputError(f"Invalid analysis parameters: {first}") from exc
        params = resolved.model_dump(mode="json")
        content_hash = analysis_cache_key(analysis_key, params, table)
        cached = _cache_hit(db, content_hash, params)
        if cached is not None:
            return cached

        task = {
            "analysis_key": analysis_key,
            "params": params,
            "table": {
                "id": table.id,
                "name": table.name,
                "kind": table.kind,
                "entry_mode": getattr(table, "entry_mode", "raw"),
                "summary_sd_kind": getattr(table, "summary_sd_kind", None),
                "columns": table.columns,
                "rows": table.rows,
            },
        }
        try:
            response = self.pool.run(task)
        except AnalysisPoolClosedError as exc:
            raise AnalysisWorkerError(str(exc)) from exc
        except (AnalysisTimeoutError, AnalysisWorkerError):
            raise
        if response.get("ok") is not True:
            kind = response.get("kind")
            message = str(response.get("message") or "Analysis failed.")
            if kind == "input":
                raise AnalysisInputError(message)
            if kind == "memory":
                raise AnalysisMemoryLimitError(message)
            raise AnalysisWorkerError(message)
        result = response.get("result")
        if not isinstance(result, dict):
            raise AnalysisWorkerError("Analysis worker returned an invalid result.")
        summary = response.get("summary")
        if not isinstance(summary, str):
            raw_summary = result.get("summary")
            summary = raw_summary if isinstance(raw_summary, str) else ""
        worker_pid = response.get("worker_pid")
        if not isinstance(worker_pid, int):
            raise AnalysisWorkerError("Analysis worker did not report its process id.")
        _cache_store(db, content_hash, analysis_key, result, self.cache_max_entries)
        return AnalysisExecution(
            params=params,
            result=result,
            summary=summary,
            cached=False,
            worker_pid=worker_pid,
        )

    def close(self) -> None:
        self.pool.close()


def validate_analysis_result[ModelT: BaseModel](
    result_type: type[ModelT], result: dict[str, Any]
) -> ModelT:
    return result_type.model_validate(result)


__all__ = [
    "ANALYSIS_CACHE_VERSION",
    "AnalysisError",
    "AnalysisExecution",
    "AnalysisExecutor",
    "AnalysisInputError",
    "AnalysisMemoryLimitError",
    "AnalysisTaskPool",
    "AnalysisTimeoutError",
    "AnalysisWorkerError",
    "analysis_cache_key",
    "validate_analysis_result",
]
