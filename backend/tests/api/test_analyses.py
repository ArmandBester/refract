from __future__ import annotations

from statistics import NormalDist

import pytest


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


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

        brown = client.post(
            f"/api/tables/{table['id']}/analyses/one-way-anova",
            json={"test": "brown_forsythe", "alpha": 0.05},
        )
        assert brown.status_code == 200
        brown_result = brown.json()
        assert brown_result["params"] == {"test": "brown_forsythe", "alpha": 0.05}
        assert brown_result["omnibus"]["method"] == "brown_forsythe"
        assert "Brown-Forsythe" in brown_result["summary"]

        for payload in (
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


def test_friedman_endpoint_defaults_grouped_validation_and_recompute(
    app_factory,
) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            name="Friedman groups",
            kind="grouped",
            rows=[
                ["1", "5", "9"],
                ["2", "6", "10"],
                ["3", "7", "11"],
                ["4", "8", "12"],
            ],
            columns=[
                {"title": "Low", "role": "value", "group": "Block A"},
                {"title": "Mid", "role": "value", "group": "Block B"},
                {"title": "High", "role": "value", "group": "Block C"},
            ],
        )

        no_body = client.post(f"/api/tables/{table['id']}/analyses/friedman")
        assert no_body.status_code == 200
        default_result = no_body.json()
        assert default_result["table_id"] == table["id"]
        assert default_result["table_name"] == "Friedman groups"
        assert default_result["kind"] == "grouped"
        assert default_result["params"] == {"alpha": 0.05}
        assert default_result["groups"] == [
            {"group_index": 0, "title": "Block A", "column_index": 0},
            {"group_index": 1, "title": "Block B", "column_index": 1},
            {"group_index": 2, "title": "Block C", "column_index": 2},
        ]
        assert default_result["blocks"]["blocks_used"] == 4
        assert default_result["omnibus"]["available"] is True
        assert default_result["omnibus"]["num_groups"] == 3
        assert default_result["omnibus"]["total_blocks"] == 4
        assert 0.0 <= default_result["omnibus"]["p_value"] <= 1.0
        assert default_result["checks"]
        assert "Friedman test" in default_result["summary"]
        assert "Kendall's W" in default_result["summary"]

        explicit = client.post(
            f"/api/tables/{table['id']}/analyses/friedman",
            json={"alpha": 0.001},
        )
        assert explicit.status_code == 200
        explicit_result = explicit.json()
        assert explicit_result["params"] == {"alpha": 0.001}
        assert explicit_result["omnibus"]["statistic"] == pytest.approx(
            default_result["omnibus"]["statistic"]
        )
        assert (
            "do not reject" in explicit_result["summary"] or "reject" in explicit_result["summary"]
        )

        for payload in ({"alpha": 0.0}, {"alpha": 1.0}, {"alpha": -0.1}):
            invalid = client.post(f"/api/tables/{table['id']}/analyses/friedman", json=payload)
            assert invalid.status_code == 422, payload

        pooled = _create_table(
            client,
            project_id,
            name="Pooled Friedman",
            kind="grouped",
            rows=[["1", "2", "10"], ["3", "4", "11"], ["5", "6", "12"]],
            columns=[
                {"title": "A1", "role": "value", "group": "Set A"},
                {"title": "A2", "role": "value", "group": "Set A"},
                {"title": "B1", "role": "value", "group": "Set B"},
            ],
        )
        pooled_response = client.post(f"/api/tables/{pooled['id']}/analyses/friedman")
        assert pooled_response.status_code == 422
        assert "one column" in pooled_response.json()["detail"]

        single = _create_table(
            client,
            project_id,
            name="Single column",
            rows=[["1"], ["2"], ["3"]],
        )
        too_few = client.post(f"/api/tables/{single['id']}/analyses/friedman")
        assert too_few.status_code == 422
        assert "Grouped tables only" in too_few.json()["detail"]

        first_statistic = default_result["omnibus"]["statistic"]
        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 0, "col": 1, "value": "0"}]},
        )
        assert edited.status_code == 200
        second = client.post(f"/api/tables/{table['id']}/analyses/friedman").json()
        assert second["omnibus"]["statistic"] != pytest.approx(first_statistic)

        xy = client.post(
            f"/api/projects/{project_id}/tables", json={"name": "XY", "kind": "xy"}
        ).json()
        wrong_kind = client.post(f"/api/tables/{xy['id']}/analyses/friedman")
        assert wrong_kind.status_code == 422
        assert "Grouped tables only" in wrong_kind.json()["detail"]


def test_friedman_endpoint_owner_scoping(app_factory) -> None:
    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client, "Alice")
        table = _create_table(
            client,
            project_id,
            kind="grouped",
            rows=[["1", "2", "3"], ["2", "3", "4"], ["4", "5", "6"]],
            columns=[
                {"title": "A", "role": "value", "group": "G1"},
                {"title": "B", "role": "value", "group": "G2"},
                {"title": "C", "role": "value", "group": "G3"},
            ],
        )
        allowed = client.post(f"/api/tables/{table['id']}/analyses/friedman")
        assert allowed.status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        denied = client.post(f"/api/tables/{table['id']}/analyses/friedman")
        assert denied.status_code == 404
        assert client.post("/api/tables/9999/analyses/friedman").status_code == 404


def test_repeated_measures_anova_endpoint_defaults_grouped_validation_and_recompute(
    app_factory,
) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            name="Repeated measures",
            kind="grouped",
            rows=[
                ["1", "2", "4"],
                ["2", "4", "5"],
                ["3", "5", "8"],
                ["4", "8", "9"],
            ],
            columns=[
                {"title": "Low", "role": "value", "group": "Condition A"},
                {"title": "Mid", "role": "value", "group": "Condition B"},
                {"title": "High", "role": "value", "group": "Condition C"},
            ],
        )

        no_body = client.post(f"/api/tables/{table['id']}/analyses/repeated-measures-anova")
        assert no_body.status_code == 200
        default_result = no_body.json()
        assert default_result["table_id"] == table["id"]
        assert default_result["table_name"] == "Repeated measures"
        assert default_result["kind"] == "grouped"
        assert default_result["params"] == {"alpha": 0.05}
        assert default_result["groups"] == [
            {"group_index": 0, "title": "Condition A", "column_index": 0},
            {"group_index": 1, "title": "Condition B", "column_index": 1},
            {"group_index": 2, "title": "Condition C", "column_index": 2},
        ]
        assert default_result["rows"]["subjects_used"] == 4
        assert default_result["omnibus"]["available"] is True
        assert default_result["omnibus"]["df1"] == 2
        assert default_result["omnibus"]["df2"] == 6
        assert default_result["omnibus"]["num_groups"] == 3
        assert default_result["omnibus"]["subjects"] == 4
        assert 0.0 <= default_result["omnibus"]["p_value"] <= 1.0
        assert default_result["sphericity"]["available"] is True
        assert default_result["sphericity"]["mauchly_available"] is True
        assert [effect["source"] for effect in default_result["effects"]] == [
            "Conditions",
            "Subjects",
            "Error (Subjects x Conditions)",
            "Total",
        ]
        assert default_result["checks"]
        assert "repeated-measures ANOVA" in default_result["summary"]
        assert "partial eta squared" in default_result["summary"]

        explicit = client.post(
            f"/api/tables/{table['id']}/analyses/repeated-measures-anova",
            json={"alpha": 0.001},
        )
        assert explicit.status_code == 200
        explicit_result = explicit.json()
        assert explicit_result["params"] == {"alpha": 0.001}
        assert explicit_result["omnibus"]["statistic"] == pytest.approx(
            default_result["omnibus"]["statistic"]
        )
        assert (
            "do not reject" in explicit_result["summary"] or "reject" in explicit_result["summary"]
        )

        for payload in ({"alpha": 0.0}, {"alpha": 1.0}, {"alpha": -0.1}):
            invalid = client.post(
                f"/api/tables/{table['id']}/analyses/repeated-measures-anova",
                json=payload,
            )
            assert invalid.status_code == 422, payload

        pooled = _create_table(
            client,
            project_id,
            name="Pooled repeated measures",
            kind="grouped",
            rows=[["1", "2", "10"], ["3", "4", "11"], ["5", "6", "12"], ["7", "8", "13"]],
            columns=[
                {"title": "A1", "role": "value", "group": "Set A"},
                {"title": "A2", "role": "value", "group": "Set A"},
                {"title": "B1", "role": "value", "group": "Set B"},
            ],
        )
        pooled_response = client.post(
            f"/api/tables/{pooled['id']}/analyses/repeated-measures-anova"
        )
        assert pooled_response.status_code == 422
        assert "one column" in pooled_response.json()["detail"]

        single = _create_table(
            client,
            project_id,
            name="Single column",
            rows=[["1"], ["2"], ["3"]],
        )
        wrong_kind = client.post(f"/api/tables/{single['id']}/analyses/repeated-measures-anova")
        assert wrong_kind.status_code == 422
        assert "Grouped tables only" in wrong_kind.json()["detail"]

        first_statistic = default_result["omnibus"]["statistic"]
        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 0, "col": 1, "value": "0"}]},
        )
        assert edited.status_code == 200
        second = client.post(f"/api/tables/{table['id']}/analyses/repeated-measures-anova").json()
        assert second["omnibus"]["statistic"] != pytest.approx(first_statistic)

        xy = client.post(
            f"/api/projects/{project_id}/tables", json={"name": "XY", "kind": "xy"}
        ).json()
        xy_response = client.post(f"/api/tables/{xy['id']}/analyses/repeated-measures-anova")
        assert xy_response.status_code == 422
        assert "Grouped tables only" in xy_response.json()["detail"]


def test_repeated_measures_anova_endpoint_owner_scoping(app_factory) -> None:
    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client, "Alice")
        table = _create_table(
            client,
            project_id,
            kind="grouped",
            rows=[["1", "2", "4"], ["2", "4", "5"], ["3", "5", "8"], ["4", "8", "9"]],
            columns=[
                {"title": "A", "role": "value", "group": "G1"},
                {"title": "B", "role": "value", "group": "G2"},
                {"title": "C", "role": "value", "group": "G3"},
            ],
        )
        allowed = client.post(f"/api/tables/{table['id']}/analyses/repeated-measures-anova")
        assert allowed.status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        denied = client.post(f"/api/tables/{table['id']}/analyses/repeated-measures-anova")
        assert denied.status_code == 404
        assert client.post("/api/tables/9999/analyses/repeated-measures-anova").status_code == 404


def test_repeated_measures_posthoc_endpoint_defaults_validation_and_recompute(
    app_factory,
) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            name="Repeated measures post-hoc",
            kind="grouped",
            rows=[
                ["1", "2", "4"],
                ["2", "4", "5"],
                ["3", "5", "8"],
                ["4", "8", "9"],
            ],
            columns=[
                {"title": "Low", "role": "value", "group": "Condition A"},
                {"title": "Mid", "role": "value", "group": "Condition B"},
                {"title": "High", "role": "value", "group": "Condition C"},
            ],
        )

        no_body = client.post(f"/api/tables/{table['id']}/analyses/repeated-measures-posthoc")
        assert no_body.status_code == 200
        default_result = no_body.json()
        assert default_result["table_id"] == table["id"]
        assert default_result["table_name"] == "Repeated measures post-hoc"
        assert default_result["kind"] == "grouped"
        assert default_result["params"] == {
            "alternative": "two-sided",
            "confidence_level": 0.95,
            "alpha": 0.05,
            "adjustment": "holm",
        }
        assert default_result["groups"] == [
            {"group_index": 0, "title": "Condition A", "column_index": 0},
            {"group_index": 1, "title": "Condition B", "column_index": 1},
            {"group_index": 2, "title": "Condition C", "column_index": 2},
        ]
        assert len(default_result["comparisons"]) == 3
        assert default_result["adjustment"]["method"] == "holm"
        assert default_result["adjustment"]["total_comparisons"] == 3
        assert default_result["adjustment"]["family_size"] == 3
        assert default_result["checks"]
        assert "Repeated-measures post-hoc" in default_result["summary"]

        explicit = client.post(
            f"/api/tables/{table['id']}/analyses/repeated-measures-posthoc",
            json={
                "alternative": "greater",
                "confidence_level": 0.9,
                "alpha": 0.01,
                "adjustment": "bonferroni",
            },
        )
        assert explicit.status_code == 200
        explicit_result = explicit.json()
        assert explicit_result["params"] == {
            "alternative": "greater",
            "confidence_level": 0.9,
            "alpha": 0.01,
            "adjustment": "bonferroni",
        }
        assert explicit_result["adjustment"]["method"] == "bonferroni"

        for payload in (
            {"confidence_level": 0.0},
            {"confidence_level": 1.0},
            {"alpha": 0.0},
            {"alpha": 1.0},
            {"adjustment": "nope"},
            {"alternative": "sideways"},
        ):
            invalid = client.post(
                f"/api/tables/{table['id']}/analyses/repeated-measures-posthoc",
                json=payload,
            )
            assert invalid.status_code == 422, payload

        pooled = _create_table(
            client,
            project_id,
            name="Pooled repeated measures",
            kind="grouped",
            rows=[["1", "2", "10"], ["3", "4", "11"], ["5", "6", "12"], ["7", "8", "13"]],
            columns=[
                {"title": "A1", "role": "value", "group": "Set A"},
                {"title": "A2", "role": "value", "group": "Set A"},
                {"title": "B1", "role": "value", "group": "Set B"},
            ],
        )
        pooled_response = client.post(
            f"/api/tables/{pooled['id']}/analyses/repeated-measures-posthoc"
        )
        assert pooled_response.status_code == 422
        assert "one column" in pooled_response.json()["detail"]

        single = _create_table(
            client,
            project_id,
            name="Single column",
            rows=[["1"], ["2"], ["3"]],
        )
        wrong_kind = client.post(f"/api/tables/{single['id']}/analyses/repeated-measures-posthoc")
        assert wrong_kind.status_code == 422
        assert "Grouped tables only" in wrong_kind.json()["detail"]

        first_adjusted = default_result["comparisons"][0]["p_adjusted"]
        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 0, "col": 1, "value": "0"}]},
        )
        assert edited.status_code == 200
        second = client.post(f"/api/tables/{table['id']}/analyses/repeated-measures-posthoc").json()
        assert second["comparisons"][0]["p_adjusted"] != pytest.approx(first_adjusted)

        xy = client.post(
            f"/api/projects/{project_id}/tables", json={"name": "XY", "kind": "xy"}
        ).json()
        xy_response = client.post(f"/api/tables/{xy['id']}/analyses/repeated-measures-posthoc")
        assert xy_response.status_code == 422
        assert "Grouped tables only" in xy_response.json()["detail"]


def test_repeated_measures_posthoc_endpoint_owner_scoping(app_factory) -> None:
    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client, "Alice")
        table = _create_table(
            client,
            project_id,
            kind="grouped",
            rows=[["1", "2", "4"], ["2", "4", "5"], ["3", "5", "8"], ["4", "8", "9"]],
            columns=[
                {"title": "A", "role": "value", "group": "G1"},
                {"title": "B", "role": "value", "group": "G2"},
                {"title": "C", "role": "value", "group": "G3"},
            ],
        )
        allowed = client.post(f"/api/tables/{table['id']}/analyses/repeated-measures-posthoc")
        assert allowed.status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        denied = client.post(f"/api/tables/{table['id']}/analyses/repeated-measures-posthoc")
        assert denied.status_code == 404
        assert client.post("/api/tables/9999/analyses/repeated-measures-posthoc").status_code == 404


def test_repeated_measures_two_way_anova_endpoint_defaults_validation_and_recompute(
    app_factory,
) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            name="Mixed repeated measures",
            kind="grouped",
            rows=[
                ["1", "3", "2", "5"],
                ["2", "5", "4", "7"],
                ["3", "6", "3", "8"],
                ["4", "8", "6", "9"],
                ["5", "7", "5", "10"],
            ],
            columns=[
                {"title": "B1", "role": "value", "group": "G1"},
                {"title": "B2", "role": "value", "group": "G1"},
                {"title": "B1", "role": "value", "group": "G2"},
                {"title": "B2", "role": "value", "group": "G2"},
            ],
        )

        no_body = client.post(f"/api/tables/{table['id']}/analyses/repeated-measures-two-way-anova")
        assert no_body.status_code == 200
        default_result = no_body.json()
        assert default_result["table_id"] == table["id"]
        assert default_result["table_name"] == "Mixed repeated measures"
        assert default_result["kind"] == "grouped"
        assert default_result["params"] == {"alpha": 0.05}
        assert default_result["factor_a_levels"] == ["G1", "G2"]
        assert default_result["factor_b_levels"] == ["B1", "B2"]
        assert default_result["groups"] == [
            {"factor_a_index": 0, "title": "G1", "column_indices": [0, 1]},
            {"factor_a_index": 1, "title": "G2", "column_indices": [2, 3]},
        ]
        assert default_result["rows"]["subjects_used"] == 10
        assert default_result["rows"]["excluded_rows"] == 0
        assert [effect["source"] for effect in default_result["effects"]] == [
            "Factor A (between subjects)",
            "Error (Subjects within A)",
            "Factor B (within subjects)",
            "A x B interaction",
            "Error (B x Subjects within A)",
            "Total",
        ]
        effects = {effect["source"]: effect for effect in default_result["effects"]}
        for source in (
            "Factor A (between subjects)",
            "Factor B (within subjects)",
            "A x B interaction",
        ):
            assert effects[source]["statistic"] is not None
            assert 0.0 <= effects[source]["p_value"] <= 1.0
        assert default_result["sphericity"]["available"] is True
        assert default_result["sphericity"]["mauchly_available"] is False
        assert default_result["sphericity"]["greenhouse_geisser"]["epsilon"] == 1.0
        assert default_result["checks"]
        assert "Repeated-measures two-way ANOVA" in default_result["summary"]

        explicit = client.post(
            f"/api/tables/{table['id']}/analyses/repeated-measures-two-way-anova",
            json={"alpha": 0.001},
        )
        assert explicit.status_code == 200
        explicit_result = explicit.json()
        assert explicit_result["params"] == {"alpha": 0.001}
        assert explicit_result["effects"][0]["statistic"] == pytest.approx(
            effects["Factor A (between subjects)"]["statistic"]
        )

        for payload in ({"alpha": 0.0}, {"alpha": 1.0}, {"alpha": -0.1}):
            invalid = client.post(
                f"/api/tables/{table['id']}/analyses/repeated-measures-two-way-anova",
                json=payload,
            )
            assert invalid.status_code == 422, payload

        mismatched = _create_table(
            client,
            project_id,
            name="Mismatched levels",
            kind="grouped",
            rows=[["1", "2", "3", "4"]],
            columns=[
                {"title": "B1", "role": "value", "group": "G1"},
                {"title": "B2", "role": "value", "group": "G1"},
                {"title": "B1", "role": "value", "group": "G2"},
                {"title": "B3", "role": "value", "group": "G2"},
            ],
        )
        mismatch_response = client.post(
            f"/api/tables/{mismatched['id']}/analyses/repeated-measures-two-way-anova"
        )
        assert mismatch_response.status_code == 422
        assert "same Factor B levels" in mismatch_response.json()["detail"]

        duplicate = _create_table(
            client,
            project_id,
            name="Duplicate level",
            kind="grouped",
            rows=[["1", "2", "3", "4", "5"]],
            columns=[
                {"title": "B1", "role": "value", "group": "G1"},
                {"title": "B1", "role": "value", "group": "G1"},
                {"title": "B2", "role": "value", "group": "G1"},
                {"title": "B1", "role": "value", "group": "G2"},
                {"title": "B2", "role": "value", "group": "G2"},
            ],
        )
        duplicate_response = client.post(
            f"/api/tables/{duplicate['id']}/analyses/repeated-measures-two-way-anova"
        )
        assert duplicate_response.status_code == 422
        assert "exactly one column per Factor B level" in duplicate_response.json()["detail"]

        first_statistic = effects["Factor A (between subjects)"]["statistic"]
        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 0, "col": 1, "value": "0"}]},
        )
        assert edited.status_code == 200
        second = client.post(
            f"/api/tables/{table['id']}/analyses/repeated-measures-two-way-anova"
        ).json()
        assert second["effects"][0]["statistic"] != pytest.approx(first_statistic)

        column = _create_table(
            client, project_id, name="Column", rows=[["1"], ["2"]], kind="column"
        )
        wrong_kind = client.post(
            f"/api/tables/{column['id']}/analyses/repeated-measures-two-way-anova"
        )
        assert wrong_kind.status_code == 422
        assert "Grouped tables only" in wrong_kind.json()["detail"]

        xy = client.post(
            f"/api/projects/{project_id}/tables", json={"name": "XY", "kind": "xy"}
        ).json()
        xy_response = client.post(
            f"/api/tables/{xy['id']}/analyses/repeated-measures-two-way-anova"
        )
        assert xy_response.status_code == 422
        assert "Grouped tables only" in xy_response.json()["detail"]


