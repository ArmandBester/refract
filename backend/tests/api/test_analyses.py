from __future__ import annotations

import pytest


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


def test_two_group_endpoint_defaults_grouped_and_paired(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            name="Two groups",
            rows=[
                ["1.2", "5.1"],
                ["2.4", "6.3"],
                ["1.8", "5.9"],
                ["3.1", "7.2"],
                ["2.2", "6.0"],
            ],
            columns=[
                {"title": "Control", "role": "value", "group": None},
                {"title": "Treated", "role": "value", "group": None},
            ],
        )

        no_body = client.post(f"/api/tables/{table['id']}/analyses/two-group")
        assert no_body.status_code == 200
        default_result = no_body.json()
        assert default_result["params"] == {
            "test": "student_t",
            "group_a": 0,
            "group_b": 1,
            "alternative": "two-sided",
            "confidence_level": 0.95,
            "alpha": 0.05,
            "continuity_correction": True,
        }
        assert default_result["groups"] == [
            {"group_index": 0, "title": "Control", "column_indices": [0]},
            {"group_index": 1, "title": "Treated", "column_indices": [1]},
        ]
        assert default_result["group_a"]["n"] == 5
        assert default_result["group_b"]["n"] == 5
        assert default_result["paired"] is None
        assert default_result["test"]["available"] is True
        assert default_result["test"]["df"] == 8.0
        assert default_result["checks"]
        assert "Student two-sample t test" in default_result["summary"]

        explicit = client.post(
            f"/api/tables/{table['id']}/analyses/two-group",
            json={
                "test": "welch_t",
                "group_a": 1,
                "group_b": 0,
                "alternative": "less",
                "confidence_level": 0.9,
                "alpha": 0.01,
                "continuity_correction": False,
            },
        )
        assert explicit.status_code == 200
        explicit_result = explicit.json()
        assert explicit_result["params"]["test"] == "welch_t"
        assert explicit_result["group_a"]["title"] == "Treated"
        assert explicit_result["group_b"]["title"] == "Control"
        assert explicit_result["test"]["method"] is None

        for payload in (
            {"test": "unknown"},
            {"group_a": 1, "group_b": 1},
            {"confidence_level": 1.0},
            {"alpha": 0.0},
            {"group_a": -1},
        ):
            invalid = client.post(f"/api/tables/{table['id']}/analyses/two-group", json=payload)
            assert invalid.status_code == 422

        out_of_range = client.post(
            f"/api/tables/{table['id']}/analyses/two-group", json={"group_b": 4}
        )
        assert out_of_range.status_code == 422
        assert "out of range" in out_of_range.json()["detail"]

        grouped = client.post(
            f"/api/projects/{project_id}/tables",
            json={
                "name": "Grouped pairs",
                "kind": "grouped",
                "columns": [
                    {"title": "Replicate 1", "role": "value", "group": "Control"},
                    {"title": "Replicate 2", "role": "value", "group": "Control"},
                    {"title": "Treated", "role": "value", "group": "Treated"},
                ],
            },
        )
        assert grouped.status_code == 201
        grouped_id = grouped.json()["id"]
        assert (
            client.patch(
                f"/api/tables/{grouped_id}",
                json={
                    "rows": [
                        ["1", "2", "4"],
                        ["3", "4", "7"],
                        ["5", "6", "9"],
                    ]
                },
            ).status_code
            == 200
        )
        pooled = client.post(
            f"/api/tables/{grouped_id}/analyses/two-group",
            json={"test": "mann_whitney"},
        )
        assert pooled.status_code == 200
        pooled_result = pooled.json()
        assert pooled_result["kind"] == "grouped"
        assert pooled_result["groups"][0]["column_indices"] == [0, 1]
        assert pooled_result["group_a"]["n"] == 6
        assert pooled_result["group_b"]["n"] == 3

        rejected = client.post(
            f"/api/tables/{grouped_id}/analyses/two-group",
            json={"test": "paired_t", "group_a": 0, "group_b": 1},
        )
        assert rejected.status_code == 422
        assert "single column" in rejected.json()["detail"]

        paired_table = client.post(
            f"/api/projects/{project_id}/tables",
            json={
                "name": "Grouped paired",
                "kind": "grouped",
                "columns": [
                    {"title": "Left", "role": "value", "group": "Pair A"},
                    {"title": "Right", "role": "value", "group": "Pair B"},
                ],
            },
        ).json()
        client.patch(
            f"/api/tables/{paired_table['id']}",
            json={"rows": [["1", "4"], ["2", "5"], ["3", "9"]]},
        )
        paired = client.post(
            f"/api/tables/{paired_table['id']}/analyses/two-group",
            json={"test": "paired_t"},
        )
        assert paired.status_code == 200
        paired_result = paired.json()
        assert paired_result["paired"]["pairs_used"] == 3
        assert paired_result["paired"]["excluded_rows"] == 0
        assert paired_result["test"]["available"] is True


