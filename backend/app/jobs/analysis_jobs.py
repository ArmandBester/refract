"""In-memory async analysis jobs with status, results, and update signals."""

from __future__ import annotations

import copy
import threading
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session

from app.jobs.analysis_executor import (
    AnalysisExecutor,
    AnalysisInputError,
    AnalysisMemoryLimitError,
    AnalysisTimeoutError,
    AnalysisWorkerError,
)
from app.models import DataTable
from app.services.analysis_registry import ANALYSIS_SPECS

AnalysisJobStatus = Literal["queued", "running", "completed", "failed"]
TERMINAL_STATUSES: frozenset[str] = frozenset({"completed", "failed"})


class AnalysisJobCapacityError(Exception):
    """Raised when the job store cannot accept a new job."""


@dataclass(frozen=True)
class AnalysisJobSnapshot:
    id: str
    user_id: int
    table_id: int
    analysis_key: str
    status: AnalysisJobStatus
    params: dict[str, Any]
    created_at: datetime
    updated_at: datetime
    result: dict[str, Any] | None
    error_status: int | None
    error_detail: str | None
    cached: bool
    version: int


@dataclass
class _JobRecord:
    id: str
    user_id: int
    table_id: int
    analysis_key: str
    status: AnalysisJobStatus
    params: dict[str, Any]
    created_at: datetime
    updated_at: datetime
    result: dict[str, Any] | None = None
    error_status: int | None = None
    error_detail: str | None = None
    cached: bool = False
    version: int = 0


@dataclass
class _PreparedJob:
    record: _JobRecord
    table: DataTable
    params: dict[str, Any]


def _error_for(exc: Exception) -> tuple[int, str]:
    if isinstance(exc, AnalysisInputError):
        return 422, str(exc)
    if isinstance(exc, AnalysisTimeoutError):
        return 504, str(exc)
    if isinstance(exc, (AnalysisMemoryLimitError, AnalysisWorkerError)):
        return 503, str(exc)
    return 500, str(exc) or type(exc).__name__


def _copy_table(table: DataTable) -> DataTable:
    return DataTable(
        id=table.id,
        name=table.name,
        kind=table.kind,
        columns=copy.deepcopy(table.columns),
        rows=copy.deepcopy(table.rows),
    )


def _snapshot(record: _JobRecord) -> AnalysisJobSnapshot:
    return AnalysisJobSnapshot(
        id=record.id,
        user_id=record.user_id,
        table_id=record.table_id,
        analysis_key=record.analysis_key,
        status=record.status,
        params=dict(record.params),
        created_at=record.created_at,
        updated_at=record.updated_at,
        result=record.result,
        error_status=record.error_status,
        error_detail=record.error_detail,
        cached=record.cached,
        version=record.version,
    )