def test_repeated_measures_two_way_anova_endpoint_owner_scoping(app_factory) -> None:
    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client, "Alice")
        table = _create_table(
            client,
            project_id,
            kind="grouped",
            rows=[["1", "3", "2", "5"], ["2", "5", "4", "7"], ["3", "6", "3", "8"]],
            columns=[
                {"title": "B1", "role": "value", "group": "G1"},
                {"title": "B2", "role": "value", "group": "G1"},
                {"title": "B1", "role": "value", "group": "G2"},
                {"title": "B2", "role": "value", "group": "G2"},
            ],
        )
        allowed = client.post(f"/api/tables/{table['id']}/analyses/repeated-measures-two-way-anova")
        assert allowed.status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        denied = client.post(f"/api/tables/{table['id']}/analyses/repeated-measures-two-way-anova")
        assert denied.status_code == 404
        assert (
            client.post("/api/tables/9999/analyses/repeated-measures-two-way-anova").status_code
            == 404
        )


def test_repeated_measures_simple_effects_endpoint_defaults_validation_and_recompute(
    app_factory,
) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            name="Mixed simple effects",
            kind="grouped",
            rows=[
                ["1", "3", "2", "5"],
                ["2", "5", "4", "7"],
                ["3", "6", "3", "8"],
                ["4", "8", "6", "9"],
                ["5", "7", "5", "10"],
            ],
            columns=[
                {"title": "B1", "role": "value", "group": "G1"},
                {"title": "B2", "role": "value", "group": "G1"},
                {"title": "B1", "role": "value", "group": "G2"},
                {"title": "B2", "role": "value", "group": "G2"},
            ],
        )

        no_body = client.post(
            f"/api/tables/{table['id']}/analyses/repeated-measures-simple-effects"
        )
        assert no_body.status_code == 200
        default_result = no_body.json()
        assert default_result["table_id"] == table["id"]
        assert default_result["table_name"] == "Mixed simple effects"
        assert default_result["kind"] == "grouped"
        assert default_result["params"] == {
            "adjustment": "holm",
            "error_term": "separate",
            "alpha": 0.05,
            "confidence_level": 0.95,
        }
        assert default_result["factor_a_levels"] == ["G1", "G2"]
        assert default_result["factor_b_levels"] == ["B1", "B2"]
        assert default_result["groups"] == [
            {"factor_a_index": 0, "title": "G1", "column_indices": [0, 1]},
            {"factor_a_index": 1, "title": "G2", "column_indices": [2, 3]},
        ]
        assert default_result["rows"]["subjects_used"] == 10
        assert default_result["rows"]["excluded_rows"] == 0
        assert len(default_result["simple_effects_b"]) == 2
        assert len(default_result["simple_effects_a"]) == 2
        assert len(default_result["within_comparisons"]) == 2
        assert len(default_result["between_comparisons"]) == 2
        for effect in [
            *default_result["simple_effects_b"],
            *default_result["simple_effects_a"],
        ]:
            assert effect["available"] is True
            assert effect["statistic"] is not None
            assert 0.0 <= effect["p_value"] <= 1.0
        for item in [
            *default_result["within_comparisons"],
            *default_result["between_comparisons"],
        ]:
            assert item["available"] is True
            assert item["p_adjusted"] is not None
            assert 0.0 <= item["p_adjusted"] <= 1.0
            assert item["rejected"] is (item["p_adjusted"] <= 0.05)
            assert item["effect_size"] is not None
        assert default_result["checks"]
        assert "simple-effects" in default_result["summary"]

        explicit = client.post(
            f"/api/tables/{table['id']}/analyses/repeated-measures-simple-effects",
            json={"adjustment": "none", "alpha": 0.01, "confidence_level": 0.90},
        )
        assert explicit.status_code == 200
        explicit_result = explicit.json()
        assert explicit_result["params"] == {
            "adjustment": "none",
            "error_term": "separate",
            "alpha": 0.01,
            "confidence_level": 0.90,
        }
        for default_item, explicit_item in zip(
            default_result["within_comparisons"],
            explicit_result["within_comparisons"],
            strict=True,
        ):
            assert explicit_item["p_value"] == pytest.approx(default_item["p_value"])
            assert explicit_item["p_adjusted"] == pytest.approx(explicit_item["p_value"])
            assert explicit_item["rejected"] is (explicit_item["p_adjusted"] <= 0.01)
            assert explicit_item["ci_upper"] - explicit_item["ci_lower"] < (
                default_item["ci_upper"] - default_item["ci_lower"]
            )

        pooled = client.post(
            f"/api/tables/{table['id']}/analyses/repeated-measures-simple-effects",
            json={"error_term": "pooled"},
        )
        assert pooled.status_code == 200
        pooled_result = pooled.json()
        assert pooled_result["params"] == {
            "adjustment": "holm",
            "error_term": "pooled",
            "alpha": 0.05,
            "confidence_level": 0.95,
        }
        assert pooled_result["simple_effects_b"][0]["df2"] == (10 - 2) * (2 - 1)
        assert pooled_result["simple_effects_a"][0]["df2"] == 2 * (10 - 2)
        assert pooled_result["within_comparisons"][0]["df"] == float((10 - 2) * (2 - 1))
        assert pooled_result["between_comparisons"][0]["df"] == float(2 * (10 - 2))
        assert pooled_result["simple_effects_b"][0]["statistic"] != pytest.approx(
            default_result["simple_effects_b"][0]["statistic"]
        )
        assert "pooled error terms from the mixed ANOVA" in pooled_result["summary"]

        invalid_payloads = (
            {"adjustment": "tukey"},
            {"error_term": "mixed"},
            {"alpha": 0.0},
            {"alpha": 1.0},
            {"confidence_level": 0.0},
            {"confidence_level": 1.0},
        )
        for payload in invalid_payloads:
            invalid = client.post(
                f"/api/tables/{table['id']}/analyses/repeated-measures-simple-effects",
                json=payload,
            )
            assert invalid.status_code == 422, payload

        mismatched = _create_table(
            client,
            project_id,
            name="Mismatched levels",
            kind="grouped",
            rows=[["1", "2", "3", "4"]],
            columns=[
                {"title": "B1", "role": "value", "group": "G1"},
                {"title": "B2", "role": "value", "group": "G1"},
                {"title": "B1", "role": "value", "group": "G2"},
                {"title": "B3", "role": "value", "group": "G2"},
            ],
        )
        mismatch_response = client.post(
            f"/api/tables/{mismatched['id']}/analyses/repeated-measures-simple-effects"
        )
        assert mismatch_response.status_code == 422
        assert "same Factor B levels" in mismatch_response.json()["detail"]

        duplicate = _create_table(
            client,
            project_id,
            name="Duplicate level",
            kind="grouped",
            rows=[["1", "2", "3", "4", "5"]],
            columns=[
                {"title": "B1", "role": "value", "group": "G1"},
                {"title": "B1", "role": "value", "group": "G1"},
                {"title": "B2", "role": "value", "group": "G1"},
                {"title": "B1", "role": "value", "group": "G2"},
                {"title": "B2", "role": "value", "group": "G2"},
            ],
        )
        duplicate_response = client.post(
            f"/api/tables/{duplicate['id']}/analyses/repeated-measures-simple-effects"
        )
        assert duplicate_response.status_code == 422
        assert "exactly one column per Factor B level" in duplicate_response.json()["detail"]

        first_statistic = default_result["simple_effects_b"][0]["statistic"]
        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 0, "col": 1, "value": "0"}]},
        )
        assert edited.status_code == 200
        second = client.post(
            f"/api/tables/{table['id']}/analyses/repeated-measures-simple-effects"
        ).json()
        assert second["simple_effects_b"][0]["statistic"] != pytest.approx(first_statistic)

        column = _create_table(
            client, project_id, name="Column", rows=[["1"], ["2"]], kind="column"
        )
        wrong_kind = client.post(
            f"/api/tables/{column['id']}/analyses/repeated-measures-simple-effects"
        )
        assert wrong_kind.status_code == 422
        assert "Grouped tables only" in wrong_kind.json()["detail"]

        xy = client.post(
            f"/api/projects/{project_id}/tables", json={"name": "XY", "kind": "xy"}
        ).json()
        xy_response = client.post(
            f"/api/tables/{xy['id']}/analyses/repeated-measures-simple-effects"
        )
        assert xy_response.status_code == 422
        assert "Grouped tables only" in xy_response.json()["detail"]


def test_repeated_measures_simple_effects_endpoint_owner_scoping(app_factory) -> None:
    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client, "Alice")
        table = _create_table(
            client,
            project_id,
            kind="grouped",
            rows=[["1", "3", "2", "5"], ["2", "5", "4", "7"], ["3", "6", "3", "8"]],
            columns=[
                {"title": "B1", "role": "value", "group": "G1"},
                {"title": "B2", "role": "value", "group": "G1"},
                {"title": "B1", "role": "value", "group": "G2"},
                {"title": "B2", "role": "value", "group": "G2"},
            ],
        )
        allowed = client.post(
            f"/api/tables/{table['id']}/analyses/repeated-measures-simple-effects"
        )
        assert allowed.status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        denied = client.post(f"/api/tables/{table['id']}/analyses/repeated-measures-simple-effects")
        assert denied.status_code == 404
        assert (
            client.post("/api/tables/9999/analyses/repeated-measures-simple-effects").status_code
            == 404
        )


def test_dunn_posthoc_endpoint_defaults_grouped_validation_and_recompute(
    app_factory,
) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            name="Dunn groups",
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

        no_body = client.post(f"/api/tables/{table['id']}/analyses/dunn-posthoc")
        assert no_body.status_code == 200
        default_result = no_body.json()
        assert default_result["table_id"] == table["id"]
        assert default_result["table_name"] == "Dunn groups"
        assert default_result["kind"] == "column"
        assert default_result["params"] == {
            "alpha": 0.05,
            "confidence_level": 0.95,
            "adjustment": "holm",
        }
        assert default_result["groups"] == [
            {"group_index": 0, "title": "Low", "column_indices": [0]},
            {"group_index": 1, "title": "Mid", "column_indices": [1]},
            {"group_index": 2, "title": "High", "column_indices": [2]},
        ]
        assert [g["n"] for g in default_result["group_summaries"]] == [4, 4, 4]
        assert [g["mean_rank"] for g in default_result["group_summaries"]] == [
            pytest.approx(2.5),
            pytest.approx(6.5),
            pytest.approx(10.5),
        ]
        assert default_result["total_n"] == 12
        assert default_result["num_groups"] == 3
        assert default_result["ties_present"] is False
        assert len(default_result["comparisons"]) == 3
        first = default_result["comparisons"][0]
        assert (first["group_a_title"], first["group_b_title"]) == ("Low", "Mid")
        assert first["available"] is True
        assert first["mean_rank_difference"] == pytest.approx(-4.0)
        assert first["z_value"] == pytest.approx(-4.0 / (6.5**0.5))
        expected_p = 2.0 * NormalDist().cdf(-4.0 / (6.5**0.5))
        assert first["p_value"] == pytest.approx(expected_p, rel=1e-9)
        assert first["raw_rejected"] is False
        assert first["adjusted_p_value"] is not None
        assert first["rejected"] is False
        assert default_result["adjustment"] == {
            "method": "holm",
            "total_comparisons": 3,
            "family_size": 3,
            "raw_rejections": 1,
            "adjusted_rejections": 1,
        }
        assert default_result["checks"]
        assert "Dunn post-hoc" in default_result["summary"]

        explicit = client.post(
            f"/api/tables/{table['id']}/analyses/dunn-posthoc",
            json={"alpha": 0.01, "adjustment": "bonferroni"},
        )
        assert explicit.status_code == 200
        explicit_result = explicit.json()
        assert explicit_result["params"] == {
            "alpha": 0.01,
            "confidence_level": 0.95,
            "adjustment": "bonferroni",
        }
        assert explicit_result["adjustment"]["method"] == "bonferroni"
        assert explicit_result["adjustment"]["adjusted_rejections"] == 1
        assert explicit_result["comparisons"][0]["rejected"] is False
        assert explicit_result["comparisons"][1]["rejected"] is True
        assert explicit_result["comparisons"][2]["rejected"] is False

        for payload in (
            {"adjustment": "none"},
            {"adjustment": "sidak"},
            {"alpha": 0.0},
            {"alpha": 1.0},
            {"alpha": -0.1},
        ):
            invalid = client.post(f"/api/tables/{table['id']}/analyses/dunn-posthoc", json=payload)
            assert invalid.status_code == 422, payload

        grouped = _create_table(
            client,
            project_id,
            name="Grouped Dunn",
            kind="grouped",
            rows=[["1", "2", "10"], ["3", "4", "11"], ["5", "6", "12"]],
            columns=[
                {"title": "A1", "role": "value", "group": "Set A"},
                {"title": "A2", "role": "value", "group": "Set A"},
                {"title": "B1", "role": "value", "group": "Set B"},
            ],
        )
        pooled = client.post(f"/api/tables/{grouped['id']}/analyses/dunn-posthoc")
        assert pooled.status_code == 200
        pooled_result = pooled.json()
        assert pooled_result["kind"] == "grouped"
        assert pooled_result["groups"][0]["column_indices"] == [0, 1]
        assert [g["n"] for g in pooled_result["group_summaries"]] == [6, 3]
        assert len(pooled_result["comparisons"]) == 1
        assert pooled_result["adjustment"]["family_size"] == 1

        single = _create_table(
            client,
            project_id,
            name="Single column",
            rows=[["1"], ["2"], ["3"]],
        )
        too_few = client.post(f"/api/tables/{single['id']}/analyses/dunn-posthoc")
        assert too_few.status_code == 422
        assert "At least two groups" in too_few.json()["detail"]

        first_z = default_result["comparisons"][0]["z_value"]
        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 0, "col": 1, "value": "50"}]},
        )
        assert edited.status_code == 200
        second = client.post(f"/api/tables/{table['id']}/analyses/dunn-posthoc").json()
        assert second["comparisons"][0]["z_value"] != pytest.approx(first_z)

        xy = client.post(
            f"/api/projects/{project_id}/tables", json={"name": "XY", "kind": "xy"}
        ).json()
        wrong_kind = client.post(f"/api/tables/{xy['id']}/analyses/dunn-posthoc")
        assert wrong_kind.status_code == 422
        assert "Column and Grouped" in wrong_kind.json()["detail"]


def test_dunn_posthoc_endpoint_owner_scoping(app_factory) -> None:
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
        allowed = client.post(f"/api/tables/{table['id']}/analyses/dunn-posthoc")
        assert allowed.status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        denied = client.post(f"/api/tables/{table['id']}/analyses/dunn-posthoc")
        assert denied.status_code == 404
        assert client.post("/api/tables/9999/analyses/dunn-posthoc").status_code == 404


def test_tukey_hsd_endpoint_defaults_grouped_validation_and_recompute(app_factory) -> None:
    from scipy.stats import studentized_range

    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            name="Tukey groups",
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

        no_body = client.post(f"/api/tables/{table['id']}/analyses/tukey-hsd")
        assert no_body.status_code == 200
        default_result = no_body.json()
        assert default_result["table_id"] == table["id"]
        assert default_result["table_name"] == "Tukey groups"
        assert default_result["kind"] == "column"
        assert default_result["params"] == {"alpha": 0.05, "confidence_level": 0.95}
        assert default_result["groups"] == [
            {"group_index": 0, "title": "Low", "column_indices": [0]},
            {"group_index": 1, "title": "Mid", "column_indices": [1]},
            {"group_index": 2, "title": "High", "column_indices": [2]},
        ]
        assert [g["n"] for g in default_result["group_summaries"]] == [4, 4, 4]
        assert [g["mean"] for g in default_result["group_summaries"]] == [
            pytest.approx(2.5),
            pytest.approx(6.5),
            pytest.approx(10.5),
        ]
        anova = default_result["anova"]
        assert anova["available"] is True
        mse = 15.0 / 9.0
        assert anova["mse"] == pytest.approx(mse)
        assert anova["df"] == 9
        assert anova["total_n"] == 12
        assert anova["num_groups"] == 3
        assert anova["q_critical"] == pytest.approx(float(studentized_range.isf(0.05, 3, 9)))
        assert default_result["homogeneity"]["available"] is True
        assert len(default_result["comparisons"]) == 3
        first = default_result["comparisons"][0]
        assert (first["group_a_title"], first["group_b_title"]) == ("Low", "Mid")
        assert first["available"] is True
        assert first["mean_difference"] == pytest.approx(-4.0)
        se = (mse / 2.0 * 0.5) ** 0.5
        assert first["standard_error"] == pytest.approx(se)
        q_statistic = 4.0 / se
        assert first["q_statistic"] == pytest.approx(q_statistic)
        expected_p = float(studentized_range.sf(q_statistic, 3, 9))
        assert first["p_value"] == pytest.approx(expected_p)
        assert first["rejected"] is True
        assert first["ci_lower"] < first["mean_difference"] < first["ci_upper"]
        assert default_result["checks"]
        assert "Tukey HSD" in default_result["summary"]

        explicit = client.post(
            f"/api/tables/{table['id']}/analyses/tukey-hsd",
            json={"alpha": 0.001, "confidence_level": 0.90},
        )
        assert explicit.status_code == 200
        explicit_result = explicit.json()
        assert explicit_result["params"] == {"alpha": 0.001, "confidence_level": 0.90}
        assert explicit_result["anova"]["q_critical"] == pytest.approx(
            float(studentized_range.isf(0.10, 3, 9))
        )
        assert explicit_result["comparisons"][0]["p_value"] == pytest.approx(expected_p)

        for payload in (
            {"alpha": 0.0},
            {"alpha": 1.0},
            {"confidence_level": 0.0},
            {"confidence_level": 1.0},
            {"confidence_level": -0.5},
        ):
            invalid = client.post(f"/api/tables/{table['id']}/analyses/tukey-hsd", json=payload)
            assert invalid.status_code == 422, payload

        grouped = _create_table(
            client,
            project_id,
            name="Grouped Tukey",
            kind="grouped",
            rows=[["1", "2", "10"], ["3", "4", "11"], ["5", "6", "12"]],
            columns=[
                {"title": "A1", "role": "value", "group": "Set A"},
                {"title": "A2", "role": "value", "group": "Set A"},
                {"title": "B1", "role": "value", "group": "Set B"},
            ],
        )
        pooled = client.post(f"/api/tables/{grouped['id']}/analyses/tukey-hsd")
        assert pooled.status_code == 200
        pooled_result = pooled.json()
        assert pooled_result["kind"] == "grouped"
        assert pooled_result["groups"][0]["column_indices"] == [0, 1]
        assert [g["n"] for g in pooled_result["group_summaries"]] == [6, 3]
        assert pooled_result["anova"]["df"] == 7
        assert len(pooled_result["comparisons"]) == 1

        single = _create_table(
            client,
            project_id,
            name="Single column",
            rows=[["1"], ["2"], ["3"]],
        )
        too_few = client.post(f"/api/tables/{single['id']}/analyses/tukey-hsd")
        assert too_few.status_code == 422
        assert "At least two groups" in too_few.json()["detail"]

        first_p = default_result["comparisons"][0]["p_value"]
        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 0, "col": 1, "value": "50"}]},
        )
        assert edited.status_code == 200
        second = client.post(f"/api/tables/{table['id']}/analyses/tukey-hsd").json()
        assert second["comparisons"][0]["p_value"] != pytest.approx(first_p)

        xy = client.post(
            f"/api/projects/{project_id}/tables", json={"name": "XY", "kind": "xy"}
        ).json()
        wrong_kind = client.post(f"/api/tables/{xy['id']}/analyses/tukey-hsd")
        assert wrong_kind.status_code == 422
        assert "Column and Grouped" in wrong_kind.json()["detail"]