def test_two_group_endpoint_rejects_wrong_kind_recomputes_and_owner_scoping(
    app_factory,
) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        xy = client.post(
            f"/api/projects/{project_id}/tables", json={"name": "XY", "kind": "xy"}
        ).json()
        response = client.post(f"/api/tables/{xy['id']}/analyses/two-group")
        assert response.status_code == 422
        assert "Column and Grouped" in response.json()["detail"]

        table = _create_table(
            client,
            project_id,
            rows=[["1", "2"], ["2", "4"], ["3", "5"], ["4", "8"]],
            columns=[
                {"title": "A", "role": "value", "group": None},
                {"title": "B", "role": "value", "group": None},
            ],
        )
        first = client.post(f"/api/tables/{table['id']}/analyses/two-group").json()
        assert first["test"]["estimate"] == pytest.approx(-2.25)
        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={
                "updates": [
                    {"row": 0, "col": 1, "value": "10"},
                    {"row": 1, "col": 1, "value": "10"},
                    {"row": 2, "col": 1, "value": "10"},
                    {"row": 3, "col": 1, "value": "10"},
                ]
            },
        )
        assert edited.status_code == 200
        second = client.post(f"/api/tables/{table['id']}/analyses/two-group").json()
        assert second["test"]["estimate"] == pytest.approx(-7.5)

    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client, "Alice")
        table = _create_table(
            client,
            project_id,
            rows=[["1", "2"], ["3", "4"], ["5", "7"]],
            columns=[
                {"title": "A", "role": "value", "group": None},
                {"title": "B", "role": "value", "group": None},
            ],
        )
        assert client.post(f"/api/tables/{table['id']}/analyses/two-group").status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        assert client.post(f"/api/tables/{table['id']}/analyses/two-group").status_code == 404
        assert client.post("/api/tables/9999/analyses/two-group").status_code == 404


