from __future__ import annotations

import pytest
from sqlalchemy import func, select

from app.models import AnalysisCache
from app.services.analysis_registry import ANALYSIS_SPECS, AnalysisSpec
from tests.api.analysis_test_support import memory_limit_rows


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def _create_table(client, rows: list[list[str]] | None = None) -> dict:
    project = client.post("/api/projects", json={"name": "Process pool"})
    assert project.status_code == 201
    created = client.post(
        f"/api/projects/{project.json()['id']}/tables",
        json={
            "name": "Data",
            "kind": "column",
            "columns": [{"title": "A", "role": "value", "group": None}],
        },
    )
    assert created.status_code == 201
    table_id = created.json()["id"]
    updated = client.patch(
        f"/api/tables/{table_id}",
        json={"rows": rows if rows is not None else [["1"], ["2"], ["4"]]},
    )
    assert updated.status_code == 200
    return updated.json()


def test_analysis_endpoint_runs_in_worker_and_reuses_cache(app_factory, monkeypatch) -> None:
    original = ANALYSIS_SPECS["descriptive"]
    parent_calls: list[str] = []

    def fail_in_parent(table, params):
        parent_calls.append("called")
        raise AssertionError("analysis ran in the parent process")

    monkeypatch.setitem(
        ANALYSIS_SPECS,
        "descriptive",
        AnalysisSpec(original.key, original.label, original.params_model, fail_in_parent),
    )
    with app_factory("single_user") as client:
        table = _create_table(client)
        first = client.post(f"/api/tables/{table['id']}/analyses/descriptive")
        assert first.status_code == 200, first.text
        assert first.json()["columns"][0]["mean"] == pytest.approx(7.0 / 3.0)
        assert parent_calls == []

        second = client.post(f"/api/tables/{table['id']}/analyses/descriptive")
        assert second.status_code == 200
        assert second.json() == first.json()
        assert parent_calls == []

        third = client.post(
            f"/api/tables/{table['id']}/analyses/descriptive",
            json={"confidence_level": 0.9, "frequency_bins": 10, "alpha": 0.05},
        )
        assert third.status_code == 200
        with client.app.state.session_factory() as db:
            count = db.scalar(select(func.count()).select_from(AnalysisCache))
        assert count == 2


def test_analysis_timeout_returns_504(app_factory) -> None:
    with app_factory("single_user", analysis_timeout_seconds=0.001) as client:
        table = _create_table(client)
        response = client.post(f"/api/tables/{table['id']}/analyses/descriptive")
        assert response.status_code == 504
        assert "timed out" in response.json()["detail"]


def test_analysis_memory_limit_returns_503(app_factory) -> None:
    with app_factory("single_user", analysis_memory_limit_mb=1) as client:
        table = _create_table(client, memory_limit_rows())
        response = client.post(f"/api/tables/{table['id']}/analyses/descriptive")
        assert response.status_code == 503
        assert "memory limit" in response.json()["detail"]