def test_tukey_hsd_endpoint_owner_scoping(app_factory) -> None:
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
        allowed = client.post(f"/api/tables/{table['id']}/analyses/tukey-hsd")
        assert allowed.status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        denied = client.post(f"/api/tables/{table['id']}/analyses/tukey-hsd")
        assert denied.status_code == 404
        assert client.post("/api/tables/9999/analyses/tukey-hsd").status_code == 404


def test_newman_keuls_endpoint_defaults_grouped_validation_and_recompute(app_factory) -> None:
    from scipy.stats import studentized_range

    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            name="Newman-Keuls groups",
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

        no_body = client.post(f"/api/tables/{table['id']}/analyses/newman-keuls")
        assert no_body.status_code == 200
        default_result = no_body.json()
        assert default_result["table_id"] == table["id"]
        assert default_result["table_name"] == "Newman-Keuls groups"
        assert default_result["kind"] == "column"
        assert default_result["params"] == {"alpha": 0.05, "confidence_level": 0.95}
        assert default_result["groups"] == [
            {"group_index": 0, "title": "Low", "column_indices": [0]},
            {"group_index": 1, "title": "Mid", "column_indices": [1]},
            {"group_index": 2, "title": "High", "column_indices": [2]},
        ]
        assert [g["n"] for g in default_result["group_summaries"]] == [4, 4, 4]
        anova = default_result["anova"]
        assert anova["available"] is True
        mse = 15.0 / 9.0
        assert anova["mse"] == pytest.approx(mse)
        assert anova["df"] == 9
        assert anova["total_n"] == 12
        assert anova["num_groups"] == 3
        assert anova["q_critical"] == pytest.approx(float(studentized_range.isf(0.05, 3, 9)))
        assert default_result["homogeneity"]["available"] is True
        assert len(default_result["comparisons"]) == 3
        first = default_result["comparisons"][0]
        assert (first["group_a_title"], first["group_b_title"]) == ("Low", "Mid")
        assert first["available"] is True
        assert first["mean_difference"] == pytest.approx(-4.0)
        se = (mse / 4.0) ** 0.5
        assert first["standard_error"] == pytest.approx(se)
        q_statistic = 4.0 / se
        assert first["q_statistic"] == pytest.approx(q_statistic)
        expected_p = float(studentized_range.sf(q_statistic, 2, 9))
        assert first["p_value"] == pytest.approx(expected_p)
        assert first["rejected"] is True
        assert first["ci_lower"] < first["mean_difference"] < first["ci_upper"]
        assert default_result["checks"]
        assert "Newman-Keuls" in default_result["summary"]

        explicit = client.post(
            f"/api/tables/{table['id']}/analyses/newman-keuls",
            json={"alpha": 0.001, "confidence_level": 0.90},
        )
        assert explicit.status_code == 200
        explicit_result = explicit.json()
        assert explicit_result["params"] == {"alpha": 0.001, "confidence_level": 0.90}
        assert explicit_result["anova"]["q_critical"] == pytest.approx(
            float(studentized_range.isf(0.10, 3, 9))
        )
        assert explicit_result["comparisons"][0]["p_value"] == pytest.approx(expected_p)

        for payload in (
            {"alpha": 0.0},
            {"alpha": 1.0},
            {"confidence_level": 0.0},
            {"confidence_level": 1.0},
            {"confidence_level": -0.5},
        ):
            invalid = client.post(f"/api/tables/{table['id']}/analyses/newman-keuls", json=payload)
            assert invalid.status_code == 422, payload

        grouped = _create_table(
            client,
            project_id,
            name="Grouped Newman-Keuls",
            kind="grouped",
            rows=[["1", "2", "10"], ["3", "4", "11"], ["5", "6", "12"]],
            columns=[
                {"title": "A1", "role": "value", "group": "Set A"},
                {"title": "A2", "role": "value", "group": "Set A"},
                {"title": "B1", "role": "value", "group": "Set B"},
            ],
        )
        pooled = client.post(f"/api/tables/{grouped['id']}/analyses/newman-keuls")
        assert pooled.status_code == 200
        pooled_result = pooled.json()
        assert pooled_result["kind"] == "grouped"
        assert pooled_result["groups"][0]["column_indices"] == [0, 1]
        assert [g["n"] for g in pooled_result["group_summaries"]] == [6, 3]
        assert pooled_result["anova"]["df"] == 7
        assert len(pooled_result["comparisons"]) == 1
        pooled_se = (19.5 / 7.0 / 4.0) ** 0.5
        assert pooled_result["comparisons"][0]["standard_error"] == pytest.approx(pooled_se)
        assert pooled_result["comparisons"][0]["p_value"] == pytest.approx(
            float(studentized_range.sf(abs(7.5) / pooled_se, 2, 7))
        )

        single = _create_table(
            client,
            project_id,
            name="Single column",
            rows=[["1"], ["2"], ["3"]],
        )
        too_few = client.post(f"/api/tables/{single['id']}/analyses/newman-keuls")
        assert too_few.status_code == 422
        assert "At least two groups" in too_few.json()["detail"]

        first_p = default_result["comparisons"][0]["p_value"]
        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 0, "col": 1, "value": "50"}]},
        )
        assert edited.status_code == 200
        second = client.post(f"/api/tables/{table['id']}/analyses/newman-keuls").json()
        assert second["comparisons"][0]["p_value"] != pytest.approx(first_p)

        xy = client.post(
            f"/api/projects/{project_id}/tables", json={"name": "XY", "kind": "xy"}
        ).json()
        wrong_kind = client.post(f"/api/tables/{xy['id']}/analyses/newman-keuls")
        assert wrong_kind.status_code == 422
        assert "Column and Grouped" in wrong_kind.json()["detail"]


def test_newman_keuls_endpoint_owner_scoping(app_factory) -> None:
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
        allowed = client.post(f"/api/tables/{table['id']}/analyses/newman-keuls")
        assert allowed.status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        denied = client.post(f"/api/tables/{table['id']}/analyses/newman-keuls")
        assert denied.status_code == 404
        assert client.post("/api/tables/9999/analyses/newman-keuls").status_code == 404


def test_trend_test_endpoint_defaults_grouped_validation_and_recompute(app_factory) -> None:
    from scipy.stats import t

    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            name="Trend groups",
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

        no_body = client.post(f"/api/tables/{table['id']}/analyses/trend-test")
        assert no_body.status_code == 200
        default_result = no_body.json()
        assert default_result["table_id"] == table["id"]
        assert default_result["table_name"] == "Trend groups"
        assert default_result["kind"] == "column"
        assert default_result["params"] == {"alpha": 0.05, "confidence_level": 0.95}
        assert default_result["groups"] == [
            {"group_index": 0, "title": "Low", "column_indices": [0]},
            {"group_index": 1, "title": "Mid", "column_indices": [1]},
            {"group_index": 2, "title": "High", "column_indices": [2]},
        ]
        assert [g["n"] for g in default_result["group_summaries"]] == [4, 4, 4]
        anova = default_result["anova"]
        assert anova["available"] is True
        mse = 15.0 / 9.0
        assert anova["mse"] == pytest.approx(mse)
        assert anova["df"] == 9
        assert anova["total_n"] == 12
        assert anova["num_groups"] == 3
        assert default_result["homogeneity"]["available"] is True
        trend = default_result["trend"]
        assert trend["available"] is True
        assert trend["slope"] == pytest.approx(4.0)
        se = (mse / 8.0) ** 0.5
        assert trend["standard_error"] == pytest.approx(se)
        t_statistic = 4.0 / se
        assert trend["t_statistic"] == pytest.approx(t_statistic)
        assert trend["df"] == 9
        expected_p = 2.0 * float(t.sf(abs(t_statistic), 9))
        assert trend["p_value"] == pytest.approx(expected_p)
        assert trend["rejected"] is True
        assert trend["ci_lower"] < trend["slope"] < trend["ci_upper"]
        assert trend["r_squared"] == pytest.approx(1.0)
        assert trend["ss_linear"] == pytest.approx(128.0)
        linearity = default_result["linearity"]
        assert linearity["available"] is True
        assert linearity["ss"] == pytest.approx(0.0)
        assert linearity["df"] == 1
        assert linearity["f_statistic"] == pytest.approx(0.0)
        assert linearity["p_value"] == pytest.approx(1.0)
        assert linearity["rejected"] is False
        assert default_result["checks"]
        assert "trend test" in default_result["summary"]

        explicit = client.post(
            f"/api/tables/{table['id']}/analyses/trend-test",
            json={"alpha": 0.001, "confidence_level": 0.90},
        )
        assert explicit.status_code == 200
        explicit_result = explicit.json()
        assert explicit_result["params"] == {"alpha": 0.001, "confidence_level": 0.90}
        assert explicit_result["trend"]["p_value"] == pytest.approx(expected_p)
        assert explicit_result["trend"]["ci_upper"] < trend["ci_upper"]

        for payload in (
            {"alpha": 0.0},
            {"alpha": 1.0},
            {"confidence_level": 0.0},
            {"confidence_level": 1.0},
            {"confidence_level": -0.5},
        ):
            invalid = client.post(f"/api/tables/{table['id']}/analyses/trend-test", json=payload)
            assert invalid.status_code == 422, payload

        grouped = _create_table(
            client,
            project_id,
            name="Grouped trend",
            kind="grouped",
            rows=[["1", "2", "10"], ["3", "4", "11"], ["5", "6", "12"]],
            columns=[
                {"title": "A1", "role": "value", "group": "Set A"},
                {"title": "A2", "role": "value", "group": "Set A"},
                {"title": "B1", "role": "value", "group": "Set B"},
            ],
        )
        pooled = client.post(f"/api/tables/{grouped['id']}/analyses/trend-test")
        assert pooled.status_code == 200
        pooled_result = pooled.json()
        assert pooled_result["kind"] == "grouped"
        assert pooled_result["groups"][0]["column_indices"] == [0, 1]
        assert [g["n"] for g in pooled_result["group_summaries"]] == [6, 3]
        assert pooled_result["anova"]["df"] == 7
        assert pooled_result["trend"]["slope"] == pytest.approx(7.5)
        pooled_se = (19.5 / 7.0 / 2.0) ** 0.5
        assert pooled_result["trend"]["standard_error"] == pytest.approx(pooled_se)
        assert pooled_result["linearity"]["available"] is False
        assert pooled_result["linearity"]["note"]

        single = _create_table(
            client,
            project_id,
            name="Single column",
            rows=[["1"], ["2"], ["3"]],
        )
        too_few = client.post(f"/api/tables/{single['id']}/analyses/trend-test")
        assert too_few.status_code == 422
        assert "At least two groups" in too_few.json()["detail"]

        first_p = default_result["trend"]["p_value"]
        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 0, "col": 1, "value": "50"}]},
        )
        assert edited.status_code == 200
        second = client.post(f"/api/tables/{table['id']}/analyses/trend-test").json()
        assert second["trend"]["p_value"] != pytest.approx(first_p)

        xy = client.post(
            f"/api/projects/{project_id}/tables", json={"name": "XY", "kind": "xy"}
        ).json()
        wrong_kind = client.post(f"/api/tables/{xy['id']}/analyses/trend-test")
        assert wrong_kind.status_code == 422
        assert "Column and Grouped" in wrong_kind.json()["detail"]


def test_trend_test_endpoint_owner_scoping(app_factory) -> None:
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
        allowed = client.post(f"/api/tables/{table['id']}/analyses/trend-test")
        assert allowed.status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        denied = client.post(f"/api/tables/{table['id']}/analyses/trend-test")
        assert denied.status_code == 404
        assert client.post("/api/tables/9999/analyses/trend-test").status_code == 404


def test_games_howell_endpoint_defaults_grouped_validation_and_recompute(app_factory) -> None:
    from scipy.stats import studentized_range

    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            name="Games-Howell groups",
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

        no_body = client.post(f"/api/tables/{table['id']}/analyses/games-howell")
        assert no_body.status_code == 200
        default_result = no_body.json()
        assert default_result["table_id"] == table["id"]
        assert default_result["table_name"] == "Games-Howell groups"
        assert default_result["kind"] == "column"
        assert default_result["params"] == {"alpha": 0.05, "confidence_level": 0.95}
        assert default_result["groups"] == [
            {"group_index": 0, "title": "Low", "column_indices": [0]},
            {"group_index": 1, "title": "Mid", "column_indices": [1]},
            {"group_index": 2, "title": "High", "column_indices": [2]},
        ]
        assert [g["n"] for g in default_result["group_summaries"]] == [4, 4, 4]
        assert [g["mean"] for g in default_result["group_summaries"]] == [
            pytest.approx(2.5),
            pytest.approx(6.5),
            pytest.approx(10.5),
        ]
        assert [g["variance"] for g in default_result["group_summaries"]] == [
            pytest.approx(5.0 / 3.0)
        ] * 3
        assert default_result["homogeneity"]["available"] is True
        assert len(default_result["comparisons"]) == 3
        first = default_result["comparisons"][0]
        assert (first["group_a_title"], first["group_b_title"]) == ("Low", "Mid")
        assert first["available"] is True
        assert first["mean_difference"] == pytest.approx(-4.0)
        se = (2.0 * (5.0 / 3.0) / 4.0) ** 0.5
        assert first["standard_error"] == pytest.approx(se)
        assert first["df"] == pytest.approx(6.0)
        q_statistic = (2.0**0.5) * 4.0 / se
        assert first["q_statistic"] == pytest.approx(q_statistic)
        assert first["q_critical"] == pytest.approx(float(studentized_range.isf(0.05, 3, 6)))
        expected_p = float(studentized_range.sf(q_statistic, 3, 6))
        assert first["p_value"] == pytest.approx(expected_p)
        assert first["rejected"] is True
        assert first["ci_lower"] < first["mean_difference"] < first["ci_upper"]
        assert default_result["checks"]
        assert "Games-Howell" in default_result["summary"]

        explicit = client.post(
            f"/api/tables/{table['id']}/analyses/games-howell",
            json={"alpha": 0.001, "confidence_level": 0.90},
        )
        assert explicit.status_code == 200
        explicit_result = explicit.json()
        assert explicit_result["params"] == {"alpha": 0.001, "confidence_level": 0.90}
        assert explicit_result["comparisons"][0]["q_critical"] == pytest.approx(
            float(studentized_range.isf(0.10, 3, 6))
        )
        assert explicit_result["comparisons"][0]["p_value"] == pytest.approx(expected_p)

        for payload in (
            {"alpha": 0.0},
            {"alpha": 1.0},
            {"confidence_level": 0.0},
            {"confidence_level": 1.0},
            {"confidence_level": -0.5},
        ):
            invalid = client.post(f"/api/tables/{table['id']}/analyses/games-howell", json=payload)
            assert invalid.status_code == 422, payload

        grouped = _create_table(
            client,
            project_id,
            name="Grouped Games-Howell",
            kind="grouped",
            rows=[["1", "2", "10"], ["3", "4", "11"], ["5", "6", "12"]],
            columns=[
                {"title": "A1", "role": "value", "group": "Set A"},
                {"title": "A2", "role": "value", "group": "Set A"},
                {"title": "B1", "role": "value", "group": "Set B"},
            ],
        )
        pooled = client.post(f"/api/tables/{grouped['id']}/analyses/games-howell")
        assert pooled.status_code == 200
        pooled_result = pooled.json()
        assert pooled_result["kind"] == "grouped"
        assert pooled_result["groups"][0]["column_indices"] == [0, 1]
        assert [g["n"] for g in pooled_result["group_summaries"]] == [6, 3]
        assert len(pooled_result["comparisons"]) == 1
        variance_a = float(pooled_result["group_summaries"][0]["variance"])
        variance_b = float(pooled_result["group_summaries"][1]["variance"])
        component_a = variance_a / 6.0
        component_b = variance_b / 3.0
        expected_df = (component_a + component_b) ** 2 / (
            component_a**2 / 5.0 + component_b**2 / 2.0
        )
        assert pooled_result["comparisons"][0]["df"] == pytest.approx(expected_df)

        single = _create_table(
            client,
            project_id,
            name="Single column",
            rows=[["1"], ["2"], ["3"]],
        )
        too_few = client.post(f"/api/tables/{single['id']}/analyses/games-howell")
        assert too_few.status_code == 422
        assert "At least two groups" in too_few.json()["detail"]

        first_p = default_result["comparisons"][0]["p_value"]
        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 0, "col": 1, "value": "50"}]},
        )
        assert edited.status_code == 200
        second = client.post(f"/api/tables/{table['id']}/analyses/games-howell").json()
        assert second["comparisons"][0]["p_value"] != pytest.approx(first_p)

        xy = client.post(
            f"/api/projects/{project_id}/tables", json={"name": "XY", "kind": "xy"}
        ).json()
        wrong_kind = client.post(f"/api/tables/{xy['id']}/analyses/games-howell")
        assert wrong_kind.status_code == 422
        assert "Column and Grouped" in wrong_kind.json()["detail"]


def test_games_howell_endpoint_owner_scoping(app_factory) -> None:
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
        allowed = client.post(f"/api/tables/{table['id']}/analyses/games-howell")
        assert allowed.status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        denied = client.post(f"/api/tables/{table['id']}/analyses/games-howell")
        assert denied.status_code == 404
        assert client.post("/api/tables/9999/analyses/games-howell").status_code == 404