def test_multiple_t_endpoint_defaults_grouped_validation_and_recompute(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            name="Many groups",
            rows=[
                ["1.0", "5.0", "9.0"],
                ["2.0", "6.0", "10.0"],
                ["3.0", "7.0", "11.0"],
                ["4.0", "8.0", "12.0"],
            ],
            columns=[
                {"title": "Low", "role": "value", "group": None},
                {"title": "Mid", "role": "value", "group": None},
                {"title": "High", "role": "value", "group": None},
            ],
        )

        no_body = client.post(f"/api/tables/{table['id']}/analyses/multiple-t-tests")
        assert no_body.status_code == 200
        default_result = no_body.json()
        assert default_result["params"] == {
            "test": "student_t",
            "comparison_mode": "all_pairs",
            "control_group": 0,
            "alternative": "two-sided",
            "confidence_level": 0.95,
            "alpha": 0.05,
            "adjustment": "benjamini_hochberg",
        }
        assert default_result["groups"] == [
            {"group_index": 0, "title": "Low", "column_indices": [0]},
            {"group_index": 1, "title": "Mid", "column_indices": [1]},
            {"group_index": 2, "title": "High", "column_indices": [2]},
        ]
        assert len(default_result["comparisons"]) == 3
        assert default_result["adjustment"] == {
            "method": "benjamini_hochberg",
            "total_comparisons": 3,
            "family_size": 3,
            "raw_rejections": 3,
            "adjusted_rejections": 3,
        }
        assert default_result["checks"]
        assert "Student two-sample t test" in default_result["summary"]

        explicit = client.post(
            f"/api/tables/{table['id']}/analyses/multiple-t-tests",
            json={
                "test": "welch_t",
                "comparison_mode": "vs_control",
                "control_group": 1,
                "alternative": "greater",
                "confidence_level": 0.9,
                "alpha": 0.01,
                "adjustment": "benjamini_krieger_yekutieli",
            },
        )
        assert explicit.status_code == 200
        explicit_result = explicit.json()
        assert explicit_result["params"]["test"] == "welch_t"
        assert explicit_result["params"]["control_group"] == 1
        assert [
            (c["group_a_title"], c["group_b_title"]) for c in explicit_result["comparisons"]
        ] == [
            ("Low", "Mid"),
            ("High", "Mid"),
        ]
        assert all(c["ci_upper"] is None for c in explicit_result["comparisons"])

        for payload in (
            {"test": "paired_t"},
            {"comparison_mode": "nope"},
            {"adjustment": "holm"},
            {"confidence_level": 1.0},
            {"alpha": 0.0},
            {"control_group": -1},
        ):
            invalid = client.post(
                f"/api/tables/{table['id']}/analyses/multiple-t-tests", json=payload
            )
            assert invalid.status_code == 422, payload

        for mode in ("vs_control", "all_pairs"):
            out_of_range = client.post(
                f"/api/tables/{table['id']}/analyses/multiple-t-tests",
                json={"comparison_mode": mode, "control_group": 9},
            )
            assert out_of_range.status_code == 422
            assert "out of range" in out_of_range.json()["detail"]

        grouped = _create_table(
            client,
            project_id,
            name="Grouped",
            kind="grouped",
            rows=[["1", "2", "10"], ["3", "4", "11"], ["5", "6", "12"]],
            columns=[
                {"title": "A1", "role": "value", "group": "Set A"},
                {"title": "A2", "role": "value", "group": "Set A"},
                {"title": "B1", "role": "value", "group": "Set B"},
            ],
        )
        pooled = client.post(
            f"/api/tables/{grouped['id']}/analyses/multiple-t-tests",
            json={"adjustment": "bonferroni"},
        )
        assert pooled.status_code == 200
        pooled_result = pooled.json()
        assert pooled_result["kind"] == "grouped"
        assert pooled_result["groups"][0]["column_indices"] == [0, 1]
        assert [g["n"] for g in pooled_result["group_summaries"]] == [6, 3]
        assert pooled_result["comparisons"][0]["group_a_title"] == "Set A"

        first_estimate = default_result["comparisons"][0]["estimate"]
        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={
                "updates": [
                    {"row": 0, "col": 1, "value": "50"},
                    {"row": 1, "col": 1, "value": "51"},
                    {"row": 2, "col": 1, "value": "52"},
                    {"row": 3, "col": 1, "value": "53"},
                ]
            },
        )
        assert edited.status_code == 200
        second = client.post(f"/api/tables/{table['id']}/analyses/multiple-t-tests").json()
        assert second["comparisons"][0]["estimate"] != pytest.approx(first_estimate)

        xy = client.post(
            f"/api/projects/{project_id}/tables", json={"name": "XY", "kind": "xy"}
        ).json()
        wrong_kind = client.post(f"/api/tables/{xy['id']}/analyses/multiple-t-tests")
        assert wrong_kind.status_code == 422
        assert "Column and Grouped" in wrong_kind.json()["detail"]


