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


def test_one_sample_endpoint_returns_test_results_and_summary(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            name="One sample",
            rows=[
                ["2.1", "10"],
                ["3.4", "11"],
                ["1.8", "abc"],
                ["2.9", "13"],
                ["4.1", "14"],
                ["2.2", "15"],
                ["3.0", "16"],
                ["2.7", "17"],
            ],
            columns=[
                {"title": "Control", "role": "value", "group": None},
                {"title": "Dose", "role": "value", "group": None},
            ],
        )
        response = client.post(
            f"/api/tables/{table['id']}/analyses/one-sample",
            json={
                "test": "wilcoxon",
                "null_value": 2.5,
                "alternative": "greater",
                "confidence_level": 0.9,
                "alpha": 0.01,
                "continuity_correction": False,
            },
        )
        assert response.status_code == 200
        result = response.json()
        assert result["table_id"] == table["id"]
        assert result["table_name"] == "One sample"
        assert result["kind"] == "column"
        assert result["params"] == {
            "test": "wilcoxon",
            "null_value": 2.5,
            "alternative": "greater",
            "confidence_level": 0.9,
            "alpha": 0.01,
            "continuity_correction": False,
        }
        assert [column["title"] for column in result["columns"]] == ["Control", "Dose"]
        control = result["columns"][0]
        assert control["n"] == 8
        assert control["missing"] == 0
        assert control["t_test"] is None
        assert control["wilcoxon"]["available"] is True
        assert control["wilcoxon"]["method"] == "exact"
        assert control["wilcoxon"]["ci_lower"] is not None
        assert control["wilcoxon"]["ci_upper"] is None
        assert control["wilcoxon"]["ci_method"] == "normal_approximation"
        dose = result["columns"][1]
        assert dose["n"] == 7
        assert dose["non_numeric"] == 1
        assert dose["wilcoxon"]["available"] is True
        assert "Wilcoxon signed-rank test" in result["summary"]
        assert "Control" in result["summary"]
        names = [check["name"] for check in result["checks"]]
        assert names == [
            "Numeric data",
            "At least 1 nonzero difference",
            "Nonzero differences",
            "Symmetry of differences",
        ]

        t_response = client.post(
            f"/api/tables/{table['id']}/analyses/one-sample",
            json={"test": "t", "null_value": 2.5, "alternative": "two-sided"},
        )
        assert t_response.status_code == 200
        t_result = t_response.json()
        t_control = t_result["columns"][0]
        assert t_control["wilcoxon"] is None
        assert t_control["t_test"]["available"] is True
        assert t_control["t_test"]["df"] == 7
        assert 0.0 <= t_control["t_test"]["p_value"] <= 1.0
        assert "One-sample t test" in t_result["summary"]


def test_one_sample_endpoint_defaults_invalid_and_revision(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id, rows=[["1"], ["2"], ["3"], ["4"]])

        no_body = client.post(f"/api/tables/{table['id']}/analyses/one-sample")
        assert no_body.status_code == 200
        assert no_body.json()["params"] == {
            "test": "t",
            "null_value": 0.0,
            "alternative": "two-sided",
            "confidence_level": 0.95,
            "alpha": 0.05,
            "continuity_correction": True,
        }

        explicit = client.post(
            f"/api/tables/{table['id']}/analyses/one-sample",
            json={
                "test": "t",
                "null_value": 0.0,
                "alternative": "two-sided",
                "confidence_level": 0.95,
                "alpha": 0.05,
                "continuity_correction": True,
            },
        )
        assert explicit.status_code == 200
        assert explicit.json()["params"] == no_body.json()["params"]

        for payload in (
            {"confidence_level": 1.5},
            {"confidence_level": 0},
            {"alpha": 0},
            {"test": "anova"},
            {"alternative": "two.sided"},
        ):
            invalid = client.post(f"/api/tables/{table['id']}/analyses/one-sample", json=payload)
            assert invalid.status_code == 422, payload

        edited_before = no_body.json()["columns"][0]
        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 0, "col": 0, "value": "10"}]},
        )
        assert edited.status_code == 200
        recomputed = client.post(f"/api/tables/{table['id']}/analyses/one-sample").json()[
            "columns"
        ][0]
        assert recomputed["mean"] != edited_before["mean"]
        assert recomputed["mean"] == 4.75
        assert recomputed["t_test"]["statistic"] != edited_before["t_test"]["statistic"]