def test_dunnett_endpoint_defaults_grouped_validation_and_recompute(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            name="Dunnett groups",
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

        no_body = client.post(f"/api/tables/{table['id']}/analyses/dunnett")
        assert no_body.status_code == 200
        default_result = no_body.json()
        assert default_result["table_id"] == table["id"]
        assert default_result["table_name"] == "Dunnett groups"
        assert default_result["kind"] == "column"
        assert default_result["params"] == {
            "alpha": 0.05,
            "confidence_level": 0.95,
            "control_group_index": 0,
        }
        assert default_result["groups"] == [
            {"group_index": 0, "title": "Low", "column_indices": [0]},
            {"group_index": 1, "title": "Mid", "column_indices": [1]},
            {"group_index": 2, "title": "High", "column_indices": [2]},
        ]
        assert [g["n"] for g in default_result["group_summaries"]] == [4, 4, 4]
        assert [g["mean"] for g in default_result["group_summaries"]] == [
            pytest.approx(2.5),
            pytest.approx(6.5),
            pytest.approx(10.5),
        ]
        anova = default_result["anova"]
        assert anova["available"] is True
        mse = 5.0 / 3.0
        assert anova["mse"] == pytest.approx(mse)
        assert anova["df"] == 9
        assert anova["total_n"] == 12
        assert anova["num_groups"] == 3
        assert anova["d_critical"] > 2.0
        assert default_result["homogeneity"]["available"] is True
        assert len(default_result["comparisons"]) == 2
        first = default_result["comparisons"][0]
        assert first["group_title"] == "Mid"
        assert first["control_group_title"] == "Low"
        assert first["control_group_index"] == 0
        assert first["available"] is True
        assert first["mean_difference"] == pytest.approx(4.0)
        se = (mse * (1.0 / 4.0 + 1.0 / 4.0)) ** 0.5
        assert first["standard_error"] == pytest.approx(se)
        assert first["t_statistic"] == pytest.approx(4.0 / se)
        assert 0.0 < first["p_value"] < 1.0
        assert first["rejected"] is (first["p_value"] <= 0.05)
        assert first["ci_lower"] < first["mean_difference"] < first["ci_upper"]
        assert default_result["checks"]
        assert "Dunnett" in default_result["summary"]
        assert "Low" in default_result["summary"]

        explicit = client.post(
            f"/api/tables/{table['id']}/analyses/dunnett",
            json={"alpha": 0.01, "confidence_level": 0.90, "control_group_index": 1},
        )
        assert explicit.status_code == 200
        explicit_result = explicit.json()
        assert explicit_result["params"] == {
            "alpha": 0.01,
            "confidence_level": 0.90,
            "control_group_index": 1,
        }
        assert explicit_result["comparisons"][0]["group_title"] == "Low"
        assert explicit_result["comparisons"][0]["control_group_title"] == "Mid"
        assert explicit_result["comparisons"][0]["mean_difference"] == pytest.approx(-4.0)
        assert explicit_result["comparisons"][1]["group_title"] == "High"
        assert explicit_result["comparisons"][1]["mean_difference"] == pytest.approx(4.0)
        assert explicit_result["comparisons"][0]["p_value"] == pytest.approx(first["p_value"])
        assert explicit_result["comparisons"][1]["p_value"] == pytest.approx(first["p_value"])
        assert explicit_result["anova"]["d_critical"] < anova["d_critical"]

        for payload in (
            {"alpha": 0.0},
            {"alpha": 1.0},
            {"confidence_level": 0.0},
            {"confidence_level": 1.0},
            {"control_group_index": -1},
        ):
            invalid = client.post(f"/api/tables/{table['id']}/analyses/dunnett", json=payload)
            assert invalid.status_code == 422, payload

        out_of_range = client.post(
            f"/api/tables/{table['id']}/analyses/dunnett",
            json={"control_group_index": 5},
        )
        assert out_of_range.status_code == 422
        assert "out of range" in out_of_range.json()["detail"]

        grouped = _create_table(
            client,
            project_id,
            name="Grouped Dunnett",
            kind="grouped",
            rows=[["1", "2", "10"], ["3", "4", "11"], ["5", "6", "12"]],
            columns=[
                {"title": "A1", "role": "value", "group": "Set A"},
                {"title": "A2", "role": "value", "group": "Set A"},
                {"title": "B1", "role": "value", "group": "Set B"},
            ],
        )
        pooled = client.post(f"/api/tables/{grouped['id']}/analyses/dunnett")
        assert pooled.status_code == 200
        pooled_result = pooled.json()
        assert pooled_result["kind"] == "grouped"
        assert pooled_result["groups"][0]["column_indices"] == [0, 1]
        assert [g["n"] for g in pooled_result["group_summaries"]] == [6, 3]
        assert pooled_result["anova"]["df"] == 7
        assert len(pooled_result["comparisons"]) == 1
        pooled_comp = pooled_result["comparisons"][0]
        assert pooled_comp["group_title"] == "Set B"
        assert pooled_comp["control_group_title"] == "Set A"
        assert pooled_comp["mean_difference"] == pytest.approx(7.5)
        pooled_mse = (17.5 + 2.0) / 7.0
        assert pooled_result["anova"]["mse"] == pytest.approx(pooled_mse)
        pooled_se = (pooled_mse * (1.0 / 6.0 + 1.0 / 3.0)) ** 0.5
        assert pooled_comp["standard_error"] == pytest.approx(pooled_se)
        assert pooled_comp["t_statistic"] == pytest.approx(7.5 / pooled_se)

        single = _create_table(
            client,
            project_id,
            name="Single column",
            rows=[["1"], ["2"], ["3"]],
        )
        too_few = client.post(f"/api/tables/{single['id']}/analyses/dunnett")
        assert too_few.status_code == 422
        assert "At least two groups" in too_few.json()["detail"]

        first_p = first["p_value"]
        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 0, "col": 1, "value": "50"}]},
        )
        assert edited.status_code == 200
        second = client.post(f"/api/tables/{table['id']}/analyses/dunnett").json()
        assert second["comparisons"][0]["p_value"] != pytest.approx(first_p)

        xy = client.post(
            f"/api/projects/{project_id}/tables", json={"name": "XY", "kind": "xy"}
        ).json()
        wrong_kind = client.post(f"/api/tables/{xy['id']}/analyses/dunnett")
        assert wrong_kind.status_code == 422
        assert "Column and Grouped" in wrong_kind.json()["detail"]


def test_dunnett_endpoint_owner_scoping(app_factory) -> None:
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
        allowed = client.post(f"/api/tables/{table['id']}/analyses/dunnett")
        assert allowed.status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        denied = client.post(f"/api/tables/{table['id']}/analyses/dunnett")
        assert denied.status_code == 404
        assert client.post("/api/tables/9999/analyses/dunnett").status_code == 404


def test_tamhane_t2_endpoint_defaults_grouped_validation_and_recompute(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            name="Tamhane groups",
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

        no_body = client.post(f"/api/tables/{table['id']}/analyses/tamhane-t2")
        assert no_body.status_code == 200
        default_result = no_body.json()
        assert default_result["table_id"] == table["id"]
        assert default_result["table_name"] == "Tamhane groups"
        assert default_result["kind"] == "column"
        assert default_result["params"] == {"alpha": 0.05, "confidence_level": 0.95}
        assert default_result["groups"] == [
            {"group_index": 0, "title": "Low", "column_indices": [0]},
            {"group_index": 1, "title": "Mid", "column_indices": [1]},
            {"group_index": 2, "title": "High", "column_indices": [2]},
        ]
        assert [g["n"] for g in default_result["group_summaries"]] == [4, 4, 4]
        assert [g["mean"] for g in default_result["group_summaries"]] == [
            pytest.approx(2.5),
            pytest.approx(6.5),
            pytest.approx(10.5),
        ]
        assert [g["variance"] for g in default_result["group_summaries"]] == [
            pytest.approx(5.0 / 3.0)
        ] * 3
        assert default_result["homogeneity"]["available"] is True
        assert len(default_result["comparisons"]) == 3
        first, second, third = default_result["comparisons"]
        assert (first["group_a_title"], first["group_b_title"]) == ("Low", "Mid")
        assert (second["group_a_title"], second["group_b_title"]) == ("Low", "High")
        assert (third["group_a_title"], third["group_b_title"]) == ("Mid", "High")
        assert first["available"] is True
        assert first["mean_difference"] == pytest.approx(-4.0)
        se = (5.0 / 3.0 * (1.0 / 4.0 + 1.0 / 4.0)) ** 0.5
        assert first["standard_error"] == pytest.approx(se)
        assert first["t_statistic"] == pytest.approx(-4.0 / se)
        assert first["df"] == pytest.approx(6.0)
        assert first["t_critical"] > 2.0
        assert 0.0 < first["p_value"] < 0.05
        assert first["rejected"] is True
        assert first["ci_lower"] < first["mean_difference"] < first["ci_upper"]
        assert default_result["checks"]
        assert "Tamhane T2" in default_result["summary"]
        assert "variance" in default_result["summary"]

        explicit = client.post(
            f"/api/tables/{table['id']}/analyses/tamhane-t2",
            json={"alpha": 0.001, "confidence_level": 0.90},
        )
        assert explicit.status_code == 200
        explicit_result = explicit.json()
        assert explicit_result["params"] == {"alpha": 0.001, "confidence_level": 0.90}
        explicit_first = explicit_result["comparisons"][0]
        assert explicit_first["p_value"] == pytest.approx(first["p_value"])
        assert explicit_first["t_critical"] < first["t_critical"]
        assert explicit_first["rejected"] is False

        for payload in (
            {"alpha": 0.0},
            {"alpha": 1.0},
            {"confidence_level": 0.0},
            {"confidence_level": 1.0},
        ):
            invalid = client.post(f"/api/tables/{table['id']}/analyses/tamhane-t2", json=payload)
            assert invalid.status_code == 422, payload

        grouped = _create_table(
            client,
            project_id,
            name="Grouped Tamhane",
            kind="grouped",
            rows=[["1", "2", "10"], ["3", "4", "11"], ["5", "6", "12"]],
            columns=[
                {"title": "A1", "role": "value", "group": "Set A"},
                {"title": "A2", "role": "value", "group": "Set A"},
                {"title": "B1", "role": "value", "group": "Set B"},
            ],
        )
        pooled = client.post(f"/api/tables/{grouped['id']}/analyses/tamhane-t2")
        assert pooled.status_code == 200
        pooled_result = pooled.json()
        assert pooled_result["kind"] == "grouped"
        assert pooled_result["groups"][0]["column_indices"] == [0, 1]
        assert [g["n"] for g in pooled_result["group_summaries"]] == [6, 3]
        assert len(pooled_result["comparisons"]) == 1
        pooled_comp = pooled_result["comparisons"][0]
        assert (pooled_comp["group_a_title"], pooled_comp["group_b_title"]) == (
            "Set A",
            "Set B",
        )
        assert pooled_comp["mean_difference"] == pytest.approx(-7.5)
        pooled_se = (3.5 / 6.0 + 1.0 / 3.0) ** 0.5
        assert pooled_comp["standard_error"] == pytest.approx(pooled_se)
        assert pooled_comp["t_statistic"] == pytest.approx(-7.5 / pooled_se)
        # With one pair, Dunn-Sidak leaves the raw p-value unchanged.
        assert pooled_comp["p_value"] < 0.05
        assert pooled_comp["rejected"] is True
        assert pooled_comp["t_critical"] > 2.0

        single = _create_table(
            client,
            project_id,
            name="Single column",
            rows=[["1"], ["2"], ["3"]],
        )
        too_few = client.post(f"/api/tables/{single['id']}/analyses/tamhane-t2")
        assert too_few.status_code == 422
        assert "At least two groups" in too_few.json()["detail"]

        first_p = first["p_value"]
        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 0, "col": 1, "value": "50"}]},
        )
        assert edited.status_code == 200
        second_result = client.post(f"/api/tables/{table['id']}/analyses/tamhane-t2").json()
        assert second_result["comparisons"][0]["p_value"] != pytest.approx(first_p)

        xy = client.post(
            f"/api/projects/{project_id}/tables", json={"name": "XY", "kind": "xy"}
        ).json()
        wrong_kind = client.post(f"/api/tables/{xy['id']}/analyses/tamhane-t2")
        assert wrong_kind.status_code == 422
        assert "Column and Grouped" in wrong_kind.json()["detail"]


def test_tamhane_t2_endpoint_owner_scoping(app_factory) -> None:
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
        allowed = client.post(f"/api/tables/{table['id']}/analyses/tamhane-t2")
        assert allowed.status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        denied = client.post(f"/api/tables/{table['id']}/analyses/tamhane-t2")
        assert denied.status_code == 404
        assert client.post("/api/tables/9999/analyses/tamhane-t2").status_code == 404


def test_dunn_posthoc_endpoint_grouped_table_pools_replicate_columns(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            name="Grouped Dunn pools",
            kind="grouped",
            rows=[
                ["1", "2", "10", "20"],
                ["3", "4", "11", "21"],
                ["5", "6", "12", "22"],
            ],
            columns=[
                {"title": "A1", "role": "value", "group": "Set A"},
                {"title": "A2", "role": "value", "group": "Set A"},
                {"title": "B1", "role": "value", "group": "Set B"},
                {"title": "Loose", "role": "value", "group": None},
            ],
        )
        response = client.post(f"/api/tables/{table['id']}/analyses/dunn-posthoc")
        assert response.status_code == 200
        result = response.json()
        assert result["kind"] == "grouped"
        assert result["params"] == {"alpha": 0.05, "confidence_level": 0.95, "adjustment": "holm"}
        assert result["groups"] == [
            {"group_index": 0, "title": "Set A", "column_indices": [0, 1]},
            {"group_index": 1, "title": "Set B", "column_indices": [2]},
            {"group_index": 2, "title": "Loose", "column_indices": [3]},
        ]
        assert [g["n"] for g in result["group_summaries"]] == [6, 3, 3]
        assert [g["mean_rank"] for g in result["group_summaries"]] == [
            pytest.approx(3.5),
            pytest.approx(8.0),
            pytest.approx(11.0),
        ]
        assert result["total_n"] == 12
        assert result["num_groups"] == 3
        assert result["ties_present"] is False
        assert result["tie_correction"] == pytest.approx(1.0)

        assert len(result["comparisons"]) == 3
        first, second, third = result["comparisons"]
        assert (first["group_a_title"], first["group_b_title"]) == ("Set A", "Set B")
        for comparison, difference, se_squared in (
            (first, -4.5, 6.5),
            (second, -7.5, 6.5),
            (third, -3.0, 26.0 / 3.0),
        ):
            expected_z = difference / (se_squared**0.5)
            assert comparison["available"] is True
            assert comparison["mean_rank_difference"] == pytest.approx(difference)
            assert comparison["z_value"] == pytest.approx(expected_z)
            expected_p = 2.0 * NormalDist().cdf(-abs(expected_z))
            assert comparison["p_value"] == pytest.approx(expected_p, rel=1e-9)
        assert result["adjustment"] == {
            "method": "holm",
            "total_comparisons": 3,
            "family_size": 3,
            "raw_rejections": 1,
            "adjusted_rejections": 1,
        }
        assert result["checks"]
        assert "Dunn post-hoc" in result["summary"]


def test_dunn_posthoc_endpoint_empty_groups_are_unavailable_and_excluded(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            name="Dunn empty column",
            rows=[
                ["1", "5", None],
                ["2", "6", None],
                ["3", "7", None],
                ["4", "8", None],
            ],
            columns=[
                {"title": "A", "role": "value", "group": None},
                {"title": "B", "role": "value", "group": None},
                {"title": "Blank", "role": "value", "group": None},
            ],
        )
        response = client.post(f"/api/tables/{table['id']}/analyses/dunn-posthoc")
        assert response.status_code == 200
        result = response.json()
        assert [g["n"] for g in result["group_summaries"]] == [4, 4, 0]
        assert result["group_summaries"][2]["mean"] is None
        assert result["group_summaries"][2]["mean_rank"] is None
        assert len(result["comparisons"]) == 3
        assert result["comparisons"][0]["available"] is True
        assert result["comparisons"][0]["z_value"] == pytest.approx(-4.0 / (3.0**0.5))
        assert result["comparisons"][0]["rejected"] is True
        for unavailable in result["comparisons"][1:]:
            assert unavailable["available"] is False
            assert unavailable["z_value"] is None
            assert unavailable["p_value"] is None
            assert unavailable["adjusted_p_value"] is None
            assert unavailable["raw_rejected"] is None
            assert unavailable["rejected"] is None
            assert "at least one numeric value" in unavailable["note"]
        assert result["adjustment"] == {
            "method": "holm",
            "total_comparisons": 3,
            "family_size": 1,
            "raw_rejections": 1,
            "adjusted_rejections": 1,
        }
        checks = {check["name"]: check for check in result["checks"]}
        assert checks["At least 1 numeric value per group"]["status"] == "failed"
        assert checks["Nonzero rank variability"]["status"] == "warning"
        assert "excluded from the adjustment family" in result["summary"]
        assert "unavailable" in result["summary"].lower()

        grouped = _create_table(
            client,
            project_id,
            name="Dunn grouped empty",
            kind="grouped",
            rows=[["1", "10", None], ["2", "11", None], ["3", "12", None]],
            columns=[
                {"title": "A1", "role": "value", "group": "Set A"},
                {"title": "B1", "role": "value", "group": "Set B"},
                {"title": "C1", "role": "value", "group": "Set C"},
            ],
        )
        grouped_response = client.post(f"/api/tables/{grouped['id']}/analyses/dunn-posthoc")
        assert grouped_response.status_code == 200
        grouped_result = grouped_response.json()
        assert [g["n"] for g in grouped_result["group_summaries"]] == [3, 3, 0]
        assert grouped_result["comparisons"][0]["available"] is True
        assert grouped_result["comparisons"][1]["available"] is False
        assert grouped_result["comparisons"][2]["available"] is False
        assert grouped_result["adjustment"]["family_size"] == 1


def test_dunn_posthoc_endpoint_recomputes_after_cell_edits(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            name="Dunn recompute",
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
        first = client.post(f"/api/tables/{table['id']}/analyses/dunn-posthoc").json()
        first_z = first["comparisons"][0]["z_value"]
        first_high_z = first["comparisons"][1]["z_value"]
        assert first["ties_present"] is False
        assert first["tie_correction"] == pytest.approx(1.0)
        assert first["adjustment"]["raw_rejections"] == 1
        assert first["adjustment"]["adjusted_rejections"] == 1

        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={
                "updates": [
                    {"row": 0, "col": 1, "value": "1"},
                    {"row": 1, "col": 1, "value": "2"},
                    {"row": 2, "col": 1, "value": "3"},
                    {"row": 3, "col": 1, "value": "4"},
                ]
            },
        )
        assert edited.status_code == 200
        second = client.post(f"/api/tables/{table['id']}/analyses/dunn-posthoc").json()
        assert second["comparisons"][0]["z_value"] != pytest.approx(first_z)
        assert second["comparisons"][1]["z_value"] != pytest.approx(first_high_z)
        assert second["ties_present"] is True
        tie_term = 4 * (2**3 - 2)
        assert second["tie_correction"] == pytest.approx(1.0 - tie_term / (12**3 - 12))
        assert second["group_summaries"][0]["mean_rank"] == pytest.approx(4.5)
        assert second["group_summaries"][1]["mean_rank"] == pytest.approx(4.5)
        assert second["group_summaries"][2]["mean_rank"] == pytest.approx(10.5)
        tied_pair = second["comparisons"][0]
        assert tied_pair["mean_rank_difference"] == pytest.approx(0.0)
        assert tied_pair["z_value"] == pytest.approx(0.0)
        assert tied_pair["p_value"] == pytest.approx(1.0)
        assert tied_pair["raw_rejected"] is False
        assert tied_pair["rejected"] is False
        assert second["adjustment"]["adjusted_rejections"] == 0
        assert second["summary"] != first["summary"]


def test_nemenyi_endpoint_defaults_grouped_validation_and_recompute(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            name="Nemenyi groups",
            kind="grouped",
            rows=[
                ["1", "5", "9"],
                ["2", "6", "10"],
                ["3", "7", "11"],
                ["4", "8", "12"],
            ],
            columns=[
                {"title": "Low", "role": "value", "group": "Block A"},
                {"title": "Mid", "role": "value", "group": "Block B"},
                {"title": "High", "role": "value", "group": "Block C"},
            ],
        )

        no_body = client.post(f"/api/tables/{table['id']}/analyses/nemenyi")
        assert no_body.status_code == 200
        default_result = no_body.json()
        assert default_result["table_id"] == table["id"]
        assert default_result["table_name"] == "Nemenyi groups"
        assert default_result["kind"] == "grouped"
        assert default_result["params"] == {"alpha": 0.05, "confidence_level": 0.95}
        assert default_result["groups"] == [
            {"group_index": 0, "title": "Block A", "column_index": 0},
            {"group_index": 1, "title": "Block B", "column_index": 1},
            {"group_index": 2, "title": "Block C", "column_index": 2},
        ]
        assert default_result["blocks"]["blocks_used"] == 4
        assert len(default_result["comparisons"]) == 3
        assert default_result["comparisons"][0]["available"] is True
        assert default_result["ties_present"] is False
        assert default_result["checks"]
        assert "Nemenyi" in default_result["summary"]

        explicit = client.post(
            f"/api/tables/{table['id']}/analyses/nemenyi",
            json={"alpha": 0.001},
        )
        assert explicit.status_code == 200
        assert explicit.json()["params"] == {"alpha": 0.001, "confidence_level": 0.95}
        assert explicit.json()["comparisons"][0]["p_value"] == pytest.approx(
            default_result["comparisons"][0]["p_value"]
        )

        for payload in ({"alpha": 0.0}, {"alpha": 1.0}, {"alpha": -0.1}):
            invalid = client.post(f"/api/tables/{table['id']}/analyses/nemenyi", json=payload)
            assert invalid.status_code == 422, payload

        pooled = _create_table(
            client,
            project_id,
            name="Pooled Nemenyi",
            kind="grouped",
            rows=[["1", "2", "10"], ["3", "4", "11"]],
            columns=[
                {"title": "A1", "role": "value", "group": "Set A"},
                {"title": "A2", "role": "value", "group": "Set A"},
                {"title": "B1", "role": "value", "group": "Set B"},
            ],
        )
        pooled_response = client.post(f"/api/tables/{pooled['id']}/analyses/nemenyi")
        assert pooled_response.status_code == 422
        assert "one column" in pooled_response.json()["detail"]

        single = _create_table(
            client,
            project_id,
            name="Single group",
            kind="grouped",
            rows=[["1"], ["2"], ["3"]],
            columns=[{"title": "Only", "role": "value", "group": "G"}],
        )
        too_few = client.post(f"/api/tables/{single['id']}/analyses/nemenyi")
        assert too_few.status_code == 422
        assert "At least two groups" in too_few.json()["detail"]

        xy = client.post(
            f"/api/projects/{project_id}/tables", json={"name": "XY", "kind": "xy"}
        ).json()
        wrong_kind = client.post(f"/api/tables/{xy['id']}/analyses/nemenyi")
        assert wrong_kind.status_code == 422
        assert "Grouped tables only" in wrong_kind.json()["detail"]

        first_q = default_result["comparisons"][0]["q_statistic"]
        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 0, "col": 1, "value": "0"}]},
        )
        assert edited.status_code == 200
        second = client.post(f"/api/tables/{table['id']}/analyses/nemenyi").json()
        assert second["comparisons"][0]["q_statistic"] != pytest.approx(first_q)