def test_multiple_t_endpoint_owner_scoping(app_factory) -> None:
    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client, "Alice")
        table = _create_table(
            client,
            project_id,
            rows=[["1", "2", "3"], ["2", "3", "4"], ["4", "5", "6"]],
            columns=[
                {"title": "A", "role": "value", "group": None},
                {"title": "B", "role": "value", "group": None},
                {"title": "C", "role": "value", "group": None},
            ],
        )
        allowed = client.post(f"/api/tables/{table['id']}/analyses/multiple-t-tests")
        assert allowed.status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        denied = client.post(f"/api/tables/{table['id']}/analyses/multiple-t-tests")
        assert denied.status_code == 404
        assert client.post("/api/tables/9999/analyses/multiple-t-tests").status_code == 404


def test_one_way_anova_endpoint_defaults_grouped_validation_and_recompute(
    app_factory,
) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            name="ANOVA groups",
            rows=[
                ["1", "5", "9"],
                ["2", "6", "10"],
                ["3", "7", "11"],
                ["4", "8", "12"],
            ],
            columns=[
                {"title": "Low", "role": "value", "group": None},
                {"title": "Mid", "role": "value", "group": None},
                {"title": "High", "role": "value", "group": None},
            ],
        )

        no_body = client.post(f"/api/tables/{table['id']}/analyses/one-way-anova")
        assert no_body.status_code == 200
        default_result = no_body.json()
        assert default_result["params"] == {"test": "ordinary", "alpha": 0.05}
        assert default_result["groups"] == [
            {"group_index": 0, "title": "Low", "column_indices": [0]},
            {"group_index": 1, "title": "Mid", "column_indices": [1]},
            {"group_index": 2, "title": "High", "column_indices": [2]},
        ]
        assert [group["n"] for group in default_result["group_summaries"]] == [4, 4, 4]
        omnibus = default_result["omnibus"]
        assert omnibus["available"] is True
        assert omnibus["method"] == "ordinary"
        assert omnibus["df1"] == 2.0
        assert omnibus["df2"] == 9.0
        assert omnibus["ss_between"] == pytest.approx(128.0)
        assert omnibus["ss_within"] == pytest.approx(15.0)
        assert omnibus["ss_total"] == pytest.approx(143.0)
        assert omnibus["statistic"] == pytest.approx(38.4)
        assert omnibus["eta_squared"] == pytest.approx(128.0 / 143.0)
        assert omnibus["omega_squared"] is not None
        assert default_result["homogeneity"]["available"] is True
        assert default_result["checks"]
        assert "Ordinary one-way ANOVA" in default_result["summary"]

        explicit = client.post(
            f"/api/tables/{table['id']}/analyses/one-way-anova",
            json={"test": "welch", "alpha": 0.01},
        )
        assert explicit.status_code == 200
        explicit_result = explicit.json()
        assert explicit_result["params"] == {"test": "welch", "alpha": 0.01}
        welch = explicit_result["omnibus"]
        assert welch["available"] is True
        assert welch["method"] == "welch"
        assert welch["ss_between"] is None
        assert welch["omega_squared"] is None
        assert welch["note"] and "Omega squared" in welch["note"]
        assert welch["eta_squared"] == pytest.approx(128.0 / 143.0)
        assert "Welch one-way ANOVA" in explicit_result["summary"]

        for payload in (
            {"test": "brown_forsythe"},
            {"alpha": 0.0},
            {"alpha": 1.0},
        ):
            invalid = client.post(f"/api/tables/{table['id']}/analyses/one-way-anova", json=payload)
            assert invalid.status_code == 422, payload

        grouped = _create_table(
            client,
            project_id,
            name="Grouped ANOVA",
            kind="grouped",
            rows=[["1", "2", "10"], ["3", "4", "11"], ["5", "6", "12"]],
            columns=[
                {"title": "A1", "role": "value", "group": "Set A"},
                {"title": "A2", "role": "value", "group": "Set A"},
                {"title": "B1", "role": "value", "group": "Set B"},
            ],
        )
        pooled = client.post(
            f"/api/tables/{grouped['id']}/analyses/one-way-anova",
            json={"test": "welch"},
        )
        assert pooled.status_code == 200
        pooled_result = pooled.json()
        assert pooled_result["kind"] == "grouped"
        assert pooled_result["groups"][0]["column_indices"] == [0, 1]
        assert [group["n"] for group in pooled_result["group_summaries"]] == [6, 3]

        single = _create_table(
            client,
            project_id,
            name="Single column",
            rows=[["1"], ["2"], ["3"]],
        )
        too_few = client.post(f"/api/tables/{single['id']}/analyses/one-way-anova")
        assert too_few.status_code == 422
        assert "At least two groups" in too_few.json()["detail"]

        first_statistic = default_result["omnibus"]["statistic"]
        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={
                "updates": [
                    {"row": 0, "col": 1, "value": "50"},
                    {"row": 1, "col": 1, "value": "51"},
                    {"row": 2, "col": 1, "value": "52"},
                    {"row": 3, "col": 1, "value": "53"},
                ]
            },
        )
        assert edited.status_code == 200
        second = client.post(f"/api/tables/{table['id']}/analyses/one-way-anova").json()
        assert second["omnibus"]["statistic"] != pytest.approx(first_statistic)

        xy = client.post(
            f"/api/projects/{project_id}/tables", json={"name": "XY", "kind": "xy"}
        ).json()
        wrong_kind = client.post(f"/api/tables/{xy['id']}/analyses/one-way-anova")
        assert wrong_kind.status_code == 422
        assert "Column and Grouped" in wrong_kind.json()["detail"]


