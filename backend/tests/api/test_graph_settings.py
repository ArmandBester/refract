from __future__ import annotations

import pytest


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def _create_project(client, name: str = "Graph settings") -> int:
    response = client.post("/api/projects", json={"name": name})
    assert response.status_code == 201
    return int(response.json()["id"])


def _create_table(
    client,
    project_id: int,
    *,
    name: str,
    kind: str,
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
        name="Dose response",
        kind="column",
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
        rows=[["1", "10"], ["2", "20"], ["3", "30"]],
    )


def _grouped_table(client, project_id: int) -> dict:
    return _create_table(
        client,
        project_id,
        name="Groups",
        kind="grouped",
        columns=[
            {"title": "A", "role": "value", "group": "Set 1"},
            {"title": "B", "role": "value", "group": "Set 2"},
        ],
        rows=[["1", "5"], ["3", "7"]],
    )


def _custom_payloads() -> dict[str, dict]:
    style = {
        "color": "#aa3300",
        "background_color": "#fafafa",
        "font_family": "Georgia, serif",
        "font_size": 16,
        "title": "Saved graph",
        "x_axis_title": "Condition",
        "y_axis_title": "Score",
        "point_shape": "diamond",
        "point_size": 11,
    }
    return {
        "column": {
            "graph_type": "bar",
            "bar_statistic": "mean",
            "error_bar": "ci",
            "confidence_level": 0.9,
            "frequency_bins": 7,
            "show_labels": False,
            "significance_brackets": [
                {"group_a_index": 0, "group_b_index": 1, "label": "*", "p_value": 0.03}
            ],
            "bracket_source": None,
            "style": style,
        },
        "xy": {
            "graph_type": "line",
            "confidence_level": 0.9,
            "equation": None,
            "custom_equation": None,
            "initial_values": None,
            "fixed_values": None,
            "bounds": None,
            "shared_parameters": None,
            "interpolation_y": None,
            "weight_by": "none",
            "refit_omitted_indices": [],
            "style": {
                **style,
                "line_width": 3.5,
                "series_styles": [
                    {"color": "#109020", "point_shape": "square"},
                    {"color": "#aa3300", "point_shape": "diamond"},
                ],
            },
        },
        "grouped": {
            "graph_type": "bar",
            "bar_statistic": "median",
            "error_bar": "none",
            "confidence_level": 0.95,
            "show_labels": False,
            "significance_brackets": [
                {"group_a_index": 0, "group_b_index": 1, "label": "*", "p_value": 0.03}
            ],
            "bracket_source": None,
            "style": style,
        },
    }