def test_nemenyi_endpoint_owner_scoping(app_factory) -> None:
    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client, "Alice")
        table = _create_table(
            client,
            project_id,
            kind="grouped",
            rows=[["1", "5", "9"], ["2", "6", "10"], ["3", "7", "11"]],
            columns=[
                {"title": "A", "role": "value", "group": "A"},
                {"title": "B", "role": "value", "group": "B"},
                {"title": "C", "role": "value", "group": "C"},
            ],
        )
        allowed = client.post(f"/api/tables/{table['id']}/analyses/nemenyi")
        assert allowed.status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        denied = client.post(f"/api/tables/{table['id']}/analyses/nemenyi")
        assert denied.status_code == 404
        assert client.post("/api/tables/9999/analyses/nemenyi").status_code == 404


def test_two_way_anova_endpoint_defaults_grouped_validation_and_recompute(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            name="Two-way groups",
            kind="grouped",
            rows=[["1", "2", "10", "12"], ["2", "3", "11", "13"]],
            columns=[
                {"title": "A1", "role": "value", "group": "G1"},
                {"title": "A2", "role": "value", "group": "G1"},
                {"title": "A1", "role": "value", "group": "G2"},
                {"title": "A2", "role": "value", "group": "G2"},
            ],
        )

        no_body = client.post(f"/api/tables/{table['id']}/analyses/two-way-anova")
        assert no_body.status_code == 200
        default_result = no_body.json()
        assert default_result["table_id"] == table["id"]
        assert default_result["table_name"] == "Two-way groups"
        assert default_result["kind"] == "grouped"
        assert default_result["params"] == {"alpha": 0.05}
        assert default_result["factor_a_levels"] == ["G1", "G2"]
        assert default_result["factor_b_levels"] == ["A1", "A2"]
        assert len(default_result["effects"]) == 5
        assert default_result["effects"][0]["source"] == "Factor A"
        assert default_result["checks"]
        assert "Two-way ANOVA" in default_result["summary"]

        explicit = client.post(
            f"/api/tables/{table['id']}/analyses/two-way-anova",
            json={"alpha": 0.001},
        )
        assert explicit.status_code == 200
        assert explicit.json()["params"] == {"alpha": 0.001}

        for payload in ({"alpha": 0.0}, {"alpha": 1.0}, {"alpha": -0.1}):
            invalid = client.post(f"/api/tables/{table['id']}/analyses/two-way-anova", json=payload)
            assert invalid.status_code == 422, payload

        pooled = _create_table(
            client,
            project_id,
            name="Pooled two-way",
            kind="grouped",
            rows=[["1", "2", "10"], ["3", "4", "11"]],
            columns=[
                {"title": "A1", "role": "value", "group": "Set A"},
                {"title": "A2", "role": "value", "group": "Set A"},
                {"title": "B1", "role": "value", "group": "Set B"},
            ],
        )
        pooled_response = client.post(f"/api/tables/{pooled['id']}/analyses/two-way-anova")
        assert pooled_response.status_code == 422
        assert "same Factor B levels" in pooled_response.json()["detail"]

        single = _create_table(
            client,
            project_id,
            name="Single group",
            kind="grouped",
            rows=[["1"], ["2"], ["3"]],
            columns=[{"title": "Only", "role": "value", "group": "G"}],
        )
        too_few = client.post(f"/api/tables/{single['id']}/analyses/two-way-anova")
        assert too_few.status_code == 422
        assert "At least two Factor A levels" in too_few.json()["detail"]

        xy = client.post(
            f"/api/projects/{project_id}/tables", json={"name": "XY", "kind": "xy"}
        ).json()
        wrong_kind = client.post(f"/api/tables/{xy['id']}/analyses/two-way-anova")
        assert wrong_kind.status_code == 422
        assert "Grouped tables only" in wrong_kind.json()["detail"]

        first_f = default_result["effects"][0]["statistic"]
        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 0, "col": 1, "value": "0"}]},
        )
        assert edited.status_code == 200
        second = client.post(f"/api/tables/{table['id']}/analyses/two-way-anova").json()
        assert second["effects"][0]["statistic"] != pytest.approx(first_f)


def test_two_way_anova_endpoint_owner_scoping(app_factory) -> None:
    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client, "Alice")
        table = _create_table(
            client,
            project_id,
            kind="grouped",
            rows=[["1", "2", "10", "12"], ["2", "3", "11", "13"]],
            columns=[
                {"title": "A1", "role": "value", "group": "G1"},
                {"title": "A2", "role": "value", "group": "G1"},
                {"title": "A1", "role": "value", "group": "G2"},
                {"title": "A2", "role": "value", "group": "G2"},
            ],
        )
        allowed = client.post(f"/api/tables/{table['id']}/analyses/two-way-anova")
        assert allowed.status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        denied = client.post(f"/api/tables/{table['id']}/analyses/two-way-anova")
        assert denied.status_code == 404
        assert client.post("/api/tables/9999/analyses/two-way-anova").status_code == 404


def test_fisher_lsd_endpoint_defaults_grouped_validation_and_recompute(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            name="Fisher LSD groups",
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

        no_body = client.post(f"/api/tables/{table['id']}/analyses/fisher-lsd")
        assert no_body.status_code == 200
        default_result = no_body.json()
        assert default_result["table_id"] == table["id"]
        assert default_result["table_name"] == "Fisher LSD groups"
        assert default_result["kind"] == "column"
        assert default_result["params"] == {"alpha": 0.05, "confidence_level": 0.95}
        assert default_result["groups"] == [
            {"group_index": 0, "title": "Low", "column_indices": [0]},
            {"group_index": 1, "title": "Mid", "column_indices": [1]},
            {"group_index": 2, "title": "High", "column_indices": [2]},
        ]
        assert [g["n"] for g in default_result["group_summaries"]] == [4, 4, 4]
        assert [g["mean"] for g in default_result["group_summaries"]] == [
            pytest.approx(2.5),
            pytest.approx(6.5),
            pytest.approx(10.5),
        ]
        assert [g["variance"] for g in default_result["group_summaries"]] == [
            pytest.approx(5.0 / 3.0)
        ] * 3
        assert default_result["homogeneity"]["available"] is True
        assert len(default_result["comparisons"]) == 3
        first, second, third = default_result["comparisons"]
        assert (first["group_a_title"], first["group_b_title"]) == ("Low", "Mid")
        assert (second["group_a_title"], second["group_b_title"]) == ("Low", "High")
        assert (third["group_a_title"], third["group_b_title"]) == ("Mid", "High")
        assert first["available"] is True
        assert first["mean_difference"] == pytest.approx(-4.0)
        se = (5.0 / 3.0 * (1.0 / 4.0 + 1.0 / 4.0)) ** 0.5
        assert first["standard_error"] == pytest.approx(se)
        assert first["t_statistic"] == pytest.approx(-4.0 / se)
        assert first["df"] == pytest.approx(9.0)
        assert first["t_critical"] > 2.0
        assert 0.0 < first["p_value"] < 0.05
        assert first["rejected"] is True
        assert first["ci_lower"] < first["mean_difference"] < first["ci_upper"]
        assert default_result["checks"]
        assert "Fisher LSD" in default_result["summary"]
        assert "pooled" in default_result["summary"]

        explicit = client.post(
            f"/api/tables/{table['id']}/analyses/fisher-lsd",
            json={"alpha": 0.001, "confidence_level": 0.90},
        )
        assert explicit.status_code == 200
        explicit_result = explicit.json()
        assert explicit_result["params"] == {"alpha": 0.001, "confidence_level": 0.90}
        explicit_first = explicit_result["comparisons"][0]
        assert explicit_first["p_value"] == pytest.approx(first["p_value"])
        assert explicit_first["t_critical"] < first["t_critical"]
        assert explicit_first["rejected"] is False

        for payload in (
            {"alpha": 0.0},
            {"alpha": 1.0},
            {"confidence_level": 0.0},
            {"confidence_level": 1.0},
        ):
            invalid = client.post(f"/api/tables/{table['id']}/analyses/fisher-lsd", json=payload)
            assert invalid.status_code == 422, payload

        grouped = _create_table(
            client,
            project_id,
            name="Grouped Fisher LSD",
            kind="grouped",
            rows=[["1", "2", "10"], ["3", "4", "11"], ["5", "6", "12"]],
            columns=[
                {"title": "A1", "role": "value", "group": "Set A"},
                {"title": "A2", "role": "value", "group": "Set A"},
                {"title": "B1", "role": "value", "group": "Set B"},
            ],
        )
        pooled = client.post(f"/api/tables/{grouped['id']}/analyses/fisher-lsd")
        assert pooled.status_code == 200
        pooled_result = pooled.json()
        assert pooled_result["kind"] == "grouped"
        assert pooled_result["groups"][0]["column_indices"] == [0, 1]
        assert [g["n"] for g in pooled_result["group_summaries"]] == [6, 3]
        assert len(pooled_result["comparisons"]) == 1
        pooled_comp = pooled_result["comparisons"][0]
        assert (pooled_comp["group_a_title"], pooled_comp["group_b_title"]) == (
            "Set A",
            "Set B",
        )
        assert pooled_comp["mean_difference"] == pytest.approx(-7.5)
        pooled_mse = (5 * 3.5 + 2 * 1.0) / 7.0
        pooled_se = (pooled_mse * (1.0 / 6.0 + 1.0 / 3.0)) ** 0.5
        assert pooled_comp["standard_error"] == pytest.approx(pooled_se)
        assert pooled_comp["t_statistic"] == pytest.approx(-7.5 / pooled_se)
        assert pooled_comp["p_value"] < 0.05
        assert pooled_comp["rejected"] is True
        assert pooled_comp["t_critical"] > 2.0

        single = _create_table(
            client,
            project_id,
            name="Single column",
            rows=[["1"], ["2"], ["3"]],
        )
        too_few = client.post(f"/api/tables/{single['id']}/analyses/fisher-lsd")
        assert too_few.status_code == 422
        assert "At least two groups" in too_few.json()["detail"]

        first_p = first["p_value"]
        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 0, "col": 1, "value": "50"}]},
        )
        assert edited.status_code == 200
        second_result = client.post(f"/api/tables/{table['id']}/analyses/fisher-lsd").json()
        assert second_result["comparisons"][0]["p_value"] != pytest.approx(first_p)

        xy = client.post(
            f"/api/projects/{project_id}/tables", json={"name": "XY", "kind": "xy"}
        ).json()
        wrong_kind = client.post(f"/api/tables/{xy['id']}/analyses/fisher-lsd")
        assert wrong_kind.status_code == 422
        assert "Column and Grouped" in wrong_kind.json()["detail"]


def test_fisher_lsd_endpoint_owner_scoping(app_factory) -> None:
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
        allowed = client.post(f"/api/tables/{table['id']}/analyses/fisher-lsd")
        assert allowed.status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        denied = client.post(f"/api/tables/{table['id']}/analyses/fisher-lsd")
        assert denied.status_code == 404
        assert client.post("/api/tables/9999/analyses/fisher-lsd").status_code == 404


def test_holm_sidak_endpoint_defaults_grouped_validation_and_recompute(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            name="Holm-Sidak groups",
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

        no_body = client.post(f"/api/tables/{table['id']}/analyses/holm-sidak")
        assert no_body.status_code == 200
        default_result = no_body.json()
        assert default_result["table_id"] == table["id"]
        assert default_result["table_name"] == "Holm-Sidak groups"
        assert default_result["kind"] == "column"
        assert default_result["params"] == {"alpha": 0.05, "confidence_level": 0.95}
        assert len(default_result["comparisons"]) == 3
        first = default_result["comparisons"][0]
        assert first["available"] is True
        assert first["mean_difference"] == pytest.approx(-4.0)
        assert first["df"] == pytest.approx(6.0)
        assert first["t_critical"] > 2.0
        assert 0.0 < first["p_value"] < 0.05
        assert first["rejected"] is True
        assert first["ci_lower"] < first["mean_difference"] < first["ci_upper"]
        assert "Holm-Sidak" in default_result["summary"]

        explicit = client.post(
            f"/api/tables/{table['id']}/analyses/holm-sidak",
            json={"alpha": 0.001, "confidence_level": 0.90},
        )
        assert explicit.status_code == 200
        explicit_result = explicit.json()
        assert explicit_result["params"] == {"alpha": 0.001, "confidence_level": 0.90}
        explicit_first = explicit_result["comparisons"][0]
        assert explicit_first["t_critical"] < first["t_critical"]
        assert explicit_first["rejected"] is False

        for payload in (
            {"alpha": 0.0},
            {"alpha": 1.0},
            {"confidence_level": 0.0},
            {"confidence_level": 1.0},
        ):
            invalid = client.post(f"/api/tables/{table['id']}/analyses/holm-sidak", json=payload)
            assert invalid.status_code == 422, payload

        grouped = _create_table(
            client,
            project_id,
            name="Grouped Holm-Sidak",
            kind="grouped",
            rows=[["1", "2", "10"], ["3", "4", "11"], ["5", "6", "12"]],
            columns=[
                {"title": "A1", "role": "value", "group": "Set A"},
                {"title": "A2", "role": "value", "group": "Set A"},
                {"title": "B1", "role": "value", "group": "Set B"},
            ],
        )
        pooled = client.post(f"/api/tables/{grouped['id']}/analyses/holm-sidak")
        assert pooled.status_code == 200
        pooled_result = pooled.json()
        assert pooled_result["kind"] == "grouped"
        assert len(pooled_result["comparisons"]) == 1
        pooled_comp = pooled_result["comparisons"][0]
        assert pooled_comp["available"] is True
        assert pooled_comp["mean_difference"] == pytest.approx(-7.5)
        assert pooled_comp["p_value"] < 0.05
        assert pooled_comp["rejected"] is True

        single = _create_table(
            client,
            project_id,
            name="Single column",
            rows=[["1"], ["2"], ["3"]],
        )
        too_few = client.post(f"/api/tables/{single['id']}/analyses/holm-sidak")
        assert too_few.status_code == 422
        assert "At least two groups" in too_few.json()["detail"]

        xy = client.post(
            f"/api/projects/{project_id}/tables", json={"name": "XY", "kind": "xy"}
        ).json()
        wrong_kind = client.post(f"/api/tables/{xy['id']}/analyses/holm-sidak")
        assert wrong_kind.status_code == 422
        assert "Column and Grouped" in wrong_kind.json()["detail"]


def test_holm_sidak_endpoint_owner_scoping(app_factory) -> None:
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
        allowed = client.post(f"/api/tables/{table['id']}/analyses/holm-sidak")
        assert allowed.status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        denied = client.post(f"/api/tables/{table['id']}/analyses/holm-sidak")
        assert denied.status_code == 404
        assert client.post("/api/tables/9999/analyses/holm-sidak").status_code == 404


def test_repeated_measures_mixed_model_endpoint_defaults_validation_and_recompute(
    app_factory,
) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            name="Mixed model",
            kind="grouped",
            rows=[
                ["1", "2", "4"],
                ["2", "4", "5"],
                ["3", "5", "8"],
                ["4", "8", "9"],
            ],
            columns=[
                {"title": "Low", "role": "value", "group": "Condition A"},
                {"title": "Mid", "role": "value", "group": "Condition B"},
                {"title": "High", "role": "value", "group": "Condition C"},
            ],
        )

        no_body = client.post(f"/api/tables/{table['id']}/analyses/repeated-measures-mixed-model")
        assert no_body.status_code == 200
        default_result = no_body.json()
        assert default_result["table_id"] == table["id"]
        assert default_result["table_name"] == "Mixed model"
        assert default_result["kind"] == "grouped"
        assert default_result["params"] == {"alpha": 0.05, "adjustment": "holm"}
        assert default_result["groups"] == [
            {"group_index": 0, "title": "Condition A", "column_index": 0},
            {"group_index": 1, "title": "Condition B", "column_index": 1},
            {"group_index": 2, "title": "Condition C", "column_index": 2},
        ]
        assert default_result["likelihood_ratio"]["available"] is True
        assert default_result["residuals"]
        assert all(
            residual["conditional_residual"] is not None for residual in default_result["residuals"]
        )
        assert default_result["subject_random_effects"]
        assert len(default_result["subject_random_effects"]) == default_result["rows"]["subjects"]
        assert default_result["residual_normality"]["available"] is True
        assert default_result["residual_homogeneity"]["available"] is True
        assert len(default_result["missingness_by_subject"]) == default_result["rows"]["subjects"]
        assert len(default_result["missingness_by_condition"]) == len(default_result["groups"])
        assert default_result["missingness_patterns"]
        assert default_result["influence"]
        assert default_result["residual_plot"]["data"]
        assert default_result["checks"]
        assert "mixed model" in default_result["summary"]

        explicit = client.post(
            f"/api/tables/{table['id']}/analyses/repeated-measures-mixed-model",
            json={"alpha": 0.01},
        )
        assert explicit.status_code == 200
        assert explicit.json()["params"] == {"alpha": 0.01, "adjustment": "holm"}

        for payload in (
            {"alpha": 0.0},
            {"alpha": 1.0},
            {"adjustment": "tukey"},
        ):
            invalid = client.post(
                f"/api/tables/{table['id']}/analyses/repeated-measures-mixed-model",
                json=payload,
            )
            assert invalid.status_code == 422, payload

        pooled = _create_table(
            client,
            project_id,
            name="Pooled mixed",
            kind="grouped",
            rows=[["1", "2", "10"], ["3", "4", "11"], ["5", "6", "12"], ["7", "8", "13"]],
            columns=[
                {"title": "A1", "role": "value", "group": "Set A"},
                {"title": "A2", "role": "value", "group": "Set A"},
                {"title": "B1", "role": "value", "group": "Set B"},
            ],
        )
        pooled_response = client.post(
            f"/api/tables/{pooled['id']}/analyses/repeated-measures-mixed-model"
        )
        assert pooled_response.status_code == 422
        assert "one column" in pooled_response.json()["detail"]

        single = _create_table(client, project_id, name="Single column", rows=[["1"], ["2"], ["3"]])
        wrong_kind = client.post(
            f"/api/tables/{single['id']}/analyses/repeated-measures-mixed-model"
        )
        assert wrong_kind.status_code == 422
        assert "Grouped tables only" in wrong_kind.json()["detail"]

        first = default_result["likelihood_ratio"]["statistic"]
        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 0, "col": 1, "value": "0"}]},
        )
        assert edited.status_code == 200
        second = client.post(
            f"/api/tables/{table['id']}/analyses/repeated-measures-mixed-model"
        ).json()
        assert second["likelihood_ratio"]["statistic"] != pytest.approx(first)

        xy = client.post(
            f"/api/projects/{project_id}/tables", json={"name": "XY", "kind": "xy"}
        ).json()
        xy_response = client.post(f"/api/tables/{xy['id']}/analyses/repeated-measures-mixed-model")
        assert xy_response.status_code == 422
        assert "Grouped tables only" in xy_response.json()["detail"]


def test_repeated_measures_mixed_model_endpoint_owner_scoping(app_factory) -> None:
    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client, "Alice")
        table = _create_table(
            client,
            project_id,
            kind="grouped",
            rows=[["1", "2", "4"], ["2", "4", "5"], ["3", "5", "8"], ["4", "8", "9"]],
            columns=[
                {"title": "A", "role": "value", "group": "G1"},
                {"title": "B", "role": "value", "group": "G2"},
                {"title": "C", "role": "value", "group": "G3"},
            ],
        )
        allowed = client.post(f"/api/tables/{table['id']}/analyses/repeated-measures-mixed-model")
        assert allowed.status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        denied = client.post(f"/api/tables/{table['id']}/analyses/repeated-measures-mixed-model")
        assert denied.status_code == 404
        assert (
            client.post("/api/tables/9999/analyses/repeated-measures-mixed-model").status_code
            == 404
        )