class AnalysisJobManager:
    """Run analysis jobs in worker threads and keep their status in memory."""

    def __init__(
        self,
        executor: AnalysisExecutor,
        session_factory: Callable[[], Session],
        *,
        max_workers: int = 2,
        max_jobs: int = 500,
        ttl_seconds: float = 600.0,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        if max_workers < 1:
            raise ValueError("max_workers must be at least 1")
        if max_jobs < 1:
            raise ValueError("max_jobs must be at least 1")
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be positive")
        self._executor = executor
        self._session_factory = session_factory
        self._runner = ThreadPoolExecutor(
            max_workers=max_workers, thread_name_prefix="refract-analysis-job"
        )
        self._max_jobs = max_jobs
        self._ttl_seconds = ttl_seconds
        self._clock = clock or (lambda: datetime.now(UTC))
        self._condition = threading.Condition()
        self._jobs: dict[str, _JobRecord] = {}
        self._closed = False

    def __len__(self) -> int:
        with self._condition:
            return len(self._jobs)

    def _prune_locked(self, now: datetime) -> None:
        expired = [
            job_id
            for job_id, record in self._jobs.items()
            if record.status in TERMINAL_STATUSES
            and (now - record.updated_at).total_seconds() > self._ttl_seconds
        ]
        for job_id in expired:
            del self._jobs[job_id]

    def prune(self) -> None:
        with self._condition:
            self._prune_locked(self._clock())

    def _prepare(
        self,
        user_id: int,
        table: DataTable,
        analysis_key: str,
        params_payload: BaseModel | dict[str, Any],
    ) -> _PreparedJob:
        spec = ANALYSIS_SPECS.get(analysis_key)
        if spec is None:
            raise AnalysisInputError(f"Unknown analysis key: {analysis_key}")
        try:
            resolved = spec.params_model.model_validate(params_payload)
        except ValidationError as exc:
            first = exc.errors()[0]["msg"] if exc.errors() else str(exc)
            raise AnalysisInputError(f"Invalid analysis parameters: {first}") from exc
        params = resolved.model_dump(mode="json")
        now = self._clock()
        record = _JobRecord(
            id=str(uuid.uuid4()),
            user_id=user_id,
            table_id=table.id,
            analysis_key=analysis_key,
            status="queued",
            params=params,
            created_at=now,
            updated_at=now,
        )
        return _PreparedJob(record=record, table=_copy_table(table), params=params)

    def start(
        self,
        user_id: int,
        table: DataTable,
        analysis_key: str,
        params_payload: BaseModel | dict[str, Any],
    ) -> AnalysisJobSnapshot:
        prepared = self._prepare(user_id, table, analysis_key, params_payload)
        record = prepared.record
        with self._condition:
            if self._closed:
                raise AnalysisJobCapacityError("Analysis job manager is closed.")
            now = self._clock()
            self._prune_locked(now)
            while len(self._jobs) >= self._max_jobs:
                terminal = [job for job in self._jobs.values() if job.status in TERMINAL_STATUSES]
                if not terminal:
                    raise AnalysisJobCapacityError("Too many analysis jobs are active.")
                oldest = min(terminal, key=lambda job: (job.created_at, job.id))
                del self._jobs[oldest.id]
            self._jobs[record.id] = record
            snapshot = _snapshot(record)
        try:
            self._runner.submit(self._run, record.id, prepared.table, analysis_key, prepared.params)
        except RuntimeError as exc:
            with self._condition:
                current = self._jobs.get(record.id)
                if current is not None:
                    current.status = "failed"
                    current.error_status = 503
                    current.error_detail = "Analysis job manager is closed."
                    current.updated_at = self._clock()
                    current.version += 1
                    self._condition.notify_all()
            raise AnalysisJobCapacityError(str(exc) or "Analysis job manager is closed.") from exc
        return snapshot

    def _run(
        self,
        job_id: str,
        table: DataTable,
        analysis_key: str,
        params: dict[str, Any],
    ) -> None:
        with self._condition:
            record = self._jobs.get(job_id)
            if record is None:
                return
            record.status = "running"
            record.updated_at = self._clock()
            record.version += 1
            self._condition.notify_all()

        result: dict[str, Any] | None = None
        cached = False
        error_status: int | None = None
        error_detail: str | None = None
        try:
            with self._session_factory() as db:
                execution = self._executor.run(db, table, analysis_key, params)
            result = execution.result
            cached = execution.cached
        except Exception as exc:
            error_status, error_detail = _error_for(exc)

        with self._condition:
            record = self._jobs.get(job_id)
            if record is None:
                return
            if error_status is None:
                record.status = "completed"
                record.result = result
                record.cached = cached
            else:
                record.status = "failed"
                record.error_status = error_status
                record.error_detail = error_detail
            record.updated_at = self._clock()
            record.version += 1
            self._condition.notify_all()

    def snapshot(self, job_id: str, user_id: int) -> AnalysisJobSnapshot | None:
        with self._condition:
            self._prune_locked(self._clock())
            record = self._jobs.get(job_id)
            if record is None or record.user_id != user_id:
                return None
            return _snapshot(record)

    def wait_for_update(
        self, job_id: str, version: int, timeout: float
    ) -> AnalysisJobSnapshot | None:
        with self._condition:
            self._condition.wait_for(
                lambda: job_id not in self._jobs or self._jobs[job_id].version != version,
                timeout=timeout,
            )
            record = self._jobs.get(job_id)
            return _snapshot(record) if record is not None else None

    def close(self) -> None:
        with self._condition:
            self._closed = True
        self._runner.shutdown(wait=False, cancel_futures=True)


__all__ = [
    "AnalysisJobCapacityError",
    "AnalysisJobManager",
    "AnalysisJobSnapshot",
    "AnalysisJobStatus",
]
