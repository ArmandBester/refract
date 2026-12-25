from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.jobs.analysis_executor import (
    AnalysisExecution,
    AnalysisInputError,
    AnalysisMemoryLimitError,
    AnalysisTimeoutError,
    AnalysisWorkerError,
)
from app.jobs.analysis_jobs import (
    AnalysisJobCapacityError,
    AnalysisJobManager,
)
from app.models import DataTable


@dataclass
class FakeExecution:
    result: dict[str, Any]
    cached: bool = False


class FakeScope:
    def __enter__(self) -> Session:
        return object()  # type: ignore[return-value]

    def __exit__(self, *args: object) -> bool:
        return False


class FakeSessionFactory:
    def __call__(self) -> FakeScope:
        return FakeScope()


class FakeExecutor:
    def __init__(self, behavior: Callable[..., AnalysisExecution] | None = None) -> None:
        self.calls: list[dict[str, Any]] = []
        self.behavior = behavior or self._success

    def run(
        self,
        db: Session,
        table: DataTable,
        analysis_key: str,
        params_payload: BaseModel | dict[str, Any],
    ) -> AnalysisExecution:
        self.calls.append(
            {
                "table": table,
                "analysis_key": analysis_key,
                "params": params_payload,
            }
        )
        return self.behavior(db, table, analysis_key, params_payload)

    def _success(
        self,
        db: Session,
        table: DataTable,
        analysis_key: str,
        params_payload: BaseModel | dict[str, Any],
    ) -> AnalysisExecution:
        return AnalysisExecution(
            params={"confidence_level": 0.95, "frequency_bins": 10, "alpha": 0.05},
            result={"table_id": table.id, "analysis": analysis_key, "summary": "Done"},
            summary="Done",
            cached=False,
            worker_pid=123,
        )


class FakeClock:
    def __init__(self) -> None:
        self.now = datetime(2026, 1, 1, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)


class Gate:
    def __init__(self) -> None:
        self.started = threading.Event()
        self.release = threading.Event()

    def wrap(self, behavior: Callable[..., AnalysisExecution]) -> Callable[..., AnalysisExecution]:
        def run(
            db: Session,
            table: DataTable,
            analysis_key: str,
            params_payload: BaseModel | dict[str, Any],
        ) -> AnalysisExecution:
            self.started.set()
            if not self.release.wait(timeout=5):
                raise RuntimeError("test gate timed out")
            return behavior(db, table, analysis_key, params_payload)

        return run


def _table(table_id: int = 1) -> DataTable:
    return DataTable(
        id=table_id,
        name="Example",
        kind="column",
        columns=[{"title": "A", "role": "value", "group": None}],
        rows=[["1"], ["2"], ["4"]],
    )


def _manager(
    executor: FakeExecutor,
    *,
    max_workers: int = 1,
    max_jobs: int = 500,
    ttl_seconds: float = 600.0,
    clock: Callable[[], datetime] | None = None,
) -> AnalysisJobManager:
    return AnalysisJobManager(
        executor,  # type: ignore[arg-type]
        FakeSessionFactory(),  # type: ignore[arg-type]
        max_workers=max_workers,
        max_jobs=max_jobs,
        ttl_seconds=ttl_seconds,
        clock=clock or (lambda: datetime.now(UTC)),
    )


def _wait_for_status(
    manager: AnalysisJobManager,
    job_id: str,
    user_id: int,
    statuses: set[str],
    timeout: float = 5.0,
) -> Any:
    deadline = time.monotonic() + timeout
    while True:
        snapshot = manager.snapshot(job_id, user_id)
        assert snapshot is not None
        if snapshot.status in statuses:
            return snapshot
        assert time.monotonic() < deadline, f"timed out waiting for {statuses}"
        manager.wait_for_update(job_id, snapshot.version, 0.05)


def test_job_runs_and_completes_with_result() -> None:
    executor = FakeExecutor()
    manager = _manager(executor)
    try:
        started = manager.start(7, _table(), "descriptive", {"alpha": 0.01})
        assert started.status == "queued"
        assert started.params == {"confidence_level": 0.95, "frequency_bins": 10, "alpha": 0.01}

        done = _wait_for_status(manager, started.id, 7, {"completed", "failed"})
        assert done.status == "completed"
        assert done.result == {"table_id": 1, "analysis": "descriptive", "summary": "Done"}
        assert done.error_status is None
        assert done.error_detail is None
        assert len(executor.calls) == 1
        assert executor.calls[0]["analysis_key"] == "descriptive"
    finally:
        manager.close()


@pytest.mark.parametrize(
    ("error", "status_code", "detail"),
    [
        (AnalysisInputError("bad data"), 422, "bad data"),
        (AnalysisTimeoutError("too slow"), 504, "too slow"),
        (AnalysisMemoryLimitError("out of memory"), 503, "out of memory"),
        (AnalysisWorkerError("worker stopped"), 503, "worker stopped"),
        (RuntimeError("unexpected"), 500, "unexpected"),
    ],
)
def test_job_errors_map_to_status_codes(error: Exception, status_code: int, detail: str) -> None:
    def fail(*args: Any) -> AnalysisExecution:
        raise error

    executor = FakeExecutor(fail)
    manager = _manager(executor)
    try:
        started = manager.start(7, _table(), "descriptive", {})
        failed = _wait_for_status(manager, started.id, 7, {"completed", "failed"})
        assert failed.status == "failed"
        assert failed.result is None
        assert failed.error_status == status_code
        assert failed.error_detail == detail
    finally:
        manager.close()