def test_simple_linear_regression_endpoint(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            kind="xy",
            columns=[
                {"title": "X", "role": "x", "group": None},
                {"title": "Y", "role": "y", "group": None},
            ],
            rows=[["1", "2"], ["2", "4"], ["3", "5"], ["4", "7"], ["5", "8"]],
        )
        response = client.post(
            f"/api/tables/{table['id']}/analyses/simple-linear-regression",
            json={"confidence_level": 0.95, "predict_x": 2.5},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["x_column_index"] == 0
        assert data["y_results"][0]["n_pairs"] == 5
        assert data["y_results"][0]["regression"]["available"] is True
        assert data["params"]["predict_x"] == 2.5
        assert data["y_results"][0]["lack_of_fit"]["available"] is False
        influence = data["y_results"][0]["influence"]
        assert influence["available"] is True
        assert influence["standardized_residual_threshold"] == 2.0
        assert influence["cooks_distance_threshold"] is not None
        assert "No pairs are flagged." in influence["note"]
        assert len(influence["points"]) == 5
        assert all(point["leverage"] is not None for point in influence["points"])
        assert all(point["standardized_residual"] is not None for point in influence["points"])
        assert all(point["cooks_distance"] is not None for point in influence["points"])
        assert all(point["standardized_residual_flagged"] is False for point in influence["points"])
        assert all(point["cooks_distance_flagged"] is False for point in influence["points"])
        residual_points = data["y_results"][0]["residual_points"]
        assert len(residual_points) == 5
        assert all(point["standardized_residual"] is not None for point in residual_points)
        assert data["residual_plot"] is not None
        assert data["residual_plot"]["layout"]["title"]["text"] == (
            "Residuals: simple linear regression"
        )
        assert len(data["residual_plot"]["data"]) == 4
        assert len(data["residual_plot"]["layout"]["annotations"]) == 4
        prediction = data["y_results"][0]["prediction"]
        assert prediction["available"] is True
        assert prediction["x"] == 2.5
        assert (
            prediction["confidence_lower"] < prediction["fitted"] < prediction["confidence_upper"]
        )
        assert prediction["prediction_lower"] < prediction["confidence_lower"]
        assert prediction["prediction_upper"] > prediction["confidence_upper"]

        wrong = client.post(
            f"/api/tables/{table['id']}/analyses/simple-linear-regression",
            json={"confidence_level": 1.0},
        )
        assert wrong.status_code == 422

        non_xy = _create_table(
            client,
            project_id,
            kind="column",
            columns=[{"title": "A", "role": "value", "group": None}],
            rows=[["1"], ["2"]],
        )
        non_xy_response = client.post(
            f"/api/tables/{non_xy['id']}/analyses/simple-linear-regression"
        )
        assert non_xy_response.status_code == 422


def test_multiple_linear_regression_endpoint(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            kind="xy",
            columns=[
                {"title": "Dose", "role": "x", "group": None},
                {"title": "Time", "role": "x", "group": None},
                {"title": "Response", "role": "y", "group": None},
            ],
            rows=[
                ["1", "2", "3.2"],
                ["2", "1", "5.1"],
                ["3", "4", "6.8"],
                ["4", "3", "8.9"],
                ["5", "6", "9.4"],
                ["6", "5", "12.1"],
                ["7", "8", "13.0"],
                ["8", "7", "15.9"],
                ["9", "10", "16.2"],
                ["10", "9", "19.4"],
            ],
        )
        response = client.post(
            f"/api/tables/{table['id']}/analyses/multiple-linear-regression",
            json={"confidence_level": 0.9, "alpha": 0.01},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["params"] == {"confidence_level": 0.9, "alpha": 0.01}
        assert data["x_column_indices"] == [0, 1]
        assert data["x_column_titles"] == ["Dose", "Time"]
        result = data["y_results"][0]
        assert result["column_index"] == 2
        assert result["title"] == "Response"
        assert result["n_rows"] == 10
        regression = result["regression"]
        assert regression["available"] is True
        assert regression["predictor_count"] == 2
        assert regression["residual_degrees_of_freedom"] == 7
        assert [coef["term"] for coef in regression["coefficients"]] == [
            "Intercept",
            "Dose",
            "Time",
        ]
        assert all(
            coef["ci_lower"] < coef["estimate"] < coef["ci_upper"]
            for coef in regression["coefficients"]
        )
        assert regression["vif_threshold"] == 5.0
        assert regression["coefficients"][0]["vif"] is None
        assert all(
            coef["vif"] is not None and coef["vif"] > 1.0 for coef in regression["coefficients"][1:]
        )
        assert len(result["diagnostics"]["residuals"]) == 10
        assert len(result["residual_points"]) == 10
        assert all(0.0 < point["leverage"] < 1.0 for point in result["residual_points"])
        assert result["residual_points"][0]["standardized_residual"] is not None
        assert all(
            point["cooks_distance"] is not None and point["cooks_distance"] >= 0.0
            for point in result["residual_points"]
        )
        assert all(
            isinstance(point["standardized_residual_flagged"], bool)
            and isinstance(point["cooks_distance_flagged"], bool)
            for point in result["residual_points"]
        )
        influence = result["influence"]
        assert influence["available"] is True
        assert influence["standardized_residual_threshold"] == 2.0
        assert influence["cooks_distance_threshold"] > 0.0
        assert "Pairs are flagged" in influence["note"]
        residual_plot = data["residual_plot"]
        assert residual_plot is not None
        assert residual_plot["layout"]["title"]["text"] == ("Residuals: multiple linear regression")
        assert len(residual_plot["data"]) == 4
        assert [annotation["text"] for annotation in residual_plot["layout"]["annotations"]] == [
            "Response<br>residual vs leverage",
            "Response<br>residual vs fitted",
            "Response<br>residual vs order",
            "Response<br>normal Q-Q",
        ]
        assert residual_plot["layout"]["xaxis"]["title"]["text"] == "Leverage"
        assert residual_plot["data"][0]["x"] == pytest.approx(
            [point["leverage"] for point in result["residual_points"]]
        )
        checks = {check["name"]: check for check in data["checks"]}
        assert "Response: residual normality" in checks
        assert "Response: residual independence" in checks
        assert "Response: predictor collinearity" in checks
        assert "VIF" in checks["Response: predictor collinearity"]["detail"]
        assert "alpha = 0.01" in checks["Response: residual normality"]["detail"]

        original_coefficient = regression["coefficients"][1]["estimate"]
        updated = client.patch(
            f"/api/tables/{table['id']}",
            json={
                "rows": [
                    ["1", "2", "3.2"],
                    ["2", "1", "5.1"],
                    ["3", "4", "6.8"],
                    ["4", "3", "8.9"],
                    ["5", "6", "9.4"],
                    ["6", "5", "12.1"],
                    ["7", "8", "13.0"],
                    ["8", "7", "15.9"],
                    ["9", "10", "16.2"],
                    ["10", "9", "30.0"],
                ]
            },
        )
        assert updated.status_code == 200
        recomputed = client.post(f"/api/tables/{table['id']}/analyses/multiple-linear-regression")
        assert recomputed.status_code == 200
        assert (
            recomputed.json()["y_results"][0]["regression"]["coefficients"][1]["estimate"]
            != original_coefficient
        )

        wrong = client.post(
            f"/api/tables/{table['id']}/analyses/multiple-linear-regression",
            json={"confidence_level": 1.0},
        )
        assert wrong.status_code == 422

        single_x = _create_table(
            client,
            project_id,
            kind="xy",
            columns=[
                {"title": "X", "role": "x", "group": None},
                {"title": "Y", "role": "y", "group": None},
            ],
            rows=[["1", "2"], ["2", "4"], ["3", "6"]],
        )
        single_x_response = client.post(
            f"/api/tables/{single_x['id']}/analyses/multiple-linear-regression"
        )
        assert single_x_response.status_code == 422

        non_xy = _create_table(
            client,
            project_id,
            kind="column",
            columns=[{"title": "A", "role": "value", "group": None}],
            rows=[["1"], ["2"]],
        )
        non_xy_response = client.post(
            f"/api/tables/{non_xy['id']}/analyses/multiple-linear-regression"
        )
        assert non_xy_response.status_code == 422


def test_nonlinear_regression_endpoint(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            kind="xy",
            columns=[
                {"title": "Time", "role": "x", "group": None},
                {"title": "Signal", "role": "y", "group": None},
            ],
            rows=[
                ["0", "10.0"],
                ["1", "7.0"],
                ["2", "5.3"],
                ["3", "4.0"],
                ["4", "3.4"],
                ["5", "2.8"],
                ["6", "2.6"],
                ["7", "2.3"],
                ["8", "2.3"],
            ],
        )
        response = client.post(
            f"/api/tables/{table['id']}/analyses/nonlinear-regression",
            json={"equation": "one_phase_decay", "confidence_level": 0.9, "alpha": 0.01},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["params"] == {
            "equation": "one_phase_decay",
            "confidence_level": 0.9,
            "alpha": 0.01,
            "initial_values": None,
            "fixed_values": None,
            "bounds": None,
            "shared_parameters": None,
            "interpolation_y": None,
            "weight_by": "none",
            "ci_method": "wald",
            "robust_method": "none",
            "rout_q": 0.01,
            "custom_equation": None,
        }
        assert data["x_column_index"] == 0
        assert data["x_column_title"] == "Time"
        result = data["y_results"][0]
        assert result["title"] == "Signal"
        assert result["n_pairs"] == 9
        assert result["weighted_out_pairs"] == 0
        fit = result["fit"]
        assert fit["available"] is True
        assert fit["equation_label"] == "one-phase decay"
        assert fit["parameter_count"] == 3
        assert fit["residual_degrees_of_freedom"] == 6
        assert [param["name"] for param in fit["parameters"]] == [
            "Plateau",
            "Span",
            "k",
        ]
        assert set(fit["initial_values"]) == {"Plateau", "Span", "k"}
        assert all(
            param["ci_lower"] < param["estimate"] < param["ci_upper"] for param in fit["parameters"]
        )
        assert len(fit["curve"]) == 100
        assert len(fit["confidence_band"]) == 100
        assert len(fit["prediction_band"]) == 100
        mid = len(fit["confidence_band"]) // 2
        assert fit["prediction_band"][mid]["lower"] < fit["confidence_band"][mid]["lower"]
        assert fit["prediction_band"][mid]["upper"] > fit["confidence_band"][mid]["upper"]
        assert len(fit["residual_points"]) == 9
        assert fit["interpolations"] == []
        assert len(result["diagnostics"]["residuals"]) == 9
        checks = {check["name"]: check for check in data["checks"]}
        assert "Signal: residual normality" in checks
        assert "Signal: residual independence" in checks
        assert "alpha = 0.01" in checks["Signal: residual normality"]["detail"]
        assert "one-phase decay" in data["summary"]
        assert data["residual_plot"] is not None
        assert data["residual_plot"]["layout"]["title"]["text"] == "Residuals: one-phase decay"
        assert len(data["residual_plot"]["data"]) == 4

        interpolated = client.post(
            f"/api/tables/{table['id']}/analyses/nonlinear-regression",
            json={"equation": "one_phase_decay", "interpolation_y": [4.5]},
        )
        assert interpolated.status_code == 200
        interpolated_data = interpolated.json()
        assert interpolated_data["params"]["interpolation_y"] == [4.5]
        points = interpolated_data["y_results"][0]["fit"]["interpolations"]
        assert len(points) == 1
        assert points[0]["target_y"] == 4.5
        assert 0.0 < points[0]["x"] < 8.0
        assert points[0]["ci_lower"] < points[0]["x"] < points[0]["ci_upper"]

        profiled = client.post(
            f"/api/tables/{table['id']}/analyses/nonlinear-regression",
            json={"equation": "one_phase_decay", "ci_method": "profile"},
        )
        assert profiled.status_code == 200
        profiled_data = profiled.json()
        assert profiled_data["params"]["ci_method"] == "profile"
        assert all(
            param["ci_lower"] < param["estimate"] < param["ci_upper"]
            for param in profiled_data["y_results"][0]["fit"]["parameters"]
        )
        invalid_ci = client.post(
            f"/api/tables/{table['id']}/analyses/nonlinear-regression",
            json={"equation": "one_phase_decay", "ci_method": "bootstrap"},
        )
        assert invalid_ci.status_code == 422

        robust = client.post(
            f"/api/tables/{table['id']}/analyses/nonlinear-regression",
            json={
                "equation": "one_phase_decay",
                "robust_method": "rout",
                "rout_q": 0.05,
            },
        )
        assert robust.status_code == 200
        robust_data = robust.json()
        assert robust_data["params"]["robust_method"] == "rout"
        assert robust_data["params"]["rout_q"] == 0.05
        robust_fit = robust_data["y_results"][0]["fit"]
        assert robust_fit["available"] is True
        assert robust_fit["rout"] is not None
        assert robust_fit["rout"]["q"] == 0.05
        assert len(robust_fit["rout"]["points"]) == 9
        bad_q = client.post(
            f"/api/tables/{table['id']}/analyses/nonlinear-regression",
            json={"equation": "one_phase_decay", "robust_method": "rout", "rout_q": 0},
        )
        assert bad_q.status_code == 422
        weighted_robust = client.post(
            f"/api/tables/{table['id']}/analyses/nonlinear-regression",
            json={
                "equation": "one_phase_decay",
                "robust_method": "rout",
                "weight_by": "inverse_y_squared",
            },
        )
        assert weighted_robust.status_code == 422

        weighted = client.post(
            f"/api/tables/{table['id']}/analyses/nonlinear-regression",
            json={"equation": "one_phase_decay", "weight_by": "inverse_y_squared"},
        )
        assert weighted.status_code == 200
        weighted_data = weighted.json()
        assert weighted_data["params"]["weight_by"] == "inverse_y_squared"
        assert weighted_data["y_results"][0]["weighted_out_pairs"] == 0
        assert weighted_data["y_results"][0]["fit"]["available"] is True
        assert weighted_data["y_results"][0]["fit"]["prediction_band"] == []
        assert (
            "Prediction bands are not available for weighted fits"
            in (weighted_data["y_results"][0]["fit"]["note"])
        )

        explicit = client.post(
            f"/api/tables/{table['id']}/analyses/nonlinear-regression",
            json={
                "equation": "one_phase_decay",
                "initial_values": {"Plateau": 2.0, "Span": 8.0, "k": 0.4},
            },
        )
        assert explicit.status_code == 200
        assert explicit.json()["y_results"][0]["fit"]["initial_values"] == {
            "Plateau": 2.0,
            "Span": 8.0,
            "k": 0.4,
        }

        constrained = client.post(
            f"/api/tables/{table['id']}/analyses/nonlinear-regression",
            json={
                "equation": "one_phase_decay",
                "fixed_values": {"Plateau": 2.0},
                "bounds": {"Span": {"lower": 1.0, "upper": 20.0}},
                "initial_values": {"Span": 8.0, "k": 0.4},
            },
        )
        assert constrained.status_code == 200
        constrained_data = constrained.json()
        assert constrained_data["params"]["fixed_values"] == {"Plateau": 2.0}
        assert constrained_data["params"]["bounds"] == {"Span": {"lower": 1.0, "upper": 20.0}}
        constrained_fit = constrained_data["y_results"][0]["fit"]
        assert constrained_fit["parameter_count"] == 3
        assert constrained_fit["fitted_parameter_count"] == 2
        assert constrained_fit["residual_degrees_of_freedom"] == 7
        assert constrained_fit["parameters"][0]["fixed"] is True
        assert constrained_fit["parameters"][0]["estimate"] == 2.0
        assert constrained_fit["parameters"][0]["standard_error"] is None
        assert constrained_fit["parameters"][1]["fixed"] is False
        assert constrained_fit["initial_values"] == {
            "Plateau": 2.0,
            "Span": 8.0,
            "k": 0.4,
        }

        automatic_outside = client.post(
            f"/api/tables/{table['id']}/analyses/nonlinear-regression",
            json={
                "equation": "one_phase_decay",
                "bounds": {"Span": {"upper": 0.1}},
            },
        )
        assert automatic_outside.status_code == 200
        assert automatic_outside.json()["y_results"][0]["fit"]["available"] is False
        assert (
            "outside the parameter bounds"
            in automatic_outside.json()["y_results"][0]["fit"]["note"]
        )

        original_plateau = fit["parameters"][0]["estimate"]
        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 0, "col": 1, "value": "20.0"}]},
        )
        assert edited.status_code == 200
        recomputed = client.post(
            f"/api/tables/{table['id']}/analyses/nonlinear-regression",
            json={"equation": "one_phase_decay"},
        ).json()
        assert recomputed["y_results"][0]["fit"]["parameters"][0]["estimate"] != original_plateau

        for payload in (
            {"equation": "unknown"},
            {"confidence_level": 1.0},
            {"alpha": 0.0},
            {"equation": "linear", "initial_values": {"Intercept": 0.0}},
            {"equation": "linear", "fixed_values": {"Bad": 1.0}},
            {"equation": "linear", "bounds": {"Bad": {"lower": 1.0}}},
            {"equation": "linear", "bounds": {"Slope": {"lower": 2.0, "upper": 1.0}}},
            {
                "equation": "linear",
                "fixed_values": {"Slope": 2.0},
                "bounds": {"Slope": {"lower": 1.0}},
            },
            {
                "equation": "linear",
                "fixed_values": {"Slope": 2.0},
                "initial_values": {"Intercept": 0.0, "Slope": 2.0},
            },
            {
                "equation": "linear",
                "bounds": {"Slope": {"lower": 1.0, "upper": 2.0}},
                "initial_values": {"Intercept": 0.0, "Slope": 3.0},
            },
            {"equation": "linear", "interpolation_y": [1.0] * 21},
            {"equation": "linear", "interpolation_y": ["a"]},
            {"equation": "linear", "weight_by": "bad"},
        ):
            invalid = client.post(
                f"/api/tables/{table['id']}/analyses/nonlinear-regression",
                json=payload,
            )
            assert invalid.status_code == 422, payload

        non_xy = _create_table(
            client,
            project_id,
            kind="column",
            columns=[{"title": "A", "role": "value", "group": None}],
            rows=[["1"], ["2"]],
        )
        non_xy_response = client.post(f"/api/tables/{non_xy['id']}/analyses/nonlinear-regression")
        assert non_xy_response.status_code == 422