def test_one_sample_endpoint_rejects_non_column_tables_and_checks_owner(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        xy = client.post(
            f"/api/projects/{project_id}/tables", json={"name": "XY", "kind": "xy"}
        ).json()
        response = client.post(f"/api/tables/{xy['id']}/analyses/one-sample")
        assert response.status_code == 422
        assert "Column tables" in response.json()["detail"]

        grouped = client.post(
            f"/api/projects/{project_id}/tables", json={"name": "Grouped", "kind": "grouped"}
        ).json()
        assert client.post(f"/api/tables/{grouped['id']}/analyses/one-sample").status_code == 422

    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client, "Alice")
        table = _create_table(client, project_id, rows=[["1"], ["2"], ["3"]])
        assert client.post(f"/api/tables/{table['id']}/analyses/one-sample").status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        assert client.post(f"/api/tables/{table['id']}/analyses/one-sample").status_code == 404
        assert client.post("/api/tables/999/analyses/one-sample").status_code == 404


def test_rout_endpoint_returns_flags_details_and_summary(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            name="ROUT data",
            rows=[
                ["48", "48"],
                ["52", "52"],
                ["49", "49"],
                ["51", "51"],
                ["50", "50"],
                ["53", "53"],
                ["47", "47"],
                ["80", "51"],
            ],
            columns=[
                {"title": "Package", "role": "value", "group": None},
                {"title": "Package 2", "role": "value", "group": None},
            ],
        )
        response = client.post(f"/api/tables/{table['id']}/analyses/rout", json={"q": 0.01})
        assert response.status_code == 200
        result = response.json()
        assert result["table_id"] == table["id"]
        assert result["table_name"] == "ROUT data"
        assert result["kind"] == "column"
        assert result["params"] == {"q": 0.01}
        assert [column["title"] for column in result["columns"]] == ["Package", "Package 2"]
        packaged = result["columns"][0]
        assert packaged["available"] is True
        assert packaged["q"] == 0.01
        assert packaged["outlier_count"] == 1
        assert packaged["trimmed_n"] == 7
        assert len(packaged["points"]) == 8
        flagged = [point for point in packaged["points"] if point["is_outlier"]]
        assert len(flagged) == 1
        assert flagged[0]["row_index"] == 7
        assert flagged[0]["value"] == 80
        assert flagged[0]["tested"] is True
        assert 0.0 <= flagged[0]["p_value"] <= 1.0
        assert packaged["trimmed_mean"] == 50
        assert packaged["trimmed_sd"] is not None
        assert packaged["trimmed_sem"] is not None
        second = result["columns"][1]
        assert second["outlier_count"] == 0
        assert second["trimmed_n"] == 8
        assert "1 outlier(s) flagged" in result["summary"]
        assert "Package" in result["summary"]
        names = [check["name"] for check in result["checks"]]
        assert names == [
            "Numeric data",
            "At least 3 numeric values",
            "Variable data",
            "At least 4 numeric values (3 degrees of freedom)",
            "Gaussian scatter apart from outliers",
        ]


def test_rout_endpoint_defaults_invalid_and_revision(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            rows=[
                ["48"],
                ["52"],
                ["49"],
                ["51"],
                ["50"],
                ["53"],
                ["47"],
                ["80"],
            ],
        )

        no_body = client.post(f"/api/tables/{table['id']}/analyses/rout")
        assert no_body.status_code == 200
        assert no_body.json()["params"] == {"q": 0.01}
        assert no_body.json()["columns"][0]["outlier_count"] == 1

        explicit = client.post(f"/api/tables/{table['id']}/analyses/rout", json={"q": 0.01})
        assert explicit.status_code == 200
        assert explicit.json()["params"] == no_body.json()["params"]

        for q in (0, 1, -0.1, 1.5):
            invalid = client.post(f"/api/tables/{table['id']}/analyses/rout", json={"q": q})
            assert invalid.status_code == 422

        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 7, "col": 0, "value": "50"}]},
        )
        assert edited.status_code == 200
        recomputed = client.post(f"/api/tables/{table['id']}/analyses/rout").json()
        assert recomputed["columns"][0]["outlier_count"] == 0


def test_rout_endpoint_rejects_non_column_tables_and_checks_owner(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        xy = client.post(
            f"/api/projects/{project_id}/tables", json={"name": "XY", "kind": "xy"}
        ).json()
        response = client.post(f"/api/tables/{xy['id']}/analyses/rout")
        assert response.status_code == 422
        assert "Column tables" in response.json()["detail"]

    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client, "Alice")
        table = _create_table(client, project_id, rows=[["1"], ["2"], ["3"], ["100"]])
        assert client.post(f"/api/tables/{table['id']}/analyses/rout").status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        assert client.post(f"/api/tables/{table['id']}/analyses/rout").status_code == 404
        assert client.post("/api/tables/999/analyses/rout").status_code == 404
