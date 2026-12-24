from __future__ import annotations

import os
import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app.api.saved_analyses as saved_api
import app.services.saved_analyses as saved_service
from app.core.config import Settings
from app.db.base import Base
from app.db.session import create_engine_from_url, make_session_factory
from app.main import create_app
from app.models import DataTable, SavedAnalysis, SavedAnalysisRecomputeJob


@pytest.fixture(params=["sqlite", pytest.param("postgres", marks=pytest.mark.postgres)])
def app_factory(request: pytest.FixtureRequest, sqlite_app_factory, postgres_app_factory):
    if request.param == "sqlite":
        return sqlite_app_factory
    if not os.environ.get("REFRACT_TEST_DATABASE_URL"):
        pytest.skip("Set REFRACT_TEST_DATABASE_URL to run Postgres tests")
    return postgres_app_factory


@pytest.fixture(params=["sqlite", pytest.param("postgres", marks=pytest.mark.postgres)])
def restart_database_url(request: pytest.FixtureRequest, tmp_path: Path) -> str:
    if request.param == "sqlite":
        return f"sqlite:///{tmp_path / 'restart.db'}"
    if not os.environ.get("REFRACT_TEST_DATABASE_URL"):
        pytest.skip("Set REFRACT_TEST_DATABASE_URL to run Postgres tests")
    return str(request.getfixturevalue("postgres_database_url"))


def _create_project(client, name: str = "Saved analyses") -> int:
    response = client.post("/api/projects", json={"name": name})
    assert response.status_code == 201
    return int(response.json()["id"])


def _create_table(
    client,
    project_id: int,
    *,
    name: str = "Example",
    kind: str = "column",
    columns: list[dict[str, object]],
    rows: list[list[str | None]],
) -> dict:
    created = client.post(
        f"/api/projects/{project_id}/tables",
        json={"name": name, "kind": kind, "columns": columns},
    )
    assert created.status_code == 201
    table = created.json()
    updated = client.patch(f"/api/tables/{table['id']}", json={"rows": rows})
    assert updated.status_code == 200
    return updated.json()


def _column_table(client, project_id: int) -> dict:
    return _create_table(
        client,
        project_id,
        columns=[
            {"title": "Control", "role": "value", "group": None},
            {"title": "Treated", "role": "value", "group": None},
        ],
        rows=[["1", "3"], ["2", "4"], ["3", "5"]],
    )


def _xy_table(client, project_id: int) -> dict:
    return _create_table(
        client,
        project_id,
        name="Curve",
        kind="xy",
        columns=[
            {"title": "X", "role": "x", "group": None},
            {"title": "Y", "role": "y", "group": None},
        ],
        rows=[["1", "2"], ["2", "4"], ["3", "6"], ["4", "8"]],
    )