def test_nonlinear_regression_custom_equation_endpoint(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            kind="xy",
            columns=[
                {"title": "X", "role": "x", "group": None},
                {"title": "Y", "role": "y", "group": None},
            ],
            rows=[[str(x), f"{2.0 + 1.5 * x + (0.1 if x % 2 else -0.1):.4f}"] for x in range(1, 8)],
        )
        custom = {"expression": "a + b * X", "parameters": ["a", "b"]}
        response = client.post(
            f"/api/tables/{table['id']}/analyses/nonlinear-regression",
            json={
                "equation": "custom",
                "custom_equation": custom,
                "initial_values": {"a": 0.0, "b": 1.0},
                "weight_by": "inverse_y_squared",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data["params"]["equation"] == "custom"
        assert data["params"]["custom_equation"] == custom
        fit = data["y_results"][0]["fit"]
        assert fit["available"] is True
        assert fit["equation"] == "custom"
        assert fit["equation_label"] == "user-defined equation"
        assert fit["formula"] == "Y = a + b * X"
        assert [param["name"] for param in fit["parameters"]] == ["a", "b"]
        base = {
            "equation": "custom",
            "custom_equation": custom,
            "initial_values": {"a": 0.0, "b": 1.0},
        }
        invalid_expression = client.post(
            f"/api/tables/{table['id']}/analyses/nonlinear-regression",
            json={**base, "custom_equation": {"expression": "a + gamma(X)", "parameters": ["a"]}},
        )
        assert invalid_expression.status_code == 422
        missing_start = client.post(
            f"/api/tables/{table['id']}/analyses/nonlinear-regression",
            json={"equation": "custom", "custom_equation": custom},
        )
        assert missing_start.status_code == 422
        profiled = client.post(
            f"/api/tables/{table['id']}/analyses/nonlinear-regression",
            json={**base, "ci_method": "profile"},
        )
        assert profiled.status_code == 200
        profiled_data = profiled.json()
        assert profiled_data["params"]["ci_method"] == "profile"
        assert all(
            param["ci_lower"] < param["estimate"] < param["ci_upper"]
            for param in profiled_data["y_results"][0]["fit"]["parameters"]
        )
        interpolated = client.post(
            f"/api/tables/{table['id']}/analyses/nonlinear-regression",
            json={**base, "interpolation_y": [5.5]},
        )
        assert interpolated.status_code == 200
        interpolated_data = interpolated.json()
        assert interpolated_data["params"]["interpolation_y"] == [5.5]
        points = interpolated_data["y_results"][0]["fit"]["interpolations"]
        assert len(points) == 1
        assert points[0]["target_y"] == 5.5
        assert 1.0 < points[0]["x"] < 7.0
        assert points[0]["ci_lower"] is not None
        assert points[0]["ci_upper"] is not None
        assert points[0]["ci_lower"] < points[0]["x"] < points[0]["ci_upper"]
        robust = client.post(
            f"/api/tables/{table['id']}/analyses/nonlinear-regression",
            json={**base, "robust_method": "rout", "rout_q": 0.05},
        )
        assert robust.status_code == 200
        robust_data = robust.json()
        assert robust_data["params"]["robust_method"] == "rout"
        assert robust_data["params"]["rout_q"] == 0.05
        robust_fit = robust_data["y_results"][0]["fit"]
        assert robust_fit["available"] is True
        assert robust_fit["rout"] is not None
        assert robust_fit["rout"]["q"] == 0.05
        assert robust_fit["rout"]["outlier_count"] == 0
        assert len(robust_fit["rout"]["points"]) == 7
        single_shared = client.post(
            f"/api/tables/{table['id']}/analyses/nonlinear-regression",
            json={**base, "shared_parameters": ["b"]},
        )
        assert single_shared.status_code == 422
        assert "at least two Y columns" in single_shared.json()["detail"]
        comparison = client.post(
            f"/api/tables/{table['id']}/analyses/nonlinear-model-comparison",
            json={
                "model_a": {"equation": "custom"},
                "model_b": {"equation": "linear"},
            },
        )
        assert comparison.status_code == 422


def test_nonlinear_regression_custom_global_endpoint(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            kind="xy",
            columns=[
                {"title": "X", "role": "x", "group": None},
                {"title": "Y1", "role": "y", "group": None},
                {"title": "Y2", "role": "y", "group": None},
            ],
            rows=[
                [
                    str(x),
                    f"{2.0 + 1.5 * x + (0.08 if x % 2 else -0.08):.5f}",
                    f"{4.0 + 1.5 * x + (-0.06 if x % 2 else 0.06):.5f}",
                ]
                for x in range(1, 8)
            ],
        )
        custom = {"expression": "a + b * X", "parameters": ["a", "b"]}
        payload = {
            "equation": "custom",
            "custom_equation": custom,
            "initial_values": {"a": 0.0, "b": 1.0},
            "shared_parameters": ["b"],
        }
        response = client.post(
            f"/api/tables/{table['id']}/analyses/nonlinear-regression",
            json=payload,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["params"]["custom_equation"] == custom
        assert data["params"]["shared_parameters"] == ["b"]
        assert data["y_results"] == []
        fit = data["global_fit"]
        assert fit["available"] is True
        assert fit["equation"] == "custom"
        assert fit["equation_label"] == "user-defined equation"
        assert fit["formula"] == "Y = a + b * X"
        assert [param["name"] for param in fit["parameters"]] == ["b"]
        assert [item["title"] for item in data["global_y_results"]] == ["Y1", "Y2"]
        assert [
            [param["name"] for param in item["parameters"]] for item in data["global_y_results"]
        ] == [["a"], ["a"]]
        assert len(data["global_y_results"][0]["curve"]) == 100
        assert "user-defined equation" in data["summary"]

        interpolated = client.post(
            f"/api/tables/{table['id']}/analyses/nonlinear-regression",
            json={**payload, "interpolation_y": [10.0]},
        )
        assert interpolated.status_code == 200
        interpolated_data = interpolated.json()
        assert interpolated_data["params"]["interpolation_y"] == [10.0]
        for y_result in interpolated_data["global_y_results"]:
            points = y_result["interpolations"]
            assert len(points) == 1
            assert points[0]["target_y"] == 10.0
            assert 1.0 < points[0]["x"] < 7.0
            assert points[0]["ci_lower"] is not None
            assert points[0]["ci_upper"] is not None
            assert points[0]["ci_lower"] < points[0]["x"] < points[0]["ci_upper"]

    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            kind="xy",
            columns=[
                {"title": "X", "role": "x", "group": None},
                {"title": "Control", "role": "y", "group": None},
                {"title": "Treated", "role": "y", "group": None},
            ],
            rows=[
                [
                    str(x),
                    f"{2.0 + 1.0 * x + (0.08 if x % 2 else -0.08):.4f}",
                    f"{2.0 + 2.0 * x + (0.12 if x % 2 else -0.12):.4f}",
                ]
                for x in range(1, 8)
            ],
        )
        response = client.post(
            f"/api/tables/{table['id']}/analyses/nonlinear-parameter-comparison",
            json={"equation": "linear", "parameter": "Slope", "confidence_level": 0.9},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["params"] == {
            "equation": "linear",
            "parameter": "Slope",
            "custom_equation": None,
            "initial_values": None,
            "fixed_values": None,
            "bounds": None,
            "confidence_level": 0.9,
            "alpha": 0.05,
        }
        assert data["x_column_index"] == 0
        assert data["x_column_title"] == "X"
        assert [dataset["title"] for dataset in data["datasets"]] == [
            "Control",
            "Treated",
        ]
        assert all(dataset["fit"]["available"] for dataset in data["datasets"])
        comparison = data["comparison"]
        assert comparison["available"] is True
        assert comparison["df"] == 10
        assert comparison["ci_lower"] < comparison["difference"] < comparison["ci_upper"]
        assert "Slope" in data["summary"]
        checks = {check["name"] for check in data["checks"]}
        assert checks == {
            "Control: residual normality",
            "Control: residual independence",
            "Treated: residual normality",
            "Treated: residual independence",
        }

        fixed_parameter = client.post(
            f"/api/tables/{table['id']}/analyses/nonlinear-parameter-comparison",
            json={
                "equation": "linear",
                "parameter": "Slope",
                "fixed_values": {"Slope": 1.0},
            },
        )
        assert fixed_parameter.status_code == 422
        wrong_table = _create_table(
            client,
            project_id,
            kind="xy",
            columns=[
                {"title": "X", "role": "x", "group": None},
                {"title": "Only", "role": "y", "group": None},
            ],
            rows=[["1", "2.0"], ["2", "3.0"], ["3", "4.0"]],
        )
        wrong_columns = client.post(
            f"/api/tables/{wrong_table['id']}/analyses/nonlinear-parameter-comparison",
            json={"equation": "linear", "parameter": "Slope"},
        )
        assert wrong_columns.status_code == 422


def test_nonlinear_parameter_comparison_custom_endpoint(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            kind="xy",
            columns=[
                {"title": "X", "role": "x", "group": None},
                {"title": "Control", "role": "y", "group": None},
                {"title": "Treated", "role": "y", "group": None},
            ],
            rows=[
                [
                    str(x),
                    f"{2.0 + 1.0 * x + (0.08 if x % 2 else -0.08):.4f}",
                    f"{2.0 + 2.0 * x + (0.12 if x % 2 else -0.12):.4f}",
                ]
                for x in range(1, 8)
            ],
        )
        custom = {"expression": "a + b * X", "parameters": ["a", "b"]}
        payload = {
            "equation": "custom",
            "parameter": "b",
            "custom_equation": custom,
            "initial_values": {"a": 2.0, "b": 1.0},
            "confidence_level": 0.95,
            "alpha": 0.05,
        }
        response = client.post(
            f"/api/tables/{table['id']}/analyses/nonlinear-parameter-comparison",
            json=payload,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["params"]["custom_equation"] == custom
        assert data["params"]["initial_values"] == {"a": 2.0, "b": 1.0}
        assert data["comparison"]["available"] is True
        for dataset in data["datasets"]:
            fit = dataset["fit"]
            assert fit["available"] is True
            assert fit["equation"] == "custom"
            assert fit["equation_label"] == "user-defined equation"
            assert fit["formula"] == "Y = a + b * X"
        assert "user-defined equation" in data["summary"]

        for invalid in (
            {
                "equation": "custom",
                "parameter": "b",
                "initial_values": {"a": 2.0, "b": 1.0},
            },
            {
                "equation": "custom",
                "parameter": "b",
                "custom_equation": custom,
            },
            {
                "equation": "custom",
                "parameter": "a",
                "custom_equation": {
                    "expression": "gamma(X) + a",
                    "parameters": ["a"],
                },
                "initial_values": {"a": 1.0},
            },
        ):
            rejected = client.post(
                f"/api/tables/{table['id']}/analyses/nonlinear-parameter-comparison",
                json=invalid,
            )
            assert rejected.status_code == 422, invalid


def test_nonlinear_regression_global_endpoint(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            kind="xy",
            columns=[
                {"title": "X", "role": "x", "group": None},
                {"title": "Y1", "role": "y", "group": None},
                {"title": "Y2", "role": "y", "group": None},
            ],
            rows=[
                ["1", "5.0", "8.0"],
                ["2", "8.0", "11.0"],
                ["3", "11.0", "14.0"],
                ["4", "14.0", "17.0"],
                ["5", "17.0", "20.0"],
                ["6", "20.0", "23.0"],
            ],
        )
        response = client.post(
            f"/api/tables/{table['id']}/analyses/nonlinear-regression",
            json={
                "equation": "linear",
                "shared_parameters": ["Slope"],
                "initial_values": {"Intercept": 1.0, "Slope": 1.0},
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data["params"]["shared_parameters"] == ["Slope"]
        assert data["params"]["fixed_values"] is None
        assert data["params"]["bounds"] is None
        assert data["y_results"] == []
        fit = data["global_fit"]
        assert fit["available"] is True
        assert fit["y_count"] == 2
        assert fit["parameter_count"] == 2
        assert fit["fitted_parameter_count"] == 3
        assert fit["residual_degrees_of_freedom"] == 9
        assert [parameter["name"] for parameter in fit["parameters"]] == ["Slope"]
        assert fit["parameters"][0]["estimate"] == pytest.approx(3.0, rel=1e-5)
        y1, y2 = data["global_y_results"]
        assert y1["title"] == "Y1"
        assert y2["title"] == "Y2"
        assert len(y1["confidence_band"]) == 100
        assert len(y1["prediction_band"]) == 100
        assert len(y1["residual_points"]) == 6
        assert len(y2["confidence_band"]) == 100
        assert len(y2["prediction_band"]) == 100
        assert len(y2["residual_points"]) == 6
        assert y1["prediction_band"][0]["lower"] <= y1["confidence_band"][0]["lower"]
        assert y1["prediction_band"][0]["upper"] >= y1["confidence_band"][0]["upper"]
        assert y1["parameters"][0]["estimate"] == pytest.approx(2.0, rel=1e-5)
        assert y2["parameters"][0]["estimate"] == pytest.approx(5.0, rel=1e-5)
        checks = {check["name"] for check in data["checks"]}
        assert "Pooled residuals normality" in checks
        assert "Y1: residual normality" in checks
        assert data["global_plot"] is not None
        assert data["global_plot"]["layout"]["title"]["text"] == (
            "Global nonlinear fit: straight line"
        )
        assert len(data["global_plot"]["data"]) == 12
        assert data["residual_plot"] is not None
        assert data["residual_plot"]["layout"]["title"]["text"] == "Residuals: straight line"
        assert len(data["residual_plot"]["data"]) == 8
        assert len(data["residual_plot"]["layout"]["annotations"]) == 8
        assert (
            data["global_y_results"][0]["curve"][0]["y"]
            != data["global_y_results"][1]["curve"][0]["y"]
        )

        interpolated = client.post(
            f"/api/tables/{table['id']}/analyses/nonlinear-regression",
            json={
                "equation": "linear",
                "shared_parameters": ["Slope"],
                "initial_values": {"Intercept": 1.0, "Slope": 1.0},
                "interpolation_y": [15.0],
            },
        )
        assert interpolated.status_code == 200
        interpolated_data = interpolated.json()
        assert interpolated_data["params"]["interpolation_y"] == [15.0]
        for y_result in interpolated_data["global_y_results"]:
            points = y_result["interpolations"]
            assert len(points) == 1
            assert points[0]["target_y"] == 15.0
            assert 1.0 < points[0]["x"] < 6.0
            assert points[0]["ci_lower"] is not None
            assert points[0]["ci_upper"] is not None

        weighted = client.post(
            f"/api/tables/{table['id']}/analyses/nonlinear-regression",
            json={
                "equation": "linear",
                "shared_parameters": ["Slope"],
                "initial_values": {"Intercept": 1.0, "Slope": 1.0},
                "weight_by": "inverse_y_squared",
            },
        )
        assert weighted.status_code == 200
        weighted_data = weighted.json()
        assert weighted_data["params"]["weight_by"] == "inverse_y_squared"
        assert all(
            y_result["weighted_out_pairs"] == 0 for y_result in weighted_data["global_y_results"]
        )
        assert all(
            y_result["prediction_band"] == [] for y_result in weighted_data["global_y_results"]
        )

        shared_robust = client.post(
            f"/api/tables/{table['id']}/analyses/nonlinear-regression",
            json={
                "equation": "linear",
                "shared_parameters": ["Slope"],
                "robust_method": "rout",
            },
        )
        assert shared_robust.status_code == 422

        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 0, "col": 1, "value": "9.0"}]},
        )
        assert edited.status_code == 200
        recomputed = client.post(
            f"/api/tables/{table['id']}/analyses/nonlinear-regression",
            json={
                "equation": "linear",
                "shared_parameters": ["Slope"],
                "initial_values": {"Intercept": 1.0, "Slope": 1.0},
            },
        )
        assert recomputed.status_code == 200
        assert (
            recomputed.json()["global_y_results"][0]["parameters"][0]["estimate"]
            != y1["parameters"][0]["estimate"]
        )

        for payload in (
            {"equation": "linear", "shared_parameters": ["Bad"]},
            {"equation": "linear", "shared_parameters": ["Slope", "Slope"]},
            {
                "equation": "linear",
                "fixed_values": {"Slope": 2.0},
                "shared_parameters": ["Slope"],
            },
        ):
            invalid = client.post(
                f"/api/tables/{table['id']}/analyses/nonlinear-regression",
                json=payload,
            )
            assert invalid.status_code == 422, payload

        single_y = _create_table(
            client,
            project_id,
            name="Single Y",
            kind="xy",
            columns=[
                {"title": "X", "role": "x", "group": None},
                {"title": "Y", "role": "y", "group": None},
            ],
            rows=[["1", "2.0"], ["2", "5.0"], ["3", "8.0"]],
        )
        single_response = client.post(
            f"/api/tables/{single_y['id']}/analyses/nonlinear-regression",
            json={"equation": "linear", "shared_parameters": ["Slope"]},
        )
        assert single_response.status_code == 422
        assert "at least two Y columns" in single_response.json()["detail"]


def _model_comparison_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "model_a": {
            "equation": "one_phase_decay",
            "initial_values": {"Span": 8.0, "k": 0.4},
            "fixed_values": {"Plateau": 2.0},
        },
        "model_b": {
            "equation": "one_phase_decay",
            "initial_values": {"Plateau": 2.0, "Span": 8.0, "k": 0.4},
        },
        "nested": "a_in_b",
        "weight_by": "none",
        "confidence_level": 0.95,
        "alpha": 0.05,
    }
    payload.update(overrides)
    return payload


def test_nonlinear_model_comparison_endpoint(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            kind="xy",
            columns=[
                {"title": "Time", "role": "x", "group": None},
                {"title": "Signal", "role": "y", "group": None},
            ],
            rows=[
                ["0", "10.0"],
                ["1", "7.0"],
                ["2", "5.3"],
                ["3", "4.0"],
                ["4", "3.4"],
                ["5", "2.8"],
                ["6", "2.6"],
                ["7", "2.3"],
                ["8", "2.3"],
                ["9", "0"],
            ],
        )
        response = client.post(
            f"/api/tables/{table['id']}/analyses/nonlinear-model-comparison",
            json=_model_comparison_payload(confidence_level=0.9, alpha=0.01),
        )
        assert response.status_code == 200
        data = response.json()
        assert data["params"] == {
            "model_a": {
                "equation": "one_phase_decay",
                "initial_values": {"Span": 8.0, "k": 0.4},
                "fixed_values": {"Plateau": 2.0},
                "bounds": None,
                "custom_equation": None,
            },
            "model_b": {
                "equation": "one_phase_decay",
                "initial_values": {"Plateau": 2.0, "Span": 8.0, "k": 0.4},
                "fixed_values": None,
                "bounds": None,
                "custom_equation": None,
            },
            "nested": "a_in_b",
            "weight_by": "none",
            "confidence_level": 0.9,
            "alpha": 0.01,
        }
        assert data["x_column_index"] == 0
        assert data["x_column_title"] == "Time"
        assert len(data["y_results"]) == 1
        result = data["y_results"][0]
        assert result["title"] == "Signal"
        assert result["n_pairs"] == 10
        assert result["weighted_out_pairs"] == 0
        model_a = result["model_a"]
        model_b = result["model_b"]
        assert model_a["available"] is True and model_b["available"] is True
        assert model_a["fitted_parameter_count"] == 2
        assert model_b["fitted_parameter_count"] == 3
        assert model_a["residual_degrees_of_freedom"] == 8
        assert model_b["residual_degrees_of_freedom"] == 7
        assert model_a["initial_values"] == {
            "Plateau": 2.0,
            "Span": 8.0,
            "k": 0.4,
        }
        assert model_a["parameters"][0]["fixed"] is True
        assert model_a["parameters"][0]["estimate"] == 2.0
        assert model_a["rss"] > model_b["rss"] > 0.0
        assert model_a["aic"] is not None and model_a["aicc"] is not None
        assert model_b["aic"] is not None and model_b["aicc"] is not None
        comparison = result["aicc_comparison"]
        assert comparison["available"] is True
        assert comparison["preferred"] in {"a", "b", "tie"}
        assert comparison["akaike_weight_a"] + comparison["akaike_weight_b"] == pytest.approx(1.0)
        f_result = result["extra_sum_of_squares_f"]
        assert f_result["available"] is True
        assert f_result["df_numerator"] == 1
        assert f_result["df_denominator"] == 7
        assert 0.0 <= f_result["p_value"] <= 1.0
        checks = {check["name"]: check for check in data["checks"]}
        assert set(checks) == {
            "Signal (model A): residual normality",
            "Signal (model A): residual independence",
            "Signal (model B): residual normality",
            "Signal (model B): residual independence",
        }
        assert "alpha = 0.01" in checks["Signal (model A): residual normality"]["detail"]
        assert "AICc" in data["summary"]
        assert len(model_a["residual_points"]) == 10
        assert len(model_b["residual_points"]) == 10
        assert data["residual_plot"] is not None
        assert data["residual_plot"]["layout"]["title"]["text"] == (
            "Nonlinear model comparison residuals"
        )
        assert len(data["residual_plot"]["data"]) == 8
        assert len(data["residual_plot"]["layout"]["annotations"]) == 4
        assert "Extra sum-of-squares" in data["summary"]
        assert data["plot"] is not None
        assert data["plot"]["layout"]["title"]["text"] == "Nonlinear model comparison"
        assert [trace["name"] for trace in data["plot"]["data"]] == [
            "Observed points",
            "Model A: one-phase decay",
            "Model B: one-phase decay",
        ]
        assert len(data["y_results"][0]["observations"]) == 10
        assert len(model_a["curve"]) == 100

        weighted = client.post(
            f"/api/tables/{table['id']}/analyses/nonlinear-model-comparison",
            json=_model_comparison_payload(weight_by="inverse_y_squared"),
        )
        assert weighted.status_code == 200
        weighted_data = weighted.json()
        assert weighted_data["params"]["weight_by"] == "inverse_y_squared"
        weighted_result = weighted_data["y_results"][0]
        assert weighted_result["weighted_out_pairs"] == 1
        assert weighted_result["model_a"]["n"] == 9
        assert weighted_result["model_b"]["n"] == 9
        assert "excluded" in weighted_result["model_a"]["note"]
        assert weighted_result["extra_sum_of_squares_f"]["available"] is True

        non_nested = client.post(
            f"/api/tables/{table['id']}/analyses/nonlinear-model-comparison",
            json=_model_comparison_payload(
                model_a={
                    "equation": "linear",
                    "initial_values": {"Intercept": 0.0, "Slope": 1.0},
                },
                model_b={
                    "equation": "one_phase_decay",
                    "initial_values": {"Plateau": 2.0, "Span": 8.0, "k": 0.4},
                },
                nested="none",
            ),
        )
        assert non_nested.status_code == 200
        non_nested_result = non_nested.json()["y_results"][0]
        assert non_nested_result["aicc_comparison"]["available"] is True
        assert non_nested_result["extra_sum_of_squares_f"]["available"] is False
        assert non_nested_result["extra_sum_of_squares_f"]["note"] is not None

        original_aicc = model_b["aicc"]
        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 0, "col": 1, "value": "20.0"}]},
        )
        assert edited.status_code == 200
        recomputed = client.post(
            f"/api/tables/{table['id']}/analyses/nonlinear-model-comparison",
            json=_model_comparison_payload(),
        )
        assert recomputed.status_code == 200
        assert recomputed.json()["y_results"][0]["model_b"]["aicc"] != original_aicc

        for payload in (
            {},
            _model_comparison_payload(model_a=None),
            _model_comparison_payload(model_b=None),
            _model_comparison_payload(nested="bad"),
            _model_comparison_payload(
                model_a={"equation": "linear"},
                model_b={"equation": "linear"},
                nested="a_in_b",
            ),
            _model_comparison_payload(
                model_a={"equation": "linear", "fixed_values": {"Bad": 1.0}},
            ),
            _model_comparison_payload(
                model_a={"equation": "linear", "bounds": {"Bad": {"lower": 1.0}}},
            ),
            _model_comparison_payload(
                model_a={
                    "equation": "linear",
                    "fixed_values": {"Slope": 2.0},
                    "bounds": {"Slope": {"lower": 1.0}},
                },
            ),
            _model_comparison_payload(
                model_a={
                    "equation": "linear",
                    "fixed_values": {"Slope": 2.0},
                    "initial_values": {"Intercept": 0.0, "Slope": 2.0},
                },
            ),
            _model_comparison_payload(
                model_a={
                    "equation": "linear",
                    "bounds": {"Slope": {"lower": 2.0, "upper": 1.0}},
                },
            ),
            _model_comparison_payload(weight_by="bad"),
            _model_comparison_payload(confidence_level=1.0),
            _model_comparison_payload(alpha=0.0),
        ):
            invalid = client.post(
                f"/api/tables/{table['id']}/analyses/nonlinear-model-comparison",
                json=payload,
            )
            assert invalid.status_code == 422, payload

        non_xy = _create_table(
            client,
            project_id,
            kind="column",
            columns=[{"title": "A", "role": "value", "group": None}],
            rows=[["1"], ["2"]],
        )
        non_xy_response = client.post(
            f"/api/tables/{non_xy['id']}/analyses/nonlinear-model-comparison",
            json=_model_comparison_payload(),
        )
        assert non_xy_response.status_code == 422

        missing = client.post(
            "/api/tables/999/analyses/nonlinear-model-comparison",
            json=_model_comparison_payload(),
        )
        assert missing.status_code == 404