def test_invalid_analysis_key_and_params_are_rejected_at_start() -> None:
    executor = FakeExecutor()
    manager = _manager(executor)
    try:
        with pytest.raises(AnalysisInputError, match="Unknown analysis key"):
            manager.start(7, _table(), "no-such-analysis", {})
        with pytest.raises(AnalysisInputError, match="Invalid analysis parameters"):
            manager.start(7, _table(), "descriptive", {"confidence_level": 1.5})
        assert executor.calls == []
        assert len(manager) == 0
    finally:
        manager.close()


def test_snapshot_is_owner_scoped_and_unknown_jobs_are_missing() -> None:
    executor = FakeExecutor()
    manager = _manager(executor)
    try:
        started = manager.start(7, _table(), "descriptive", {})
        _wait_for_status(manager, started.id, 7, {"completed"})
        assert manager.snapshot(started.id, 7) is not None
        assert manager.snapshot(started.id, 8) is None
        assert manager.snapshot("missing", 7) is None
    finally:
        manager.close()


def test_table_and_params_are_frozen_at_start() -> None:
    gate = Gate()
    executor = FakeExecutor(gate.wrap(FakeExecutor()._success))
    manager = _manager(executor)
    table = _table()
    try:
        started = manager.start(7, table, "descriptive", {})
        assert gate.started.wait(timeout=5)
        table.rows[0][0] = "99"
        table.name = "Changed"
        gate.release.set()
        _wait_for_status(manager, started.id, 7, {"completed"})
        seen = executor.calls[0]["table"]
        assert seen.rows == [["1"], ["2"], ["4"]]
        assert seen.name == "Example"
        assert seen is not table
    finally:
        gate.release.set()
        manager.close()


def test_wait_for_update_wakes_on_status_changes() -> None:
    gate = Gate()
    executor = FakeExecutor(gate.wrap(FakeExecutor()._success))
    manager = _manager(executor)
    try:
        started = manager.start(7, _table(), "descriptive", {})
        assert gate.started.wait(timeout=5)
        running = manager.wait_for_update(started.id, started.version, timeout=2)
        assert running is not None
        assert running.status == "running"
        assert running.version != started.version
        gate.release.set()
        completed = manager.wait_for_update(started.id, running.version, timeout=2)
        assert completed is not None
        assert completed.status == "completed"
    finally:
        gate.release.set()
        manager.close()


def test_expired_finished_jobs_are_removed_but_running_jobs_stay() -> None:
    clock = FakeClock()
    gate = Gate()
    success = FakeExecutor()._success

    def behavior(
        db: Session,
        table: DataTable,
        analysis_key: str,
        params_payload: BaseModel | dict[str, Any],
    ) -> AnalysisExecution:
        if table.id == 2:
            gate.started.set()
            if not gate.release.wait(timeout=5):
                raise RuntimeError("test gate timed out")
        return success(db, table, analysis_key, params_payload)

    executor = FakeExecutor(behavior)
    manager = _manager(executor, max_workers=2, ttl_seconds=600, clock=clock)
    try:
        finished = manager.start(7, _table(), "descriptive", {})
        _wait_for_status(manager, finished.id, 7, {"completed"})

        running = manager.start(7, _table(2), "descriptive", {})
        assert gate.started.wait(timeout=5)

        clock.advance(601)
        manager.prune()
        assert manager.snapshot(finished.id, 7) is None
        assert manager.snapshot(running.id, 7) is not None
        assert len(manager) == 1
    finally:
        gate.release.set()
        manager.close()


def test_max_jobs_evicts_oldest_finished_job() -> None:
    clock = FakeClock()
    executor = FakeExecutor()
    manager = _manager(executor, max_jobs=2, clock=clock)
    try:
        first = manager.start(7, _table(1), "descriptive", {})
        _wait_for_status(manager, first.id, 7, {"completed"})
        clock.advance(1)
        second = manager.start(7, _table(2), "descriptive", {})
        _wait_for_status(manager, second.id, 7, {"completed"})
        clock.advance(1)
        third = manager.start(7, _table(3), "descriptive", {})

        assert manager.snapshot(first.id, 7) is None
        assert manager.snapshot(second.id, 7) is not None
        assert manager.snapshot(third.id, 7) is not None
        assert len(manager) == 2
    finally:
        manager.close()


def test_max_jobs_rejects_new_job_when_all_jobs_are_running() -> None:
    gate = Gate()
    executor = FakeExecutor(gate.wrap(FakeExecutor()._success))
    manager = _manager(executor, max_workers=2, max_jobs=1)
    try:
        first = manager.start(7, _table(1), "descriptive", {})
        assert gate.started.wait(timeout=5)
        with pytest.raises(AnalysisJobCapacityError):
            manager.start(7, _table(2), "descriptive", {})
        assert manager.snapshot(first.id, 7) is not None
    finally:
        gate.release.set()
        manager.close()