def test_one_way_anova_endpoint_owner_scoping(app_factory) -> None:
    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client, "Alice")
        table = _create_table(
            client,
            project_id,
            rows=[["1", "2", "3"], ["2", "3", "4"], ["4", "5", "6"]],
            columns=[
                {"title": "A", "role": "value", "group": None},
                {"title": "B", "role": "value", "group": None},
                {"title": "C", "role": "value", "group": None},
            ],
        )
        allowed = client.post(f"/api/tables/{table['id']}/analyses/one-way-anova")
        assert allowed.status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        denied = client.post(f"/api/tables/{table['id']}/analyses/one-way-anova")
        assert denied.status_code == 404
        assert client.post("/api/tables/9999/analyses/one-way-anova").status_code == 404


def test_kruskal_wallis_endpoint_defaults_grouped_validation_and_recompute(
    app_factory,
) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            name="Kruskal groups",
            rows=[
                ["1", "5", "9"],
                ["2", "6", "10"],
                ["3", "7", "11"],
                ["4", "8", "12"],
            ],
            columns=[
                {"title": "Low", "role": "value", "group": None},
                {"title": "Mid", "role": "value", "group": None},
                {"title": "High", "role": "value", "group": None},
            ],
        )

        no_body = client.post(f"/api/tables/{table['id']}/analyses/kruskal-wallis")
        assert no_body.status_code == 200
        default_result = no_body.json()
        assert default_result["table_id"] == table["id"]
        assert default_result["table_name"] == "Kruskal groups"
        assert default_result["kind"] == "column"
        assert default_result["params"] == {"alpha": 0.05}
        assert default_result["groups"] == [
            {"group_index": 0, "title": "Low", "column_indices": [0]},
            {"group_index": 1, "title": "Mid", "column_indices": [1]},
            {"group_index": 2, "title": "High", "column_indices": [2]},
        ]
        assert [group["n"] for group in default_result["group_summaries"]] == [4, 4, 4]
        first = default_result["group_summaries"][0]
        assert first["median"] == pytest.approx(2.5)
        assert first["q1"] == pytest.approx(1.75)
        assert first["q3"] == pytest.approx(3.25)
        assert first["iqr"] == pytest.approx(1.5)
        assert first["rank_sum"] == pytest.approx(10.0)
        assert first["mean_rank"] == pytest.approx(2.5)
        omnibus = default_result["omnibus"]
        assert omnibus["available"] is True
        assert omnibus["statistic"] == pytest.approx(128.0 / 13.0)
        assert omnibus["df"] == 2
        assert omnibus["total_n"] == 12
        assert omnibus["num_groups"] == 3
        assert omnibus["ties_present"] is False
        assert omnibus["tie_correction"] == pytest.approx(1.0)
        assert omnibus["epsilon_squared"] == pytest.approx(128.0 / (13.0 * 11.0))
        assert 0.0 <= omnibus["p_value"] <= 1.0
        assert default_result["checks"]
        assert "Kruskal-Wallis" in default_result["summary"]
        assert "epsilon squared" in default_result["summary"]

        explicit = client.post(
            f"/api/tables/{table['id']}/analyses/kruskal-wallis",
            json={"alpha": 0.001},
        )
        assert explicit.status_code == 200
        explicit_result = explicit.json()
        assert explicit_result["params"] == {"alpha": 0.001}
        assert explicit_result["omnibus"]["statistic"] == pytest.approx(omnibus["statistic"])
        assert "do not reject" in explicit_result["summary"]

        for payload in (
            {"alpha": 0.0},
            {"alpha": 1.0},
            {"alpha": -0.1},
        ):
            invalid = client.post(
                f"/api/tables/{table['id']}/analyses/kruskal-wallis", json=payload
            )
            assert invalid.status_code == 422, payload

        grouped = _create_table(
            client,
            project_id,
            name="Grouped Kruskal",
            kind="grouped",
            rows=[["1", "2", "10"], ["3", "4", "11"], ["5", "6", "12"]],
            columns=[
                {"title": "A1", "role": "value", "group": "Set A"},
                {"title": "A2", "role": "value", "group": "Set A"},
                {"title": "B1", "role": "value", "group": "Set B"},
            ],
        )
        pooled = client.post(f"/api/tables/{grouped['id']}/analyses/kruskal-wallis")
        assert pooled.status_code == 200
        pooled_result = pooled.json()
        assert pooled_result["kind"] == "grouped"
        assert pooled_result["groups"][0]["column_indices"] == [0, 1]
        assert [group["n"] for group in pooled_result["group_summaries"]] == [6, 3]
        assert pooled_result["omnibus"]["statistic"] == pytest.approx(5.4)

        single = _create_table(
            client,
            project_id,
            name="Single column",
            rows=[["1"], ["2"], ["3"]],
        )
        too_few = client.post(f"/api/tables/{single['id']}/analyses/kruskal-wallis")
        assert too_few.status_code == 422
        assert "At least two groups" in too_few.json()["detail"]

        first_statistic = default_result["omnibus"]["statistic"]
        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 0, "col": 1, "value": "0"}]},
        )
        assert edited.status_code == 200
        second = client.post(f"/api/tables/{table['id']}/analyses/kruskal-wallis").json()
        assert second["omnibus"]["statistic"] != pytest.approx(first_statistic)

        xy = client.post(
            f"/api/projects/{project_id}/tables", json={"name": "XY", "kind": "xy"}
        ).json()
        wrong_kind = client.post(f"/api/tables/{xy['id']}/analyses/kruskal-wallis")
        assert wrong_kind.status_code == 422
        assert "Column and Grouped" in wrong_kind.json()["detail"]


def test_kruskal_wallis_endpoint_owner_scoping(app_factory) -> None:
    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client, "Alice")
        table = _create_table(
            client,
            project_id,
            rows=[["1", "2", "3"], ["2", "3", "4"], ["4", "5", "6"]],
            columns=[
                {"title": "A", "role": "value", "group": None},
                {"title": "B", "role": "value", "group": None},
                {"title": "C", "role": "value", "group": None},
            ],
        )
        allowed = client.post(f"/api/tables/{table['id']}/analyses/kruskal-wallis")
        assert allowed.status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        denied = client.post(f"/api/tables/{table['id']}/analyses/kruskal-wallis")
        assert denied.status_code == 404
        assert client.post("/api/tables/9999/analyses/kruskal-wallis").status_code == 404