def _save(client, table_id: int, payload: dict) -> dict:
    response = client.post(f"/api/tables/{table_id}/saved-analyses", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _wait_recompute_job(client, table_id: int, timeout: float = 5.0) -> dict:
    deadline = time.monotonic() + timeout
    while True:
        response = client.get(f"/api/tables/{table_id}/saved-analyses/recompute-stale")
        assert response.status_code == 200
        body = response.json()
        if body["status"] != "running":
            return body
        assert time.monotonic() < deadline, "timed out waiting for recompute job"
        time.sleep(0.02)


def _gate_first_analysis(monkeypatch) -> tuple[threading.Event, threading.Event]:
    started = threading.Event()
    release = threading.Event()
    lock = threading.Lock()
    blocked = False
    original_run = saved_service._run_analysis

    def slow_run(table, analysis_key, params):
        nonlocal blocked
        with lock:
            should_block = not blocked
            blocked = True
        if should_block:
            started.set()
            if not release.wait(timeout=5):
                raise RuntimeError("test gate timed out")
        return original_run(table, analysis_key, params)

    monkeypatch.setattr(saved_service, "_run_analysis", slow_run)
    return started, release


def test_saved_analysis_crud_staleness_and_recompute(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _column_table(client, project_id)
        table_id = table["id"]

        created = _save(
            client,
            table_id,
            {
                "analysis_key": "descriptive",
                "params": {"confidence_level": 0.9, "frequency_bins": 5, "alpha": 0.05},
                "pinned": True,
            },
        )
        saved_id = created["id"]
        assert created["analysis_label"] == "Descriptive statistics"
        assert created["title"] == "Descriptive statistics"
        assert created["pinned"] is True
        assert created["pinned_at"] is not None
        assert created["stale"] is False
        assert "result" not in created
        assert "params" not in created

        detail = client.get(f"/api/saved-analyses/{saved_id}")
        assert detail.status_code == 200
        body = detail.json()
        assert body["params"] == {
            "confidence_level": 0.9,
            "frequency_bins": 5,
            "alpha": 0.05,
        }
        assert body["result"]["table_id"] == table_id
        assert body["result"]["params"]["confidence_level"] == 0.9
        assert body["result"]["columns"][0]["n"] == 3
        assert body["result"]["columns"][0]["mean"] == 2.0
        assert isinstance(body["summary"], str) and body["summary"]

        listed = client.get(f"/api/tables/{table_id}/saved-analyses")
        assert listed.status_code == 200
        items = listed.json()
        assert len(items) == 1
        assert items[0]["id"] == saved_id
        assert "result" not in items[0]
        assert "params" not in items[0]

        renamed = client.patch(
            f"/api/saved-analyses/{saved_id}",
            json={"title": "  Baseline summary  ", "pinned": False},
        )
        assert renamed.status_code == 200
        assert renamed.json()["title"] == "Baseline summary"
        assert renamed.json()["pinned"] is False
        assert renamed.json()["pinned_at"] is None

        edited = client.patch(
            f"/api/tables/{table_id}/cells",
            json={"updates": [{"row": 0, "col": 0, "value": "10"}]},
        )
        assert edited.status_code == 200
        stale_list = client.get(f"/api/tables/{table_id}/saved-analyses").json()
        assert stale_list[0]["stale"] is True

        recomputed = client.post(f"/api/saved-analyses/{saved_id}/recompute")
        assert recomputed.status_code == 200
        assert recomputed.json()["stale"] is False
        refreshed = client.get(f"/api/saved-analyses/{saved_id}").json()
        assert refreshed["result"]["columns"][0]["mean"] == 5.0

        deleted = client.delete(f"/api/saved-analyses/{saved_id}")
        assert deleted.status_code == 204
        assert client.get(f"/api/saved-analyses/{saved_id}").status_code == 404


def test_saved_analysis_staleness_uses_input_columns(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            columns=[
                {"title": "Control", "role": "value", "group": None},
                {"title": "Treated", "role": "value", "group": None},
                {"title": "Other", "role": "value", "group": None},
            ],
            rows=[["1", "3", "5"], ["2", "4", "6"], ["3", "5", "7"]],
        )
        table_id = table["id"]
        two_group = _save(
            client,
            table_id,
            {
                "analysis_key": "two-group",
                "params": {"test": "student_t", "group_a": 0, "group_b": 1},
            },
        )
        descriptive = _save(
            client,
            table_id,
            {
                "analysis_key": "descriptive",
                "params": {"confidence_level": 0.95, "frequency_bins": 10, "alpha": 0.05},
            },
        )
        edited_other = client.patch(
            f"/api/tables/{table_id}/cells",
            json={"updates": [{"row": 0, "col": 2, "value": "50"}]},
        )
        assert edited_other.status_code == 200
        items = {
            item["id"]: item for item in client.get(f"/api/tables/{table_id}/saved-analyses").json()
        }
        assert items[two_group["id"]]["stale"] is False
        assert items[descriptive["id"]]["stale"] is True

        edited_input = client.patch(
            f"/api/tables/{table_id}/cells",
            json={"updates": [{"row": 0, "col": 1, "value": "30"}]},
        )
        assert edited_input.status_code == 200
        items = {
            item["id"]: item for item in client.get(f"/api/tables/{table_id}/saved-analyses").json()
        }
        assert items[two_group["id"]]["stale"] is True


def test_saved_analysis_validation_and_limits(app_factory, monkeypatch) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _column_table(client, project_id)
        table_id = table["id"]
        xy = _xy_table(client, project_id)

        unknown = client.post(
            f"/api/tables/{table_id}/saved-analyses",
            json={"analysis_key": "not-real", "params": {}},
        )
        assert unknown.status_code == 422
        assert "Unknown analysis key" in unknown.json()["detail"]

        bad_params = client.post(
            f"/api/tables/{table_id}/saved-analyses",
            json={"analysis_key": "one-way-anova", "params": {"alpha": 2}},
        )
        assert bad_params.status_code == 422
        assert "Invalid analysis parameters" in bad_params.json()["detail"]

        wrong_kind = client.post(
            f"/api/tables/{xy['id']}/saved-analyses",
            json={"analysis_key": "one-way-anova", "params": {}},
        )
        assert wrong_kind.status_code == 422

        blank_title = client.post(
            f"/api/tables/{table_id}/saved-analyses",
            json={
                "analysis_key": "descriptive",
                "title": "   ",
                "params": {"confidence_level": 0.95, "frequency_bins": 10, "alpha": 0.05},
            },
        )
        assert blank_title.status_code == 422

        missing_params = client.post(
            f"/api/tables/{table_id}/saved-analyses",
            json={"analysis_key": "descriptive"},
        )
        assert missing_params.status_code == 422

        missing_table = client.get("/api/tables/9999/saved-analyses")
        assert missing_table.status_code == 404
        missing_saved = client.get("/api/saved-analyses/9999")
        assert missing_saved.status_code == 404
        missing_job = client.get(f"/api/tables/{table_id}/saved-analyses/recompute-stale")
        assert missing_job.status_code == 404
        no_stale_bulk = client.post(f"/api/tables/{table_id}/saved-analyses/recompute-stale")
        assert no_stale_bulk.status_code == 202
        assert no_stale_bulk.json()["status"] == "completed"
        assert no_stale_bulk.json()["total_stale"] == 0
        missing_undo = client.post(f"/api/tables/{table_id}/saved-analyses/recompute-stale/undo")
        assert missing_undo.status_code == 404

        monkeypatch.setattr(saved_service, "MAX_SAVED_ANALYSES", 1)
        _save(
            client,
            table_id,
            {
                "analysis_key": "descriptive",
                "params": {"confidence_level": 0.95, "frequency_bins": 10, "alpha": 0.05},
            },
        )
        over_limit = client.post(
            f"/api/tables/{table_id}/saved-analyses",
            json={
                "analysis_key": "one-way-anova",
                "params": {"test": "ordinary", "alpha": 0.05},
            },
        )
        assert over_limit.status_code == 422
        assert "at most" in over_limit.json()["detail"]


def test_saved_analysis_failed_recompute_keeps_old_snapshot(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _column_table(client, project_id)
        table_id = table["id"]
        saved = _save(
            client,
            table_id,
            {
                "analysis_key": "one-way-anova",
                "params": {"test": "ordinary", "alpha": 0.05},
            },
        )
        saved_id = saved["id"]
        before = client.get(f"/api/saved-analyses/{saved_id}").json()

        narrowed = client.patch(
            f"/api/tables/{table_id}",
            json={"columns": [{"title": "Only", "role": "value", "group": None}]},
        )
        assert narrowed.status_code == 200
        failed = client.post(f"/api/saved-analyses/{saved_id}/recompute")
        assert failed.status_code == 422
        after = client.get(f"/api/saved-analyses/{saved_id}").json()
        assert after["result"] == before["result"]
        assert after["summary"] == before["summary"]
        assert after["stale"] is True


def test_bulk_recompute_updates_stale_and_keeps_failed_snapshot(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _column_table(client, project_id)
        table_id = table["id"]
        descriptive = _save(
            client,
            table_id,
            {
                "analysis_key": "descriptive",
                "title": "Summary",
                "params": {"confidence_level": 0.95, "frequency_bins": 10, "alpha": 0.05},
            },
        )
        anova = _save(
            client,
            table_id,
            {
                "analysis_key": "one-way-anova",
                "title": "ANOVA",
                "params": {"test": "ordinary", "alpha": 0.05},
            },
        )
        anova_before = client.get(f"/api/saved-analyses/{anova['id']}").json()
        descriptive_before = client.get(f"/api/saved-analyses/{descriptive['id']}").json()

        edited = client.patch(
            f"/api/tables/{table_id}/cells",
            json={"updates": [{"row": 0, "col": 0, "value": "10"}]},
        )
        assert edited.status_code == 200
        narrowed = client.patch(
            f"/api/tables/{table_id}",
            json={"columns": [{"title": "Only", "role": "value", "group": None}]},
        )
        assert narrowed.status_code == 200
        fresh = _save(
            client,
            table_id,
            {
                "analysis_key": "descriptive",
                "title": "Fresh",
                "params": {"confidence_level": 0.95, "frequency_bins": 10, "alpha": 0.05},
            },
        )
        fresh_before = client.get(f"/api/saved-analyses/{fresh['id']}").json()

        bulk = client.post(f"/api/tables/{table_id}/saved-analyses/recompute-stale")
        assert bulk.status_code == 202
        assert bulk.json()["status"] == "running"
        assert bulk.json()["total_stale"] == 2
        body = _wait_recompute_job(client, table_id)
        assert body["status"] == "completed"
        assert body["processed"] == 2
        assert body["error"] is None
        assert body["table_id"] == table_id
        assert body["total_stale"] == 2
        assert body["recomputed"] == 1
        assert body["failed"] == 1
        assert body["skipped"] == 0
        assert body["changed"] == 1
        assert body["undo_available"] is True
        by_id = {item["id"]: item for item in body["items"]}
        assert set(by_id) == {descriptive["id"], anova["id"]}

        ok_item = by_id[descriptive["id"]]
        assert ok_item["status"] == "recomputed"
        assert ok_item["stale"] is False
        assert ok_item["changed"] is True
        assert "columns" in ok_item["changed_sections"]
        assert ok_item["previous_summary"] != ok_item["summary"]
        assert ok_item["error"] is None
        ok_detail = client.get(f"/api/saved-analyses/{descriptive['id']}").json()
        assert ok_detail["stale"] is False
        assert len(ok_detail["result"]["columns"]) == 1
        assert ok_detail["result"]["columns"][0]["mean"] == 5.0

        failed_item = by_id[anova["id"]]
        assert failed_item["status"] == "failed"
        assert failed_item["stale"] is True
        assert failed_item["changed"] is False
        assert failed_item["changed_sections"] == []
        assert failed_item["error"]
        anova_after = client.get(f"/api/saved-analyses/{anova['id']}").json()
        assert anova_after["result"] == anova_before["result"]
        assert anova_after["summary"] == anova_before["summary"]
        assert anova_after["stale"] is True

        fresh_after = client.get(f"/api/saved-analyses/{fresh['id']}").json()
        assert fresh_after == fresh_before

        undone = client.post(f"/api/tables/{table_id}/saved-analyses/recompute-stale/undo")
        assert undone.status_code == 200
        assert undone.json() == {"table_id": table_id, "restored": 1, "skipped": 0}
        descriptive_undone = client.get(f"/api/saved-analyses/{descriptive['id']}").json()
        assert descriptive_undone["params"] == descriptive_before["params"]
        assert descriptive_undone["result"] == descriptive_before["result"]
        assert descriptive_undone["summary"] == descriptive_before["summary"]
        assert descriptive_undone["stale"] is True
        anova_undone = client.get(f"/api/saved-analyses/{anova['id']}").json()
        assert anova_undone["result"] == anova_before["result"]
        assert anova_undone["stale"] is True
        fresh_undone = client.get(f"/api/saved-analyses/{fresh['id']}").json()
        assert fresh_undone == fresh_before
        assert (
            client.post(f"/api/tables/{table_id}/saved-analyses/recompute-stale/undo").status_code
            == 404
        )
        assert (
            client.get(f"/api/tables/{table_id}/saved-analyses/recompute-stale").json()[
                "undo_available"
            ]
            is False
        )


def test_bulk_recompute_runs_in_background_with_progress(app_factory, monkeypatch) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _column_table(client, project_id)
        table_id = table["id"]
        for title in ("Summary A", "Summary B"):
            _save(
                client,
                table_id,
                {
                    "analysis_key": "descriptive",
                    "title": title,
                    "params": {"confidence_level": 0.95, "frequency_bins": 10, "alpha": 0.05},
                },
            )
        edited = client.patch(
            f"/api/tables/{table_id}/cells",
            json={"updates": [{"row": 0, "col": 0, "value": "10"}]},
        )
        assert edited.status_code == 200
        started, release = _gate_first_analysis(monkeypatch)

        started_response = client.post(f"/api/tables/{table_id}/saved-analyses/recompute-stale")
        assert started_response.status_code == 202
        started_body = started_response.json()
        assert started_body["status"] == "running"
        assert started_body["total_stale"] == 2
        assert started_body["processed"] == 0
        try:
            assert started.wait(timeout=5)
            mid = client.get(f"/api/tables/{table_id}/saved-analyses/recompute-stale")
            assert mid.status_code == 200
            mid_body = mid.json()
            assert mid_body["status"] == "running"
            assert mid_body["total_stale"] == 2
            assert mid_body["processed"] == 0
            assert mid_body["items"] == []
            blocked_undo = client.post(
                f"/api/tables/{table_id}/saved-analyses/recompute-stale/undo"
            )
            assert blocked_undo.status_code == 409
        finally:
            release.set()

        finished = _wait_recompute_job(client, table_id)
        assert finished["status"] == "completed"
        assert finished["processed"] == 2
        assert finished["recomputed"] == 2
        assert finished["failed"] == 0
        assert finished["undo_available"] is True
        assert len(finished["items"]) == 2
        assert all(item["status"] == "recomputed" for item in finished["items"])

        again = client.post(f"/api/tables/{table_id}/saved-analyses/recompute-stale")
        assert again.status_code == 202
        assert again.json()["total_stale"] == 0


def test_bulk_recompute_uses_table_state_from_job_start(app_factory, monkeypatch) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _column_table(client, project_id)
        table_id = table["id"]
        saved_ids = [
            _save(
                client,
                table_id,
                {
                    "analysis_key": "descriptive",
                    "title": title,
                    "params": {"confidence_level": 0.95, "frequency_bins": 10, "alpha": 0.05},
                },
            )["id"]
            for title in ("Summary A", "Summary B")
        ]
        edited = client.patch(
            f"/api/tables/{table_id}/cells",
            json={"updates": [{"row": 0, "col": 0, "value": "10"}]},
        )
        assert edited.status_code == 200
        started, release = _gate_first_analysis(monkeypatch)

        started_response = client.post(f"/api/tables/{table_id}/saved-analyses/recompute-stale")
        assert started_response.status_code == 202
        try:
            assert started.wait(timeout=5)
            mid_edit = client.patch(
                f"/api/tables/{table_id}/cells",
                json={"updates": [{"row": 0, "col": 0, "value": "20"}]},
            )
            assert mid_edit.status_code == 200
        finally:
            release.set()

        finished = _wait_recompute_job(client, table_id)
        assert finished["status"] == "completed"
        assert finished["recomputed"] == 2
        assert finished["failed"] == 0
        for saved_id in saved_ids:
            detail = client.get(f"/api/saved-analyses/{saved_id}").json()
            assert detail["stale"] is True
            assert detail["result"]["columns"][0]["mean"] == 5.0


def test_bulk_recompute_does_not_overwrite_concurrent_single_recompute(
    app_factory, monkeypatch
) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _column_table(client, project_id)
        table_id = table["id"]
        first = _save(
            client,
            table_id,
            {
                "analysis_key": "descriptive",
                "title": "Summary A",
                "params": {"confidence_level": 0.95, "frequency_bins": 10, "alpha": 0.05},
            },
        )
        second = _save(
            client,
            table_id,
            {
                "analysis_key": "descriptive",
                "title": "Summary B",
                "params": {"confidence_level": 0.95, "frequency_bins": 10, "alpha": 0.05},
            },
        )
        edited = client.patch(
            f"/api/tables/{table_id}/cells",
            json={"updates": [{"row": 0, "col": 0, "value": "10"}]},
        )
        assert edited.status_code == 200
        started, release = _gate_first_analysis(monkeypatch)

        started_response = client.post(f"/api/tables/{table_id}/saved-analyses/recompute-stale")
        assert started_response.status_code == 202
        try:
            assert started.wait(timeout=5)
            edited_again = client.patch(
                f"/api/tables/{table_id}/cells",
                json={"updates": [{"row": 0, "col": 0, "value": "16"}]},
            )
            assert edited_again.status_code == 200
            concurrent = client.post(f"/api/saved-analyses/{second['id']}/recompute")
            assert concurrent.status_code == 200
            assert concurrent.json()["stale"] is False
        finally:
            release.set()

        finished = _wait_recompute_job(client, table_id)
        assert finished["status"] == "completed"
        assert finished["processed"] == 2
        assert finished["recomputed"] == 1
        assert finished["failed"] == 0
        assert finished["skipped"] == 1
        by_id = {item["id"]: item for item in finished["items"]}
        assert by_id[first["id"]]["status"] == "recomputed"
        assert by_id[second["id"]]["status"] == "skipped"
        assert by_id[second["id"]]["skip_reason"] == "changed"
        assert by_id[second["id"]]["error"] == (
            "Saved analysis changed after the bulk recompute started; it was not overwritten."
        )
        first_detail = client.get(f"/api/saved-analyses/{first['id']}").json()
        assert first_detail["result"]["columns"][0]["mean"] == 5.0
        second_detail = client.get(f"/api/saved-analyses/{second['id']}").json()
        assert second_detail["result"]["columns"][0]["mean"] == 7.0
        assert second_detail["stale"] is False

        undone = client.post(f"/api/tables/{table_id}/saved-analyses/recompute-stale/undo")
        assert undone.status_code == 200
        assert undone.json()["restored"] == 1
        assert undone.json()["skipped"] == 0
        assert (
            client.get(f"/api/saved-analyses/{second['id']}").json()["result"]["columns"][0]["mean"]
            == 7.0
        )


def test_bulk_recompute_skips_renamed_and_deleted_saved_analyses(app_factory, monkeypatch) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _column_table(client, project_id)
        table_id = table["id"]
        saved_ids = [
            _save(
                client,
                table_id,
                {
                    "analysis_key": "descriptive",
                    "title": title,
                    "params": {"confidence_level": 0.95, "frequency_bins": 10, "alpha": 0.05},
                },
            )["id"]
            for title in ("Summary A", "Summary B", "Summary C")
        ]
        edited = client.patch(
            f"/api/tables/{table_id}/cells",
            json={"updates": [{"row": 0, "col": 0, "value": "10"}]},
        )
        assert edited.status_code == 200
        started, release = _gate_first_analysis(monkeypatch)

        started_response = client.post(f"/api/tables/{table_id}/saved-analyses/recompute-stale")
        assert started_response.status_code == 202
        try:
            assert started.wait(timeout=5)
            renamed = client.patch(
                f"/api/saved-analyses/{saved_ids[1]}", json={"title": "Renamed during job"}
            )
            assert renamed.status_code == 200
            deleted = client.delete(f"/api/saved-analyses/{saved_ids[0]}")
            assert deleted.status_code == 204
        finally:
            release.set()

        finished = _wait_recompute_job(client, table_id)
        assert finished["status"] == "completed"
        assert finished["processed"] == 3
        assert finished["recomputed"] == 1
        assert finished["failed"] == 0
        assert finished["skipped"] == 2
        by_id = {item["id"]: item for item in finished["items"]}
        assert by_id[saved_ids[2]]["status"] == "recomputed"
        assert by_id[saved_ids[1]]["status"] == "skipped"
        assert by_id[saved_ids[1]]["skip_reason"] == "changed"
        assert by_id[saved_ids[0]]["status"] == "skipped"
        assert by_id[saved_ids[0]]["skip_reason"] == "deleted"
        renamed_detail = client.get(f"/api/saved-analyses/{saved_ids[1]}").json()
        assert renamed_detail["title"] == "Renamed during job"
        assert renamed_detail["result"]["columns"][0]["mean"] == 2.0
        assert client.get(f"/api/saved-analyses/{saved_ids[0]}").status_code == 404


def test_undo_does_not_overwrite_analysis_changed_after_bulk_recompute(
    app_factory,
) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _column_table(client, project_id)
        table_id = table["id"]
        saved_ids = [
            _save(
                client,
                table_id,
                {
                    "analysis_key": "descriptive",
                    "title": title,
                    "params": {"confidence_level": 0.95, "frequency_bins": 10, "alpha": 0.05},
                },
            )["id"]
            for title in ("Summary A", "Summary B")
        ]
        edited = client.patch(
            f"/api/tables/{table_id}/cells",
            json={"updates": [{"row": 0, "col": 0, "value": "10"}]},
        )
        assert edited.status_code == 200
        started = client.post(f"/api/tables/{table_id}/saved-analyses/recompute-stale")
        assert started.status_code == 202
        finished = _wait_recompute_job(client, table_id)
        assert finished["status"] == "completed"
        assert finished["recomputed"] == 2

        edited_again = client.patch(
            f"/api/tables/{table_id}/cells",
            json={"updates": [{"row": 0, "col": 0, "value": "16"}]},
        )
        assert edited_again.status_code == 200
        concurrent = client.post(f"/api/saved-analyses/{saved_ids[1]}/recompute")
        assert concurrent.status_code == 200

        undone = client.post(f"/api/tables/{table_id}/saved-analyses/recompute-stale/undo")
        assert undone.status_code == 200
        assert undone.json()["restored"] == 1
        assert undone.json()["skipped"] == 1
        first = client.get(f"/api/saved-analyses/{saved_ids[0]}").json()
        assert first["result"]["columns"][0]["mean"] == 2.0
        second = client.get(f"/api/saved-analyses/{saved_ids[1]}").json()
        assert second["result"]["columns"][0]["mean"] == 7.0


def test_bulk_recompute_only_one_worker_claims_job(app_factory, monkeypatch) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _column_table(client, project_id)
        table_id = table["id"]
        for title in ("Summary A", "Summary B"):
            _save(
                client,
                table_id,
                {
                    "analysis_key": "descriptive",
                    "title": title,
                    "params": {"confidence_level": 0.95, "frequency_bins": 10, "alpha": 0.05},
                },
            )
        edited = client.patch(
            f"/api/tables/{table_id}/cells",
            json={"updates": [{"row": 0, "col": 0, "value": "10"}]},
        )
        assert edited.status_code == 200
        session_factory = client.app.state.session_factory
        with session_factory() as db:
            table_row = db.get(DataTable, table_id)
            assert table_row is not None
            job, should_start = saved_service.start_recompute_job(db, table_row)
            assert job.status == "running"
            assert should_start

        calls: list[int] = []
        calls_lock = threading.Lock()
        real_run = saved_service._run_analysis

        def counting_run(table, analysis_key, params):
            with calls_lock:
                calls.append(1)
            return real_run(table, analysis_key, params)

        monkeypatch.setattr(saved_service, "_run_analysis", counting_run)
        started, release = _gate_first_analysis(monkeypatch)

        def worker() -> None:
            with session_factory() as db:
                saved_service.run_recompute_job(db, table_id)

        threads = [threading.Thread(target=worker) for _ in range(2)]
        try:
            for thread in threads:
                thread.start()
            assert started.wait(timeout=5)
            deadline = time.monotonic() + 5
            while sum(thread.is_alive() for thread in threads) > 1:
                assert time.monotonic() < deadline, "second worker did not stop"
                time.sleep(0.01)
            assert calls == []
        finally:
            release.set()
            for thread in threads:
                thread.join(timeout=5)

        assert len(calls) == 2
        finished = _wait_recompute_job(client, table_id)
        assert finished["status"] == "completed"
        assert finished["processed"] == 2
        assert finished["recomputed"] == 2


def test_two_simultaneous_recompute_requests_start_one_worker(app_factory, monkeypatch) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _column_table(client, project_id)
        table_id = table["id"]
        _save(
            client,
            table_id,
            {
                "analysis_key": "descriptive",
                "params": {"confidence_level": 0.95, "frequency_bins": 10, "alpha": 0.05},
            },
        )
        edited = client.patch(
            f"/api/tables/{table_id}/cells",
            json={"updates": [{"row": 0, "col": 0, "value": "10"}]},
        )
        assert edited.status_code == 200

        starts: list[int] = []
        starts_lock = threading.Lock()

        def fake_worker(session_factory, worker_table_id: int) -> None:
            with starts_lock:
                starts.append(worker_table_id)

        monkeypatch.setattr(saved_api, "run_bulk_recompute_job", fake_worker)
        barrier = threading.Barrier(2)
        original_start = saved_service.start_recompute_job

        def synchronized_start(db, table_row):
            barrier.wait(timeout=5)
            return original_start(db, table_row)

        monkeypatch.setattr(saved_service, "start_recompute_job", synchronized_start)
        responses = []

        def send_request() -> None:
            responses.append(client.post(f"/api/tables/{table_id}/saved-analyses/recompute-stale"))

        threads = [threading.Thread(target=send_request) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=10)

        assert len(responses) == 2
        assert all(response.status_code == 202 for response in responses)
        assert starts == [table_id]


def test_recompute_start_marks_job_failed_when_submit_fails(app_factory, monkeypatch) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _column_table(client, project_id)
        table_id = table["id"]
        _save(
            client,
            table_id,
            {
                "analysis_key": "descriptive",
                "params": {"confidence_level": 0.95, "frequency_bins": 10, "alpha": 0.05},
            },
        )
        edited = client.patch(
            f"/api/tables/{table_id}/cells",
            json={"updates": [{"row": 0, "col": 0, "value": "10"}]},
        )
        assert edited.status_code == 200

        executor = client.app.state.recompute_executor
        real_submit = executor.submit
        fail_submit = True

        def submit(*args, **kwargs):
            if fail_submit:
                raise RuntimeError("executor is closed")
            return real_submit(*args, **kwargs)

        monkeypatch.setattr(executor, "submit", submit)
        response = client.post(f"/api/tables/{table_id}/saved-analyses/recompute-stale")
        assert response.status_code == 202
        assert response.json()["status"] == "failed"
        assert response.json()["error"] == "executor is closed"

        job = client.get(f"/api/tables/{table_id}/saved-analyses/recompute-stale")
        assert job.status_code == 200
        assert job.json()["status"] == "failed"
        undo = client.post(f"/api/tables/{table_id}/saved-analyses/recompute-stale/undo")
        assert undo.status_code == 404

        fail_submit = False
        restarted = client.post(f"/api/tables/{table_id}/saved-analyses/recompute-stale")
        assert restarted.status_code == 202
        assert restarted.json()["status"] == "running"
        finished = _wait_recompute_job(client, table_id)
        assert finished["status"] == "completed"
        assert finished["recomputed"] == 1


def test_cancel_bulk_recompute_stops_before_next_item(app_factory, monkeypatch) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _column_table(client, project_id)
        table_id = table["id"]
        saved_ids = [
            _save(
                client,
                table_id,
                {
                    "analysis_key": "descriptive",
                    "title": title,
                    "params": {"confidence_level": 0.95, "frequency_bins": 10, "alpha": 0.05},
                },
            )["id"]
            for title in ("Summary A", "Summary B")
        ]
        edited = client.patch(
            f"/api/tables/{table_id}/cells",
            json={"updates": [{"row": 0, "col": 0, "value": "10"}]},
        )
        assert edited.status_code == 200
        assert (
            client.post(f"/api/tables/{table_id}/saved-analyses/recompute-stale/cancel").status_code
            == 404
        )
        started, release = _gate_first_analysis(monkeypatch)

        started_response = client.post(f"/api/tables/{table_id}/saved-analyses/recompute-stale")
        assert started_response.status_code == 202
        assert started_response.json()["cancel_requested"] is False
        try:
            assert started.wait(timeout=5)
            cancelled = client.post(f"/api/tables/{table_id}/saved-analyses/recompute-stale/cancel")
            assert cancelled.status_code == 202
            assert cancelled.json()["status"] == "running"
            assert cancelled.json()["cancel_requested"] is True
        finally:
            release.set()

        finished = _wait_recompute_job(client, table_id)
        assert finished["status"] == "cancelled"
        assert finished["total_stale"] == 2
        assert finished["processed"] == 1
        assert finished["recomputed"] == 1
        assert finished["failed"] == 0
        assert finished["skipped"] == 0
        assert finished["undo_available"] is True
        saved = client.get(f"/api/tables/{table_id}/saved-analyses").json()
        assert sum(item["stale"] for item in saved) == 1
        undone = client.post(f"/api/tables/{table_id}/saved-analyses/recompute-stale/undo")
        assert undone.status_code == 200
        assert undone.json()["restored"] == 1
        assert undone.json()["skipped"] == 0
        assert (
            client.post(f"/api/tables/{table_id}/saved-analyses/recompute-stale/cancel").status_code
            == 409
        )

        restarted = client.post(f"/api/tables/{table_id}/saved-analyses/recompute-stale")
        assert restarted.status_code == 202
        assert restarted.json()["cancel_requested"] is False
        completed = _wait_recompute_job(client, table_id)
        assert completed["status"] == "completed"
        assert completed["processed"] == 2
        assert {item["id"] for item in completed["items"]} == set(saved_ids)


def test_restart_marks_running_recompute_job_as_interrupted(
    tmp_path: Path, restart_database_url: str
) -> None:
    url = restart_database_url
    engine = create_engine_from_url(url)
    Base.metadata.create_all(engine)
    engine.dispose()
    settings = Settings(
        auth_mode="single_user",
        database_url=url,
        static_dir=str(tmp_path / "static"),
    )

    with TestClient(create_app(settings)) as client:
        project_id = _create_project(client)
        table = _column_table(client, project_id)
        table_id = table["id"]
        saved = _save(
            client,
            table_id,
            {
                "analysis_key": "descriptive",
                "params": {"confidence_level": 0.95, "frequency_bins": 10, "alpha": 0.05},
            },
        )
        other_table = _column_table(client, project_id)
        edited = client.patch(
            f"/api/tables/{table_id}/cells",
            json={"updates": [{"row": 0, "col": 0, "value": "10"}]},
        )
        assert edited.status_code == 200

    engine = create_engine_from_url(url)
    session_factory = make_session_factory(engine)
    with session_factory() as db:
        table_row = db.get(DataTable, table_id)
        assert table_row is not None
        saved_row = db.get(SavedAnalysis, saved["id"])
        assert saved_row is not None
        snapshot = {
            "saved_id": saved_row.id,
            "result": saved_row.result,
            "summary": saved_row.summary,
            "table_fingerprint": saved_row.table_fingerprint,
        }
        saved_service.recompute_saved_analysis(db, saved_row)
        snapshot["version"] = saved_row.version
        saved_service._store_recompute_batch(db, table_row, [snapshot])
        db.add(
            SavedAnalysisRecomputeJob(
                table_id=table_id,
                status="running",
                total_stale=1,
                processed=1,
                recomputed=1,
                changed=1,
                undo_available=True,
            )
        )
        db.add(SavedAnalysisRecomputeJob(table_id=other_table["id"], status="completed"))
        db.commit()
    engine.dispose()

    with TestClient(create_app(settings)) as client:
        recovered = client.get(f"/api/tables/{table_id}/saved-analyses/recompute-stale")
        assert recovered.status_code == 200
        body = recovered.json()
        assert body["status"] == "failed"
        assert body["error"] == "Interrupted by backend restart. Start the recompute again."
        assert body["processed"] == 1

        other = client.get(f"/api/tables/{other_table['id']}/saved-analyses/recompute-stale")
        assert other.status_code == 200
        assert other.json()["status"] == "completed"

        undone = client.post(f"/api/tables/{table_id}/saved-analyses/recompute-stale/undo")
        assert undone.status_code == 200
        assert undone.json() == {"table_id": table_id, "restored": 1, "skipped": 0}
        restored = client.get(f"/api/saved-analyses/{saved['id']}").json()
        assert restored["stale"] is True

        restarted = client.post(f"/api/tables/{table_id}/saved-analyses/recompute-stale")
        assert restarted.status_code == 202
        assert restarted.json()["status"] == "running"
        assert restarted.json()["total_stale"] == 1
        finished = _wait_recompute_job(client, table_id)
        assert finished["status"] == "completed"
        assert finished["recomputed"] == 1


def test_saved_analysis_pinned_order_and_table_cascade(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _column_table(client, project_id)
        table_id = table["id"]
        unpinned = _save(
            client,
            table_id,
            {
                "analysis_key": "descriptive",
                "params": {"confidence_level": 0.95, "frequency_bins": 10, "alpha": 0.05},
            },
        )
        pinned = _save(
            client,
            table_id,
            {
                "analysis_key": "one-way-anova",
                "params": {"test": "welch", "alpha": 0.05},
                "pinned": True,
            },
        )
        listed = client.get(f"/api/tables/{table_id}/saved-analyses").json()
        assert [item["id"] for item in listed] == [pinned["id"], unpinned["id"]]

        assert client.delete(f"/api/tables/{table_id}").status_code == 204
        assert client.get(f"/api/saved-analyses/{pinned['id']}").status_code == 404


def test_saved_analysis_requires_owner_in_multi_user_mode(app_factory) -> None:
    with app_factory("multi_user") as client:
        assert client.get("/api/tables/1/saved-analyses").status_code == 401
        assert client.get("/api/saved-analyses/1").status_code == 401
        assert client.get("/api/tables/1/saved-analyses/recompute-stale").status_code == 401
        assert client.post("/api/tables/1/saved-analyses/recompute-stale").status_code == 401
        assert client.post("/api/tables/1/saved-analyses/recompute-stale/cancel").status_code == 401
        assert client.post("/api/tables/1/saved-analyses/recompute-stale/undo").status_code == 401

        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client, "Alice project")
        table = _column_table(client, project_id)
        saved = _save(
            client,
            table["id"],
            {
                "analysis_key": "descriptive",
                "params": {"confidence_level": 0.95, "frequency_bins": 10, "alpha": 0.05},
            },
        )
        saved_id = saved["id"]

        client.post("/api/auth/logout")
        client.post("/api/auth/register", json={"username": "bob", "password": "password123"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password123"})
        assert client.get(f"/api/tables/{table['id']}/saved-analyses").status_code == 404
        assert (
            client.get(f"/api/tables/{table['id']}/saved-analyses/recompute-stale").status_code
            == 404
        )
        assert (
            client.post(f"/api/tables/{table['id']}/saved-analyses/recompute-stale").status_code
            == 404
        )
        assert (
            client.post(
                f"/api/tables/{table['id']}/saved-analyses/recompute-stale/cancel"
            ).status_code
            == 404
        )
        assert (
            client.post(
                f"/api/tables/{table['id']}/saved-analyses/recompute-stale/undo"
            ).status_code
            == 404
        )
        assert client.get(f"/api/saved-analyses/{saved_id}").status_code == 404
        assert (
            client.patch(f"/api/saved-analyses/{saved_id}", json={"pinned": True}).status_code
            == 404
        )
        assert client.post(f"/api/saved-analyses/{saved_id}/recompute").status_code == 404
        assert client.delete(f"/api/saved-analyses/{saved_id}").status_code == 404
