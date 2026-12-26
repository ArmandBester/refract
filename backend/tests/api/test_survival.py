from __future__ import annotations

import time

import pytest


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def _create_project(client, name: str = "Survival") -> int:
    response = client.post("/api/projects", json={"name": name})
    assert response.status_code == 201
    return int(response.json()["id"])


def _columns() -> list[dict[str, object]]:
    return [
        {"title": "Time", "role": "time", "group": None},
        {"title": "Event", "role": "event", "group": None},
        {"title": "Group", "role": "group", "group": None},
    ]


def _create_table(
    client,
    project_id: int,
    rows: list[list[str | None]] | None = None,
    columns: list[dict[str, object]] | None = None,
) -> dict:
    created = client.post(
        f"/api/projects/{project_id}/tables",
        json={"name": "Times", "kind": "survival", "columns": columns or _columns()},
    )
    assert created.status_code == 201, created.text
    table = created.json()
    if rows is not None:
        updated = client.patch(f"/api/tables/{table['id']}", json={"rows": rows})
        assert updated.status_code == 200, updated.text
        table = updated.json()
    return table


def test_survival_table_defaults_validation_and_cells(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        default = client.post(
            f"/api/projects/{project_id}/tables",
            json={"name": "Times", "kind": "survival"},
        )
        assert default.status_code == 201
        table = default.json()
        assert table["kind"] == "survival"
        assert table["columns"] == _columns()
        assert len(table["rows"]) == 10

        table_id = table["id"]
        for columns in (
            [
                {"title": "Event", "role": "event", "group": None},
                {"title": "Time", "role": "time", "group": None},
            ],
            [
                {"title": "Time", "role": "time", "group": None},
                {"title": "Group", "role": "group", "group": None},
            ],
            [
                {"title": "Time", "role": "time", "group": None},
                {"title": "Event", "role": "event", "group": None},
                {"title": "Extra", "role": "value", "group": None},
            ],
            [
                {"title": "Time", "role": "time", "group": None},
                {"title": "Event", "role": "event", "group": None},
                {"title": "Group", "role": "group", "group": None},
                {"title": "Group 2", "role": "group", "group": None},
            ],
        ):
            bad = client.patch(f"/api/tables/{table_id}", json={"columns": columns})
            assert bad.status_code == 422, columns

        two_columns = [
            {"title": "Time", "role": "time", "group": None},
            {"title": "Event", "role": "event", "group": None},
        ]
        ok_two = client.patch(f"/api/tables/{table_id}", json={"columns": two_columns})
        assert ok_two.status_code == 200, ok_two.text
        ok_three = client.patch(f"/api/tables/{table_id}", json={"columns": _columns()})
        assert ok_three.status_code == 200, ok_three.text

        for rows in (
            [["-1", "1", "A"]],
            [["abc", "1", "A"]],
            [["1", "2", "A"]],
            [["1", "yes", "A"]],
        ):
            bad_rows = client.patch(f"/api/tables/{table_id}", json={"rows": rows})
            assert bad_rows.status_code == 422, rows

        good_rows = client.patch(
            f"/api/tables/{table_id}",
            json={"rows": [["0", "1", "A"], ["", None, None], ["2", "0", "A"]]},
        )
        assert good_rows.status_code == 200, good_rows.text

        bad_cell = client.patch(
            f"/api/tables/{table_id}/cells",
            json={"updates": [{"row": 0, "col": 0, "value": "-5"}]},
        )
        assert bad_cell.status_code == 422
        bad_event = client.patch(
            f"/api/tables/{table_id}/cells",
            json={"updates": [{"row": 0, "col": 1, "value": "3"}]},
        )
        assert bad_event.status_code == 422
        good_cell = client.patch(
            f"/api/tables/{table_id}/cells",
            json={"updates": [{"row": 2, "col": 0, "value": "4"}]},
        )
        assert good_cell.status_code == 200

        imported = client.post(
            f"/api/projects/{project_id}/tables/import",
            json={
                "name": "Imported times",
                "kind": "survival",
                "csv_text": "Time,Event,Group\n1,1,A\n2,0,A\n1,1,B\n3,1,B\n",
                "has_header": True,
                "delimiter": "auto",
            },
        )
        assert imported.status_code == 201, imported.text
        assert imported.json()["columns"] == _columns()
        bad_import = client.post(
            f"/api/projects/{project_id}/tables/import",
            json={
                "name": "Bad times",
                "kind": "survival",
                "csv_text": "Time,Event,Group\n1,1,A\n-2,0,A\n",
                "has_header": True,
            },
        )
        assert bad_import.status_code == 422
        bad_import_event = client.post(
            f"/api/projects/{project_id}/tables/import",
            json={
                "name": "Bad events",
                "kind": "survival",
                "csv_text": "Time,Event,Group\n1,1,A\n2,event,A\n",
                "has_header": True,
            },
        )
        assert bad_import_event.status_code == 422


def test_survival_endpoint_defaults_and_explicit_params(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            rows=[
                ["1", "1", "A"],
                ["2", "0", "A"],
                ["2", "1", "A"],
                ["3", "1", "A"],
                ["4", "0", "A"],
                ["5", "1", "B"],
                ["6", "1", "B"],
                ["6", "0", "B"],
                ["7", "1", "B"],
                ["8", "0", "B"],
            ],
        )
        response = client.post(f"/api/tables/{table['id']}/analyses/survival")
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["table_id"] == table["id"]
        assert result["table_name"] == "Times"
        assert result["kind"] == "survival"
        assert result["params"] == {
            "alpha": 0.05,
            "confidence_level": 0.95,
            "trend_scores": None,
        }
        assert result["rows"] == {
            "total_rows": 10,
            "subjects": 10,
            "groups": 2,
            "events": 6,
            "censored": 4,
            "missing_rows": 0,
            "zero_time_rows": 0,
        }
        assert [curve["group"] for curve in result["curves"]] == ["A", "B"]
        assert result["curves"][0]["median_survival"] == 3.0
        assert result["curves"][1]["median_survival"] == 7.0
        assert result["curves"][0]["points"][0]["survival"] == pytest.approx(0.8)
        assert result["log_rank"]["available"] is True
        assert result["log_rank"]["statistic"] == pytest.approx(4.468415850480725)
        assert result["log_rank"]["df"] == 1
        assert result["log_rank"]["p_value"] == pytest.approx(0.034526989055866056)
        assert result["checks"]
        assert "log-rank" in result["summary"]

        explicit = client.post(
            f"/api/tables/{table['id']}/analyses/survival",
            json={"alpha": 0.01, "confidence_level": 0.9},
        )
        assert explicit.status_code == 200
        explicit_result = explicit.json()
        assert explicit_result["params"] == {
            "alpha": 0.01,
            "confidence_level": 0.9,
            "trend_scores": None,
        }
        assert explicit_result["curves"][0]["points"][0]["ci_lower"] != pytest.approx(
            result["curves"][0]["points"][0]["ci_lower"]
        )

        for payload in (
            {"alpha": 0.0},
            {"alpha": 1.0},
            {"confidence_level": 0.0},
            {"confidence_level": 1.0},
        ):
            invalid = client.post(
                f"/api/tables/{table['id']}/analyses/survival",
                json=payload,
            )
            assert invalid.status_code == 422, payload

        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 0, "col": 0, "value": "0"}]},
        )
        assert edited.status_code == 200
        recomputed = client.post(f"/api/tables/{table['id']}/analyses/survival")
        assert recomputed.status_code == 200
        assert recomputed.json()["rows"]["zero_time_rows"] == 1
        assert any("time 0" in note for note in recomputed.json()["notes"])

        column = client.post(
            f"/api/projects/{project_id}/tables",
            json={"name": "Columns", "kind": "column"},
        ).json()
        wrong_kind = client.post(f"/api/tables/{column['id']}/analyses/survival")
        assert wrong_kind.status_code == 422
        assert "Survival tables" in wrong_kind.json()["detail"]

    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            rows=[["1", "1", "A"], ["2", "0", "A"], ["1", "1", "B"], ["3", "1", "B"]],
        )
        assert client.post(f"/api/tables/{table['id']}/analyses/survival").status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        assert client.post(f"/api/tables/{table['id']}/analyses/survival").status_code == 404
        assert client.post("/api/tables/9999/analyses/survival").status_code == 404


