from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import func, select

from app.db.base import Base
from app.db.session import create_engine_from_url, make_session_factory
from app.jobs.analysis_executor import (
    AnalysisExecutor,
    AnalysisInputError,
    AnalysisMemoryLimitError,
    AnalysisWorkerError,
    analysis_cache_key,
    validate_analysis_result,
)
from app.models import AnalysisCache, DataTable
from app.stats.descriptive_models import DescriptiveResult


class FakePool:
    def __init__(self, response: dict[str, Any] | None = None) -> None:
        self.calls: list[dict[str, Any]] = []
        self.response = response

    def run(self, task: dict[str, Any], *, timeout_seconds: float | None = None) -> dict[str, Any]:
        self.calls.append(task)
        if self.response is not None:
            return self.response
        return {
            "ok": True,
            "params": task["params"],
            "result": _result_payload(),
            "summary": "Fake summary",
            "worker_pid": 12345,
        }

    def close(self) -> None:
        pass


def _result_payload() -> dict[str, Any]:
    return {
        "table_id": 1,
        "table_name": "Example",
        "kind": "column",
        "params": {"confidence_level": 0.95, "frequency_bins": 10, "alpha": 0.05},
        "columns": [],
        "checks": [],
        "notes": [],
        "summary": "Fake summary",
    }


def _table(table_id: int = 1, name: str = "Example") -> DataTable:
    return DataTable(
        id=table_id,
        name=name,
        kind="column",
        columns=[{"title": "A", "role": "value", "group": None}],
        rows=[["1"], ["2"], ["4"]],
    )


@pytest.fixture
def session_factory(tmp_path: Path):
    engine = create_engine_from_url(f"sqlite:///{tmp_path / 'cache.db'}")
    Base.metadata.create_all(engine)
    try:
        yield make_session_factory(engine)
    finally:
        engine.dispose()


def test_cache_reuses_result_and_writes_once(session_factory) -> None:
    pool = FakePool()
    executor = AnalysisExecutor(pool, cache_max_entries=10)
    with session_factory() as db:
        first = executor.run(db, _table(), "descriptive", {})
        second = executor.run(db, _table(), "descriptive", {})
        count = db.scalar(select(func.count()).select_from(AnalysisCache))
        stored = db.get(AnalysisCache, analysis_cache_key("descriptive", first.params, _table()))
    assert first.cached is False
    assert first.worker_pid == 12345
    assert first.summary == "Fake summary"
    assert second.cached is True
    assert second.worker_pid is None
    assert second.result == first.result
    assert len(pool.calls) == 1
    assert count == 1
    assert stored is not None
    assert validate_analysis_result(DescriptiveResult, first.result).summary == "Fake summary"


def test_cache_key_changes_with_parameters_inputs_and_identity() -> None:
    params = {"confidence_level": 0.95, "frequency_bins": 10, "alpha": 0.05}
    table = _table()
    original = analysis_cache_key("descriptive", params, table)
    assert analysis_cache_key("descriptive", dict(params), _table()) == original
    assert analysis_cache_key("one-sample", params, table) != original
    assert analysis_cache_key("descriptive", {**params, "alpha": 0.01}, table) != original
    assert analysis_cache_key("descriptive", params, _table(name="Other")) != original
    assert analysis_cache_key("descriptive", params, _table(table_id=2)) != original
    changed = _table()
    changed.rows[0][0] = "10"
    assert analysis_cache_key("descriptive", params, changed) != original


def test_cache_limit_evicts_old_entries(session_factory) -> None:
    pool = FakePool()
    executor = AnalysisExecutor(pool, cache_max_entries=2)
    with session_factory() as db:
        hashes = []
        for index in range(3):
            params = {"confidence_level": 0.95, "frequency_bins": 10, "alpha": 0.01 * (index + 1)}
            execution = executor.run(db, _table(table_id=index + 1), "descriptive", params)
            hashes.append(
                analysis_cache_key("descriptive", execution.params, _table(table_id=index + 1))
            )
        count = db.scalar(select(func.count()).select_from(AnalysisCache))
        remaining = set(db.scalars(select(AnalysisCache.content_hash)).all())
    assert count == 2
    assert hashes[2] in remaining
    assert len(remaining) == 2


def test_invalid_parameters_rejected_before_pool(session_factory) -> None:
    pool = FakePool()
    executor = AnalysisExecutor(pool)
    with (
        session_factory() as db,
        pytest.raises(AnalysisInputError, match="Invalid analysis parameters"),
    ):
        executor.run(db, _table(), "descriptive", {"confidence_level": 1.5})
    assert pool.calls == []


def test_worker_error_responses_map_to_typed_errors(session_factory) -> None:
    with session_factory() as db:
        memory = AnalysisExecutor(
            FakePool(
                {"ok": False, "kind": "memory", "message": "Analysis exceeded its memory limit."}
            )
        )
        with pytest.raises(AnalysisMemoryLimitError, match="memory limit"):
            memory.run(db, _table(), "descriptive", {})

        worker = AnalysisExecutor(
            FakePool({"ok": False, "kind": "error", "message": "worker crashed"})
        )
        with pytest.raises(AnalysisWorkerError, match="worker crashed"):
            worker.run(db, _table(), "descriptive", {})

        bad_input = AnalysisExecutor(
            FakePool({"ok": False, "kind": "input", "message": "bad table"})
        )
        with pytest.raises(AnalysisInputError, match="bad table"):
            bad_input.run(db, _table(), "descriptive", {})
