from __future__ import annotations

import os

import pytest

from app.jobs import analysis_pool
from app.jobs.analysis_pool import AnalysisPool, AnalysisTimeoutError


def _descriptive_task(row_count: int | None = None) -> dict:
    rows = [["1"], ["2"], ["4"]] if row_count is None else [[str(i)] for i in range(row_count)]
    return {
        "analysis_key": "descriptive",
        "params": {"confidence_level": 0.95, "frequency_bins": 10, "alpha": 0.05},
        "table": {
            "id": 1,
            "name": "Example",
            "kind": "column",
            "columns": [{"title": "A", "role": "value", "group": None}],
            "rows": rows,
        },
    }


def test_pool_runs_analysis_in_child_process_and_replaces_timed_out_worker() -> None:
    pool = AnalysisPool(workers=1, timeout_seconds=10, memory_limit_mb=1024)
    try:
        first = pool.run(_descriptive_task())
        assert first["ok"] is True
        assert first["worker_pid"] != os.getpid()
        assert first["result"]["columns"][0]["mean"] == pytest.approx(7.0 / 3.0)

        with pytest.raises(AnalysisTimeoutError, match="timed out"):
            pool.run(_descriptive_task(), timeout_seconds=0.000001)

        second = pool.run(_descriptive_task())
        assert second["ok"] is True
        assert second["worker_pid"] != first["worker_pid"]
        assert second["result"]["columns"][0]["mean"] == pytest.approx(7.0 / 3.0)
    finally:
        pool.close()


def test_pool_memory_limit_returns_clear_failure() -> None:
    pool = AnalysisPool(workers=1, timeout_seconds=10, memory_limit_mb=1)
    try:
        response = pool.run(_descriptive_task(row_count=2000))
        assert response["ok"] is False
        assert response["kind"] == "memory"
        assert "memory limit" in response["message"]
    finally:
        pool.close()


def test_memory_error_maps_to_memory_limit(monkeypatch) -> None:
    def fail(task: dict) -> dict:
        raise MemoryError("out of memory")

    monkeypatch.setattr(analysis_pool, "_run_registered_analysis", fail)
    monkeypatch.setattr(analysis_pool, "_set_memory_limit", lambda limit: (0, 0))
    monkeypatch.setattr(analysis_pool, "_restore_memory_limit", lambda previous: None)
    response = analysis_pool._execute_worker_task(_descriptive_task(), 1)
    assert response["ok"] is False
    assert response["kind"] == "memory"
    assert "memory limit" in response["message"]


@pytest.mark.parametrize(
    "message",
    [
        "error return without exception set",
        "<function _JoinCondition.__init__> returned NULL without setting an exception",
    ],
)
def test_low_memory_system_error_maps_to_memory_limit(monkeypatch, message: str) -> None:
    def fail(task: dict) -> dict:
        raise SystemError(message)

    monkeypatch.setattr(analysis_pool, "_run_registered_analysis", fail)
    monkeypatch.setattr(analysis_pool, "_set_memory_limit", lambda limit: (0, 0))
    monkeypatch.setattr(analysis_pool, "_restore_memory_limit", lambda previous: None)
    response = analysis_pool._execute_worker_task(_descriptive_task(), 1)
    assert response["ok"] is False
    assert response["kind"] == "memory"
    assert "memory limit" in response["message"]