def test_survival_trend_scores_and_validation(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            rows=[
                ["1", "1", "A"],
                ["2", "0", "A"],
                ["2", "1", "A"],
                ["3", "1", "A"],
                ["4", "0", "A"],
                ["5", "1", "B"],
                ["6", "1", "B"],
                ["6", "0", "B"],
                ["7", "1", "B"],
                ["8", "0", "B"],
            ],
        )
        default = client.post(f"/api/tables/{table['id']}/analyses/survival")
        assert default.status_code == 200
        default_result = default.json()
        assert default_result["log_rank_trend"]["available"] is True
        assert default_result["log_rank_trend"]["scores"] == {"A": 1.0, "B": 2.0}
        assert default_result["log_rank_trend"]["df"] == 1
        assert default_result["log_rank_trend"]["statistic"] == pytest.approx(
            default_result["log_rank"]["statistic"]
        )

        custom_payload = {
            "alpha": 0.05,
            "confidence_level": 0.95,
            "trend_scores": {"A": 0, "B": 5},
        }
        custom = client.post(f"/api/tables/{table['id']}/analyses/survival", json=custom_payload)
        assert custom.status_code == 200, custom.text
        custom_result = custom.json()
        assert custom_result["params"]["trend_scores"] == {"A": 0.0, "B": 5.0}
        assert custom_result["log_rank_trend"]["statistic"] == pytest.approx(
            default_result["log_rank_trend"]["statistic"]
        )

        equal = client.post(
            f"/api/tables/{table['id']}/analyses/survival",
            json={"trend_scores": {"A": 1, "B": 1}},
        )
        assert equal.status_code == 200
        assert equal.json()["log_rank_trend"]["available"] is False
        assert "not all equal" in equal.json()["log_rank_trend"]["note"]

        for payload in (
            {"trend_scores": {"A": 1}},
            {"trend_scores": {"A": 1, "B": 2, "C": 3}},
            {"trend_scores": {"A": "bad", "B": 2}},
            {"trend_scores": {"A": 1, "B": None}},
        ):
            invalid = client.post(f"/api/tables/{table['id']}/analyses/survival", json=payload)
            assert invalid.status_code == 422, payload

        saved = client.post(
            f"/api/tables/{table['id']}/saved-analyses",
            json={"analysis_key": "survival", "params": custom_payload},
        )
        assert saved.status_code == 201, saved.text
        detail = client.get(f"/api/saved-analyses/{saved.json()['id']}")
        assert detail.json()["result"]["log_rank_trend"]["scores"] == {"A": 0.0, "B": 5.0}

        job = client.post(
            f"/api/tables/{table['id']}/analysis-jobs",
            json={"analysis_key": "survival", "params": custom_payload},
        )
        assert job.status_code == 202, job.text
        done = _wait_job(client, job.json()["id"])
        assert done["status"] == "completed"
        job_result = client.get(f"/api/analysis-jobs/{job.json()['id']}/result").json()
        assert job_result["log_rank_trend"]["available"] is True
        assert job_result["log_rank_trend"]["scores"] == {"A": 0.0, "B": 5.0}