def test_graph_settings_defaults_and_roundtrip(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        tables = {
            "column": _column_table(client, project_id),
            "xy": _xy_table(client, project_id),
            "grouped": _grouped_table(client, project_id),
        }
        custom = _custom_payloads()
        for family, table in tables.items():
            table_id = table["id"]
            graph_defaults = client.post(f"/api/tables/{table_id}/graphs/{family}").json()["params"]
            defaults = client.get(f"/api/tables/{table_id}/graphs/{family}/settings")
            assert defaults.status_code == 200
            assert defaults.json() == {
                "table_id": table_id,
                "params": graph_defaults,
                "saved": False,
            }

            saved = client.put(
                f"/api/tables/{table_id}/graphs/{family}/settings",
                json=custom[family],
            )
            assert saved.status_code == 200
            assert saved.json() == {
                "table_id": table_id,
                "params": custom[family],
                "saved": True,
            }
            loaded = client.get(f"/api/tables/{table_id}/graphs/{family}/settings")
            assert loaded.status_code == 200
            assert loaded.json() == saved.json()

            edited = client.patch(
                f"/api/tables/{table_id}/cells",
                json={"updates": [{"row": 0, "col": 0, "value": "9"}]},
            )
            assert edited.status_code == 200
            after_edit = client.get(f"/api/tables/{table_id}/graphs/{family}/settings")
            assert after_edit.json() == saved.json()

            cleared = client.delete(f"/api/tables/{table_id}/graphs/{family}/settings")
            assert cleared.status_code == 200
            assert cleared.json() == {
                "table_id": table_id,
                "params": graph_defaults,
                "saved": False,
            }
            assert (
                client.get(f"/api/tables/{table_id}/graphs/{family}/settings").json()["saved"]
                is False
            )


def test_graph_settings_reject_invalid_params_and_wrong_kind(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        column = _column_table(client, project_id)
        xy = _xy_table(client, project_id)
        grouped = _grouped_table(client, project_id)
        invalid = {
            "column": [
                {"graph_type": "pie"},
                {"bar_statistic": "median", "error_bar": "sd"},
                {"frequency_bins": 0},
                {"frequency_bins": 201},
                {"style": {"color": "red"}},
                {"style": {"font_size": 1}},
            ],
            "xy": [
                {"graph_type": "bar"},
                {"confidence_level": 1.5},
                {"style": {"line_width": 0.1}},
                {"style": {"color": "red"}},
                {
                    "graph_type": "nonlinear",
                    "equation": "linear",
                    "fixed_values": {"Bad": 1.0},
                },
                {
                    "graph_type": "nonlinear",
                    "equation": "linear",
                    "bounds": {"Slope": {"lower": 2.0, "upper": 1.0}},
                },
            ],
            "grouped": [
                {"graph_type": "line"},
                {"bar_statistic": "median", "error_bar": "sd"},
                {"confidence_level": 1.5},
            ],
        }
        tables = {"column": column, "xy": xy, "grouped": grouped}
        for family, table in tables.items():
            for payload in invalid[family]:
                response = client.put(
                    f"/api/tables/{table['id']}/graphs/{family}/settings",
                    json=payload,
                )
                assert response.status_code == 422, (family, payload)

        assert client.get(f"/api/tables/{column['id']}/graphs/xy/settings").status_code == 422
        assert client.get(f"/api/tables/{column['id']}/graphs/grouped/settings").status_code == 422
        assert (
            client.put(
                f"/api/tables/{column['id']}/graphs/xy/settings",
                json=_custom_payloads()["xy"],
            ).status_code
            == 422
        )
        assert client.delete(f"/api/tables/{xy['id']}/graphs/column/settings").status_code == 422
        assert client.get(f"/api/tables/{grouped['id']}/graphs/xy/settings").status_code == 422
        assert client.get("/api/tables/999/graphs/column/settings").status_code == 404


def test_graph_settings_are_independent_of_export_defaults(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _column_table(client, project_id)
        table_id = table["id"]
        export_defaults = {
            "format": "svg",
            "width_inches": 6.0,
            "height_inches": 4.0,
            "dpi": 144,
        }
        assert (
            client.put(
                f"/api/tables/{table_id}/graphs/export-defaults",
                json=export_defaults,
            ).status_code
            == 200
        )
        saved_settings = client.put(
            f"/api/tables/{table_id}/graphs/column/settings",
            json=_custom_payloads()["column"],
        )
        assert saved_settings.status_code == 200
        assert (
            client.get(f"/api/tables/{table_id}/graphs/export-defaults").json()["params"]
            == export_defaults
        )

        assert client.delete(f"/api/tables/{table_id}/graphs/column/settings").status_code == 200
        assert (
            client.get(f"/api/tables/{table_id}/graphs/export-defaults").json()["params"]
            == export_defaults
        )


def test_graph_settings_are_owner_scoped_and_removed_with_table(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _column_table(client, project_id)
        saved = client.put(
            f"/api/tables/{table['id']}/graphs/column/settings",
            json=_custom_payloads()["column"],
        )
        assert saved.status_code == 200
        assert client.delete(f"/api/tables/{table['id']}").status_code == 204
        assert client.get(f"/api/tables/{table['id']}/graphs/column/settings").status_code == 404

    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client, "Alice")
        tables = {
            "column": _column_table(client, project_id),
            "xy": _xy_table(client, project_id),
            "grouped": _grouped_table(client, project_id),
        }
        custom = _custom_payloads()
        for family, table in tables.items():
            response = client.put(
                f"/api/tables/{table['id']}/graphs/{family}/settings",
                json=custom[family],
            )
            assert response.status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        for family, table in tables.items():
            path = f"/api/tables/{table['id']}/graphs/{family}/settings"
            assert client.get(path).status_code == 404
            assert client.put(path, json=custom[family]).status_code == 404
            assert client.delete(path).status_code == 404


def test_xy_nonlinear_constraint_settings_roundtrip(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _xy_table(client, project_id)
        payload = {
            "graph_type": "nonlinear",
            "confidence_level": 0.95,
            "equation": "linear",
            "initial_values": {"Slope": 1.5},
            "fixed_values": {"Intercept": 2.5},
            "bounds": {"Slope": {"lower": 1.0, "upper": 2.0}},
            "shared_parameters": ["Slope"],
            "interpolation_y": [7.0],
            "weight_by": "inverse_y_squared",
            "style": _custom_payloads()["xy"]["style"],
        }
        saved = client.put(
            f"/api/tables/{table['id']}/graphs/xy/settings",
            json=payload,
        )
        assert saved.status_code == 200
        assert saved.json()["params"]["fixed_values"] == {"Intercept": 2.5}
        assert saved.json()["params"]["bounds"] == {"Slope": {"lower": 1.0, "upper": 2.0}}
        assert saved.json()["params"]["shared_parameters"] == ["Slope"]
        assert saved.json()["params"]["interpolation_y"] == [7.0]
        assert saved.json()["params"]["weight_by"] == "inverse_y_squared"
        loaded = client.get(f"/api/tables/{table['id']}/graphs/xy/settings")
        assert loaded.status_code == 200
        assert loaded.json() == saved.json()


def test_xy_custom_equation_settings_roundtrip(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _xy_table(client, project_id)
        payload = {
            "graph_type": "nonlinear",
            "confidence_level": 0.9,
            "equation": "custom",
            "custom_equation": {
                "expression": "a + b * X",
                "parameters": ["a", "b"],
            },
            "initial_values": {"b": 1.0},
            "fixed_values": {"a": 2.0},
            "bounds": {"b": {"lower": 1.0, "upper": 2.0}},
            "shared_parameters": ["b"],
            "weight_by": "inverse_y_squared",
        }
        saved = client.put(
            f"/api/tables/{table['id']}/graphs/xy/settings",
            json=payload,
        )
        assert saved.status_code == 200
        params = saved.json()["params"]
        assert params["equation"] == "custom"
        assert params["custom_equation"] == payload["custom_equation"]
        assert params["initial_values"] == {"b": 1.0}
        assert params["fixed_values"] == {"a": 2.0}
        assert params["bounds"] == {"b": {"lower": 1.0, "upper": 2.0}}
        assert params["shared_parameters"] == ["b"]
        loaded = client.get(f"/api/tables/{table['id']}/graphs/xy/settings")
        assert loaded.status_code == 200
        assert loaded.json() == saved.json()
