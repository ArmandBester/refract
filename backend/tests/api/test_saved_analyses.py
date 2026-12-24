from __future__ import annotations

import app.services.saved_analyses as saved_service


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
        assert bulk.status_code == 200
        body = bulk.json()
        assert body["table_id"] == table_id
        assert body["total_stale"] == 2
        assert body["recomputed"] == 1
        assert body["failed"] == 1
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

        second = client.post(f"/api/tables/{table_id}/saved-analyses/recompute-stale")
        assert second.status_code == 200
        assert second.json()["total_stale"] == 1
        assert second.json()["failed"] == 1
        assert second.json()["undo_available"] is True

        undone = client.post(f"/api/tables/{table_id}/saved-analyses/recompute-stale/undo")
        assert undone.status_code == 200
        undo_body = undone.json()
        assert undo_body["table_id"] == table_id
        assert undo_body["restored"] == 1
        assert undo_body["skipped"] == 0
        assert undo_body["items"] == [
            {
                "id": descriptive["id"],
                "title": "Summary",
                "status": "restored",
                "reason": None,
            }
        ]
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


def test_bulk_recompute_undo_skips_items_changed_after_recompute(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _column_table(client, project_id)
        table_id = table["id"]
        first = _save(
            client,
            table_id,
            {
                "analysis_key": "descriptive",
                "title": "First",
                "params": {"confidence_level": 0.95, "frequency_bins": 10, "alpha": 0.05},
            },
        )
        second = _save(
            client,
            table_id,
            {
                "analysis_key": "descriptive",
                "title": "Second",
                "params": {"confidence_level": 0.95, "frequency_bins": 10, "alpha": 0.05},
            },
        )
        second_before = client.get(f"/api/saved-analyses/{second['id']}").json()

        client.patch(
            f"/api/tables/{table_id}/cells",
            json={"updates": [{"row": 0, "col": 0, "value": "10"}]},
        )
        bulk = client.post(f"/api/tables/{table_id}/saved-analyses/recompute-stale")
        assert bulk.status_code == 200
        assert bulk.json()["recomputed"] == 2

        client.patch(
            f"/api/tables/{table_id}/cells",
            json={"updates": [{"row": 0, "col": 0, "value": "20"}]},
        )
        manual = client.post(f"/api/saved-analyses/{first['id']}/recompute")
        assert manual.status_code == 200
        first_after_manual = client.get(f"/api/saved-analyses/{first['id']}").json()

        undone = client.post(f"/api/tables/{table_id}/saved-analyses/recompute-stale/undo")
        assert undone.status_code == 200
        body = undone.json()
        assert body["restored"] == 1
        assert body["skipped"] == 1
        by_id = {item["id"]: item for item in body["items"]}
        assert by_id[first["id"]]["status"] == "skipped"
        assert by_id[first["id"]]["reason"] == (
            "The saved analysis changed after the bulk recompute."
        )
        assert by_id[second["id"]]["status"] == "restored"

        first_after_undo = client.get(f"/api/saved-analyses/{first['id']}").json()
        assert first_after_undo["result"] == first_after_manual["result"]
        assert first_after_undo["summary"] == first_after_manual["summary"]
        second_after_undo = client.get(f"/api/saved-analyses/{second['id']}").json()
        assert second_after_undo["result"] == second_before["result"]
        assert second_after_undo["summary"] == second_before["summary"]
        assert (
            client.post(f"/api/tables/{table_id}/saved-analyses/recompute-stale/undo").status_code
            == 404
        )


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
        assert client.post("/api/tables/1/saved-analyses/recompute-stale").status_code == 401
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
            client.post(f"/api/tables/{table['id']}/saved-analyses/recompute-stale").status_code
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