def test_nonlinear_model_comparison_custom_endpoint(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            kind="xy",
            columns=[
                {"title": "Time", "role": "x", "group": None},
                {"title": "Signal", "role": "y", "group": None},
            ],
            rows=[
                ["0", "10.0"],
                ["1", "7.0"],
                ["2", "5.3"],
                ["3", "4.0"],
                ["4", "3.4"],
                ["5", "2.8"],
                ["6", "2.6"],
                ["7", "2.3"],
                ["8", "2.3"],
                ["9", "0"],
            ],
        )
        custom = {
            "expression": "Plateau + Span * exp(-k * X)",
            "parameters": ["Plateau", "Span", "k"],
        }
        payload = _model_comparison_payload(
            model_a={
                "equation": "custom",
                "custom_equation": custom,
                "initial_values": {"Span": 8.0, "k": 0.4},
                "fixed_values": {"Plateau": 2.0},
            },
        )
        response = client.post(
            f"/api/tables/{table['id']}/analyses/nonlinear-model-comparison",
            json=payload,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["params"]["model_a"]["custom_equation"] == custom
        assert data["params"]["model_a"]["equation"] == "custom"
        result = data["y_results"][0]
        model_a = result["model_a"]
        assert model_a["available"] is True
        assert model_a["equation"] == "custom"
        assert model_a["equation_label"] == "user-defined equation"
        assert model_a["formula"] == "Y = Plateau + Span * exp(-k * X)"
        assert model_a["fitted_parameter_count"] == 2
        assert len(model_a["curve"]) == 100
        assert result["extra_sum_of_squares_f"]["available"] is True
        assert [trace["name"] for trace in data["plot"]["data"]] == [
            "Observed points",
            "Model A: user-defined equation",
            "Model B: one-phase decay",
        ]
        assert data["residual_plot"] is not None

        for invalid in (
            _model_comparison_payload(model_a={"equation": "custom", "initial_values": {"a": 0.0}}),
            _model_comparison_payload(model_a={"equation": "custom", "custom_equation": custom}),
            _model_comparison_payload(
                model_a={
                    "equation": "custom",
                    "custom_equation": {"expression": "a + gamma(X)", "parameters": ["a"]},
                    "initial_values": {"a": 1.0},
                }
            ),
            _model_comparison_payload(
                model_a={
                    "equation": "custom",
                    "custom_equation": custom,
                    "initial_values": {"Span": 8.0, "k": 0.4},
                    "fixed_values": {"Plateau": 2.0},
                    "bounds": {"Bad": {"lower": 1.0}},
                }
            ),
            _model_comparison_payload(model_a={"equation": "linear", "custom_equation": custom}),
        ):
            rejected = client.post(
                f"/api/tables/{table['id']}/analyses/nonlinear-model-comparison",
                json=invalid,
            )
            assert rejected.status_code == 422, invalid


def test_nonlinear_model_comparison_multi_y_and_owner_scoping(app_factory) -> None:
    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client, "Alice")
        table = _create_table(
            client,
            project_id,
            kind="xy",
            columns=[
                {"title": "X", "role": "x", "group": None},
                {"title": "Y1", "role": "y", "group": None},
                {"title": "Y2", "role": "y", "group": None},
            ],
            rows=[
                ["1", "5.2", "7.1"],
                ["2", "8.1", "bad"],
                ["3", "10.9", "14.2"],
                ["4", "14.2", "16.8"],
                ["5", "16.8", "20.1"],
                ["6", "20.1", "23.2"],
                ["", "20", "23"],
            ],
        )
        payload = _model_comparison_payload(
            model_a={
                "equation": "linear",
                "initial_values": {"Slope": 3.3},
                "fixed_values": {"Intercept": 0.0},
            },
            model_b={
                "equation": "linear",
                "initial_values": {"Intercept": 0.0, "Slope": 3.3},
            },
            nested="a_in_b",
        )
        response = client.post(
            f"/api/tables/{table['id']}/analyses/nonlinear-model-comparison",
            json=payload,
        )
        assert response.status_code == 200
        y_results = response.json()["y_results"]
        assert [yr["title"] for yr in y_results] == ["Y1", "Y2"]
        assert y_results[0]["n_pairs"] == 6
        assert y_results[0]["missing_pairs"] == 1
        assert y_results[0]["non_numeric_pairs"] == 0
        assert y_results[1]["n_pairs"] == 5
        assert y_results[1]["missing_pairs"] == 1
        assert y_results[1]["non_numeric_pairs"] == 1
        assert all(yr["aicc_comparison"]["available"] for yr in y_results)
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        denied = client.post(
            f"/api/tables/{table['id']}/analyses/nonlinear-model-comparison",
            json=payload,
        )
        assert denied.status_code == 404
        missing = client.post(
            "/api/tables/999/analyses/nonlinear-model-comparison",
            json=payload,
        )
        assert missing.status_code == 404


def test_global_nonlinear_model_comparison_endpoint(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            kind="xy",
            columns=[
                {"title": "X", "role": "x", "group": None},
                {"title": "Y1", "role": "y", "group": None},
                {"title": "Y2", "role": "y", "group": None},
            ],
            rows=[
                [str(x), str(2 + 3 * x + (0.2 if x % 2 else -0.2)), str(4 + 2 * x)]
                for x in range(1, 9)
            ],
        )
        payload = {
            "model_a": {
                "equation": "linear",
                "shared_parameters": ["Slope"],
                "initial_values": {"Slope": 3.0},
                "fixed_values": {"Intercept": 0.0},
            },
            "model_b": {
                "equation": "linear",
                "shared_parameters": ["Slope"],
                "initial_values": {"Intercept": 0.5, "Slope": 3.0},
            },
            "nested": "a_in_b",
            "weight_by": "none",
            "confidence_level": 0.95,
            "alpha": 0.05,
        }
        response = client.post(
            f"/api/tables/{table['id']}/analyses/global-nonlinear-model-comparison",
            json=payload,
        )
        assert response.status_code == 200
        result = response.json()
        assert result["params"] == {
            "model_a": {
                "equation": "linear",
                "shared_parameters": ["Slope"],
                "initial_values": {"Slope": 3.0},
                "fixed_values": {"Intercept": 0.0},
                "bounds": None,
                "custom_equation": None,
            },
            "model_b": {
                "equation": "linear",
                "shared_parameters": ["Slope"],
                "initial_values": {"Intercept": 0.5, "Slope": 3.0},
                "fixed_values": None,
                "bounds": None,
                "custom_equation": None,
            },
            "nested": "a_in_b",
            "weight_by": "none",
            "confidence_level": 0.95,
            "alpha": 0.05,
        }
        assert result["model_a"]["n"] == 16
        assert result["model_a"]["y_count"] == 2
        assert result["model_a"]["fitted_parameter_count"] == 1
        assert result["model_b"]["fitted_parameter_count"] == 3
        assert [y["title"] for y in result["model_b"]["y_results"]] == ["Y1", "Y2"]
        assert result["aicc_comparison"]["available"] is True
        assert result["extra_sum_of_squares_f"]["available"] is True
        assert result["extra_sum_of_squares_f"]["df_numerator"] == 2
        names = {check["name"] for check in result["checks"]}
        assert "model A: pooled residuals normality" in names
        assert "model B: pooled residuals normality" in names
        assert "Global comparison" in result["summary"]
        assert result["plot"] is not None
        assert result["plot"]["layout"]["title"]["text"] == ("Global nonlinear model comparison")
        assert len(result["plot"]["data"]) == 6
        assert len(result["model_b"]["y_results"][0]["curve"]) == 100
        assert len(result["model_b"]["y_results"][0]["residual_points"]) == 8
        assert len(result["model_a"]["y_results"][0]["residual_points"]) == 8
        assert result["residual_plot"] is not None
        assert result["residual_plot"]["layout"]["title"]["text"] == (
            "Global nonlinear model comparison residuals"
        )
        assert len(result["residual_plot"]["data"]) == 16
        assert len(result["residual_plot"]["layout"]["annotations"]) == 8
        assert len(result["observations"][0]["points"]) == 8

        original_aicc = result["model_b"]["aicc"]
        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 0, "col": 1, "value": "20.0"}]},
        )
        assert edited.status_code == 200
        recomputed = client.post(
            f"/api/tables/{table['id']}/analyses/global-nonlinear-model-comparison",
            json=payload,
        )
        assert recomputed.status_code == 200
        assert recomputed.json()["model_b"]["aicc"] != original_aicc

        for invalid_payload in (
            {},
            {**payload, "model_a": {"equation": "linear"}},
            {
                **payload,
                "model_a": {
                    "equation": "linear",
                    "shared_parameters": ["Slope"],
                    "fixed_values": {"Slope": 2.0},
                },
            },
            {
                **payload,
                "model_a": {
                    "equation": "linear",
                    "shared_parameters": ["Slope"],
                },
                "model_b": {
                    "equation": "linear",
                    "shared_parameters": ["Intercept", "Slope"],
                },
                "nested": "a_in_b",
            },
            {**payload, "weight_by": "bad"},
            {**payload, "confidence_level": 1.0},
            {**payload, "alpha": 0.0},
        ):
            invalid = client.post(
                f"/api/tables/{table['id']}/analyses/global-nonlinear-model-comparison",
                json=invalid_payload,
            )
            assert invalid.status_code == 422, invalid_payload

        one_y = _create_table(
            client,
            project_id,
            kind="xy",
            columns=[
                {"title": "X", "role": "x", "group": None},
                {"title": "Y", "role": "y", "group": None},
            ],
            rows=[["1", "2"], ["2", "4"]],
        )
        too_few = client.post(
            f"/api/tables/{one_y['id']}/analyses/global-nonlinear-model-comparison",
            json=payload,
        )
        assert too_few.status_code == 422
        assert "at least two Y" in too_few.json()["detail"]

        non_xy = _create_table(
            client,
            project_id,
            kind="column",
            columns=[{"title": "A", "role": "value", "group": None}],
            rows=[["1"], ["2"]],
        )
        wrong_kind = client.post(
            f"/api/tables/{non_xy['id']}/analyses/global-nonlinear-model-comparison",
            json=payload,
        )
        assert wrong_kind.status_code == 422
        missing = client.post(
            "/api/tables/999/analyses/global-nonlinear-model-comparison",
            json=payload,
        )
        assert missing.status_code == 404


def test_global_nonlinear_model_comparison_custom_endpoint(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            kind="xy",
            columns=[
                {"title": "X", "role": "x", "group": None},
                {"title": "Y1", "role": "y", "group": None},
                {"title": "Y2", "role": "y", "group": None},
            ],
            rows=[
                [str(x), str(2 + 3 * x + (0.2 if x % 2 else -0.2)), str(4 + 2 * x)]
                for x in range(1, 9)
            ],
        )
        custom = {"expression": "a + b * X", "parameters": ["a", "b"]}
        payload = {
            "model_a": {
                "equation": "custom",
                "custom_equation": custom,
                "shared_parameters": ["b"],
                "initial_values": {"b": 3.0},
                "fixed_values": {"a": 2.0},
            },
            "model_b": {
                "equation": "linear",
                "shared_parameters": ["Slope"],
                "initial_values": {"Intercept": 0.5, "Slope": 3.0},
            },
            "nested": "a_in_b",
            "weight_by": "none",
            "confidence_level": 0.95,
            "alpha": 0.05,
        }
        response = client.post(
            f"/api/tables/{table['id']}/analyses/global-nonlinear-model-comparison",
            json=payload,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["params"]["model_a"]["custom_equation"] == custom
        assert data["params"]["model_a"]["equation"] == "custom"
        model_a = data["model_a"]
        assert model_a["available"] is True
        assert model_a["equation"] == "custom"
        assert model_a["equation_label"] == "user-defined equation"
        assert model_a["formula"] == "Y = a + b * X"
        assert model_a["fitted_parameter_count"] == 1
        assert model_a["parameters"][0]["fixed"] is True
        assert len(model_a["y_results"][0]["curve"]) == 100
        assert data["extra_sum_of_squares_f"]["available"] is True
        assert data["plot"] is not None
        assert data["residual_plot"] is not None
        curve_names = [trace["name"] for trace in data["plot"]["data"]]
        assert "Model A: user-defined equation" in curve_names

        for invalid in (
            {
                **payload,
                "model_a": {
                    "equation": "custom",
                    "shared_parameters": ["b"],
                    "initial_values": {"b": 3.0},
                },
            },
            {
                **payload,
                "model_a": {
                    "equation": "custom",
                    "custom_equation": custom,
                    "shared_parameters": ["b"],
                },
            },
            {
                **payload,
                "model_a": {
                    "equation": "custom",
                    "custom_equation": {
                        "expression": "a + gamma(X)",
                        "parameters": ["a"],
                    },
                    "shared_parameters": [],
                    "initial_values": {"a": 1.0},
                },
            },
        ):
            rejected = client.post(
                f"/api/tables/{table['id']}/analyses/global-nonlinear-model-comparison",
                json=invalid,
            )
            assert rejected.status_code == 422, invalid


def test_global_nonlinear_model_comparison_owner_scoping(app_factory) -> None:
    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client, "Alice")
        table = _create_table(
            client,
            project_id,
            kind="xy",
            columns=[
                {"title": "X", "role": "x", "group": None},
                {"title": "Y1", "role": "y", "group": None},
                {"title": "Y2", "role": "y", "group": None},
            ],
            rows=[["1", "5", "7"], ["2", "8", "10"], ["3", "11", "13"]],
        )
        payload = {
            "model_a": {
                "equation": "linear",
                "shared_parameters": ["Slope"],
                "fixed_values": {"Intercept": 0.0},
            },
            "model_b": {
                "equation": "linear",
                "shared_parameters": ["Slope"],
            },
            "nested": "a_in_b",
            "weight_by": "none",
            "confidence_level": 0.95,
            "alpha": 0.05,
        }
        allowed = client.post(
            f"/api/tables/{table['id']}/analyses/global-nonlinear-model-comparison",
            json=payload,
        )
        assert allowed.status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        denied = client.post(
            f"/api/tables/{table['id']}/analyses/global-nonlinear-model-comparison",
            json=payload,
        )
        assert denied.status_code == 404


def test_nonlinear_regression_new_equations_endpoint(app_factory) -> None:
    import math

    cases: dict[str, list[list[str]]] = {
        "two_phase_decay": [
            [
                str(x / 2),
                str(1.5 + 5.0 * math.exp(-1.0 * (x / 2)) + 3.0 * math.exp(-0.2 * (x / 2))),
            ]
            for x in range(0, 13)
        ],
        "three_parameter_logistic": [
            [str(x / 2), str(100.0 / (1.0 + 10.0 ** ((0.0 - x / 2) * 1.2)))] for x in range(-4, 5)
        ],
        "logistic_growth": [
            [str(x / 2), str(2.0 + 8.0 / (1.0 + math.exp(-0.8 * (x / 2 - 3.0))))]
            for x in range(0, 13)
        ],
        "gompertz": [
            [str(x / 2), str(1.0 + 9.0 * math.exp(-math.exp(-0.6 * (x / 2 - 4.0))))]
            for x in range(0, 17)
        ],
        "hill": [
            [str(x), str(50.0 * x**1.5 / (4.0**1.5 + x**1.5))]
            for x in [0.5, 1, 2, 4, 8, 16, 32, 64]
        ],
        "one_site_binding": [[str(x), str(80.0 * x / (6.0 + x))] for x in [1, 2, 4, 8, 16, 32, 64]],
        "power": [
            ["0", "0"],
            *[[str(x), str(2.5 * x**1.7)] for x in [1, 2, 3, 4, 5, 6, 8, 10]],
        ],
        "logarithmic": [
            ["0", "0"],
            *[[str(x), str(3.0 + 2.5 * math.log(x))] for x in [0.5, 1, 1.5, 2, 3, 4, 6, 8]],
        ],
        "quadratic": [
            [str(x / 2), str(1.5 - 0.8 * (x / 2) + 0.35 * (x / 2) ** 2)] for x in range(-6, 9)
        ],
        "exponential_decay": [
            [str(x / 2), str(5.0 * math.exp(-0.6 * (x / 2)))] for x in range(0, 13)
        ],
        "weibull": [
            [str(x / 2), str(12.0 * math.exp(-(((x / 2) / 4.0) ** 2)))] for x in range(0, 17)
        ],
        "inhibitor_dose_response": [
            [str(x), str(10.0 + 80.0 / (1.0 + x / 4.0))] for x in [0, 1, 2, 4, 8, 16, 32]
        ],
        "inverse_x": [
            ["0", "0"],
            *[[str(x), str(2.0 + 10.0 / x)] for x in [1, 2, 3, 4, 5, 6, 8, 10]],
        ],
        "sine_wave": [
            [str(i * math.pi / 6), str(4.0 + 3.0 * math.sin(i * math.pi / 6 + 0.5))]
            for i in range(13)
        ],
    }
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        for equation, rows in cases.items():
            table = _create_table(
                client,
                project_id,
                kind="xy",
                columns=[
                    {"title": "X", "role": "x", "group": None},
                    {"title": "Y", "role": "y", "group": None},
                ],
                rows=rows,
            )
            response = client.post(
                f"/api/tables/{table['id']}/analyses/nonlinear-regression",
                json={"equation": equation},
            )
            assert response.status_code == 200, equation
            data = response.json()
            assert data["params"]["equation"] == equation
            y_result = data["y_results"][0]
            fit = y_result["fit"]
            assert fit["available"] is True, equation
            assert fit["equation"] == equation
            assert fit["r_squared"] == pytest.approx(1.0, abs=1e-8)
            if equation in {"power", "logarithmic", "inverse_x"}:
                assert y_result["domain_out_pairs"] == 1
                assert fit["domain_out_pairs"] == 1
            else:
                assert y_result["domain_out_pairs"] == 0
