from __future__ import annotations

from sqlalchemy import func, select

from app.models import AnalysisCache
from app.services.analysis_registry import ANALYSIS_SPECS, AnalysisSpec


def memory_limit_rows() -> list[list[str]]:
    return [[str(i)] for i in range(2000)]


def disable_analysis_run(monkeypatch, *keys: str) -> list[str]:
    parent_calls: list[str] = []

    def fail_in_parent(table, params):
        parent_calls.append("called")
        raise AssertionError("analysis ran in the parent process")

    for key in keys:
        original = ANALYSIS_SPECS[key]
        monkeypatch.setitem(
            ANALYSIS_SPECS,
            key,
            AnalysisSpec(original.key, original.label, original.params_model, fail_in_parent),
        )
    return parent_calls


def analysis_cache_count(client) -> int:
    with client.app.state.session_factory() as db:
        count = db.scalar(select(func.count()).select_from(AnalysisCache))
    return int(count or 0)