def _wait_job(client, job_id: str, timeout: float = 10.0) -> dict:
    deadline = time.monotonic() + timeout
    while True:
        response = client.get(f"/api/analysis-jobs/{job_id}")
        assert response.status_code == 200
        body = response.json()
        if body["status"] in {"completed", "failed"}:
            return body
        assert time.monotonic() < deadline, "timed out waiting for analysis job"
        time.sleep(0.02)


def test_survival_saved_analysis_and_async_job(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            rows=[
                ["1", "1", "A"],
                ["2", "0", "A"],
                ["3", "1", "A"],
                ["1", "1", "B"],
                ["2", "1", "B"],
                ["4", "0", "B"],
            ],
        )
        saved = client.post(
            f"/api/tables/{table['id']}/saved-analyses",
            json={
                "analysis_key": "survival",
                "params": {"alpha": 0.05, "confidence_level": 0.95},
            },
        )
        assert saved.status_code == 201, saved.text
        detail = client.get(f"/api/saved-analyses/{saved.json()['id']}")
        assert detail.status_code == 200
        assert detail.json()["params"] == {
            "alpha": 0.05,
            "confidence_level": 0.95,
            "trend_scores": None,
        }
        assert detail.json()["result"]["log_rank"]["available"] is True
        assert detail.json()["stale"] is False

        job = client.post(
            f"/api/tables/{table['id']}/analysis-jobs",
            json={"analysis_key": "survival", "params": {}},
        )
        assert job.status_code == 202, job.text
        done = _wait_job(client, job.json()["id"])
        assert done["status"] == "completed"
        result = client.get(f"/api/analysis-jobs/{job.json()['id']}/result").json()
        assert [curve["group"] for curve in result["curves"]] == ["A", "B"]
        assert result["log_rank"]["available"] is True
