from __future__ import annotations


def _create_project(client, name: str = "Experiment") -> int:
    response = client.post("/api/projects", json={"name": name})
    assert response.status_code == 201
    return int(response.json()["id"])


def _create_table(
    client,
    project_id: int,
    *,
    name: str = "Data",
    kind: str = "column",
    rows: list[list[str | None]],
    columns: list[dict[str, object]] | None = None,
) -> dict:
    payload: dict[str, object] = {"name": name, "kind": kind}
    payload["columns"] = (
        columns if columns is not None else [{"title": "Column 1", "role": "value", "group": None}]
    )
    created = client.post(f"/api/projects/{project_id}/tables", json=payload)
    assert created.status_code == 201
    table = created.json()
    updated = client.patch(f"/api/tables/{table['id']}", json={"rows": rows})
    assert updated.status_code == 200
    return updated.json()


def test_descriptive_endpoint_returns_stats_and_summary(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            name="Measurements",
            rows=[
                ["2.1", None],
                ["3.4", "10"],
                ["1.8", "abc"],
                ["2.9", "30"],
                ["4.1", None],
                ["2.2", "25"],
                ["3.0", "20"],
                ["2.7", "15"],
            ],
            columns=[
                {"title": "Control", "role": "value", "group": None},
                {"title": "Dose", "role": "value", "group": None},
            ],
        )
        response = client.post(
            f"/api/tables/{table['id']}/analyses/descriptive",
            json={"confidence_level": 0.9, "frequency_bins": 4, "alpha": 0.01},
        )
        assert response.status_code == 200
        result = response.json()
        assert result["table_id"] == table["id"]
        assert result["table_name"] == "Measurements"
        assert result["kind"] == "column"
        assert result["params"] == {
            "confidence_level": 0.9,
            "frequency_bins": 4,
            "alpha": 0.01,
        }
        assert [column["title"] for column in result["columns"]] == ["Control", "Dose"]
        control = result["columns"][0]
        assert control["n"] == 8
        assert control["missing"] == 0
        assert control["mean"] == 2.775
        assert len(control["frequency"]) == 4
        assert control["shapiro_wilk"]["available"] is True
        assert control["grubbs"]["alpha"] == 0.01
        dose = result["columns"][1]
        assert dose["n"] == 5
        assert dose["missing"] == 2
        assert dose["non_numeric"] == 1
        assert "Control" in result["summary"]
        assert "Dose" in result["summary"]
        names = [check["name"] for check in result["checks"]]
        assert "Numeric data" in names
        assert "Approximately normal data for Grubbs test" in names


def test_descriptive_endpoint_defaults_and_explicit_echo(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id, rows=[["1"], ["2"], ["3"], ["4"]])

        no_body = client.post(f"/api/tables/{table['id']}/analyses/descriptive")
        assert no_body.status_code == 200
        assert no_body.json()["params"] == {
            "confidence_level": 0.95,
            "frequency_bins": 10,
            "alpha": 0.05,
        }

        explicit = client.post(
            f"/api/tables/{table['id']}/analyses/descriptive",
            json={"confidence_level": 0.95, "frequency_bins": 10, "alpha": 0.05},
        )
        assert explicit.status_code == 200
        assert explicit.json()["params"] == no_body.json()["params"]

        invalid = client.post(
            f"/api/tables/{table['id']}/analyses/descriptive",
            json={"confidence_level": 1.5},
        )
        assert invalid.status_code == 422
        invalid_bins = client.post(
            f"/api/tables/{table['id']}/analyses/descriptive",
            json={"frequency_bins": 0},
        )
        assert invalid_bins.status_code == 422


def test_descriptive_endpoint_rejects_non_column_tables(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        xy = client.post(
            f"/api/projects/{project_id}/tables", json={"name": "XY", "kind": "xy"}
        ).json()
        response = client.post(f"/api/tables/{xy['id']}/analyses/descriptive")
        assert response.status_code == 422
        assert "Column tables" in response.json()["detail"]

        grouped = client.post(
            f"/api/projects/{project_id}/tables", json={"name": "Grouped", "kind": "grouped"}
        ).json()
        response = client.post(f"/api/tables/{grouped['id']}/analyses/descriptive")
        assert response.status_code == 422


def test_descriptive_endpoint_recomputes_after_edits(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id, rows=[["1"], ["2"], ["3"]])
        first = client.post(f"/api/tables/{table['id']}/analyses/descriptive").json()
        assert first["columns"][0]["mean"] == 2.0

        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 0, "col": 0, "value": "10"}]},
        )
        assert edited.status_code == 200
        second = client.post(f"/api/tables/{table['id']}/analyses/descriptive").json()
        assert second["columns"][0]["mean"] == 5.0


def test_descriptive_endpoint_is_owner_scoped(app_factory) -> None:
    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client, "Alice")
        table = _create_table(client, project_id, rows=[["1"], ["2"], ["3"]])
        assert client.post(f"/api/tables/{table['id']}/analyses/descriptive").status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        assert client.post(f"/api/tables/{table['id']}/analyses/descriptive").status_code == 404
        assert client.post("/api/tables/999/analyses/descriptive").status_code == 404
