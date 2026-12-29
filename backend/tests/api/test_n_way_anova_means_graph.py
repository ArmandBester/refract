from __future__ import annotations

import pytest

ROWS: list[list[str]] = []
for _a in ("a1", "a2"):
    for _b in ("b1", "b2"):
        for _c in ("c1", "c2"):
            for _rep in range(2):
                _value = (
                    10.0
                    + (4.5 if _a == "a2" else 0.0)
                    + (3.0 if _b == "b2" else 0.0)
                    + (2.0 if _c == "c2" else 0.0)
                    + (1.1 if _a == "a2" and _b == "b2" and _c == "c2" else 0.0)
                    + 0.2 * _rep
                )
                ROWS.append([f"{_value:.12g}", _a, _b, _c, "unused"])


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def _create_project(client, name: str = "N-way ANOVA means graph") -> int:
    response = client.post("/api/projects", json={"name": name})
    assert response.status_code == 201
    return int(response.json()["id"])


def _create_table(client, project_id: int, rows: list[list[str]] | None = None) -> dict:
    created = client.post(
        f"/api/projects/{project_id}/tables",
        json={
            "name": "Factor experiment",
            "kind": "multiple_variables",
            "columns": [
                {"title": "Y", "role": "value", "group": None},
                {"title": "A", "role": "value", "group": None},
                {"title": "B", "role": "value", "group": None},
                {"title": "C", "role": "value", "group": None},
                {"title": "Unused", "role": "value", "group": None},
            ],
        },
    )
    assert created.status_code == 201, created.text
    updated = client.patch(
        f"/api/tables/{created.json()['id']}",
        json={"rows": ROWS if rows is None else rows},
    )
    assert updated.status_code == 200, updated.text
    return updated.json()


def _params(
    *,
    margin: list[int] | None = None,
    show_brackets: bool = False,
    bracket_by: list[int] | None = None,
    only_significant: bool = True,
    alpha: float = 0.05,
    title: str = "",
) -> dict:
    return {
        "analysis": {
            "response_column": 0,
            "factor_columns": [1, 2, 3],
            "margins": [margin if margin is not None else [0]],
            "confidence_level": 0.95,
            "weights": "proportional",
        },
        "show_comparison_brackets": show_brackets,
        "bracket_by": [] if bracket_by is None else bracket_by,
        "only_significant_brackets": only_significant,
        "alpha": alpha,
        "style": {
            "color": "#aa3300" if title else "#2f6f9f",
            "background_color": "#fafafa" if title else "#ffffff",
            "font_family": "Georgia, serif"
            if title
            else 'system-ui, -apple-system, "Segoe UI", sans-serif',
            "font_size": 16 if title else 14,
            "title": title,
            "x_axis_title": "Factor levels",
            "y_axis_title": "Adjusted mean",
            "point_shape": "diamond" if title else "circle",
            "point_size": 11 if title else 9,
        },
    }


def test_n_way_anova_means_graph_endpoint_brackets_and_validation(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        table_id = table["id"]

        response = client.post(
            f"/api/tables/{table_id}/graphs/n-way-anova-means",
            json=_params(),
        )
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["params"]["analysis"]["margins"] == [[0]]
        assert data["params"]["show_comparison_brackets"] is False
        assert data["response_title"] == "Y"
        assert data["margin_source"] == "A"
        assert data["categories"] == ["a1", "a2"]
        assert len(data["figure"]["data"]) == 1
        assert data["figure"]["data"][0]["mode"] == "markers"
        assert data["brackets"] == []
        assert data["notes"] == []
        assert "shapes" not in data["figure"]["layout"]

        bracketed = client.post(
            f"/api/tables/{table_id}/graphs/n-way-anova-means",
            json=_params(show_brackets=True, only_significant=False),
        )
        assert bracketed.status_code == 200, bracketed.text
        bracketed_data = bracketed.json()
        assert bracketed_data["params"]["show_comparison_brackets"] is True
        assert len(bracketed_data["brackets"]) == 1
        assert bracketed_data["brackets"][0]["label"] in {"*", "**", "***", "****", "ns"}
        assert len(bracketed_data["figure"]["layout"]["shapes"]) == 3
        assert len(bracketed_data["figure"]["layout"]["annotations"]) == 1

        interaction = client.post(
            f"/api/tables/{table_id}/graphs/n-way-anova-means",
            json=_params(margin=[0, 1], show_brackets=True, only_significant=False),
        )
        assert interaction.status_code == 200, interaction.text
        interaction_data = interaction.json()
        assert interaction_data["margin_source"] == "A x B"
        assert interaction_data["categories"] == [
            "a1 / b1",
            "a1 / b2",
            "a2 / b1",
            "a2 / b2",
        ]

        simple_effects = client.post(
            f"/api/tables/{table_id}/graphs/n-way-anova-means",
            json=_params(
                margin=[0, 1],
                show_brackets=True,
                bracket_by=[1],
                only_significant=False,
            ),
        )
        assert simple_effects.status_code == 200, simple_effects.text
        simple_data = simple_effects.json()
        assert simple_data["params"]["bracket_by"] == [1]
        assert simple_data["categories"] == ["a1 / b1", "a1 / b2", "a2 / b1", "a2 / b2"]
        assert {
            (bracket["group_a_index"], bracket["group_b_index"])
            for bracket in simple_data["brackets"]
        } == {(0, 2), (1, 3)}
        assert len(simple_data["figure"]["layout"]["annotations"]) == 2

        default_response = client.post(f"/api/tables/{table_id}/graphs/n-way-anova-means")
        assert default_response.status_code == 200, default_response.text
        assert default_response.json()["params"]["analysis"]["factor_columns"] == [1, 2]
        assert default_response.json()["params"]["analysis"]["margins"] == [[0]]

        for payload in (
            {"analysis": {"response_column": 0, "factor_columns": [1, 2], "margins": [[0], [1]]}},
            {
                "analysis": {"response_column": 0, "factor_columns": [1, 2], "margins": [[0]]},
                "alpha": 0,
            },
            {
                "analysis": {"response_column": 0, "factor_columns": [1, 2], "margins": [[0]]},
                "alpha": 1,
            },
            {
                "analysis": {"response_column": 0, "factor_columns": [1, 2], "margins": [[0]]},
                "style": {"color": "red"},
            },
            {"analysis": {"response_column": 0, "factor_columns": [1, 1], "margins": [[0]]}},
            {
                "analysis": {"response_column": 0, "factor_columns": [1, 2], "margins": [[0, 1]]},
                "bracket_by": [0, 1],
            },
            {
                "analysis": {"response_column": 0, "factor_columns": [1, 2], "margins": [[0, 1]]},
                "bracket_by": [2],
            },
            {
                "analysis": {"response_column": 0, "factor_columns": [1, 2], "margins": [[0, 1]]},
                "bracket_by": [1, 0],
            },
            {
                "analysis": {"response_column": 0, "factor_columns": [1, 2], "margins": [[0, 1]]},
                "bracket_by": [1, 1],
            },
        ):
            invalid = client.post(
                f"/api/tables/{table_id}/graphs/n-way-anova-means",
                json=payload,
            )
            assert invalid.status_code == 422, payload

        wrong_kind = client.post(
            f"/api/projects/{project_id}/tables",
            json={"name": "Column data", "kind": "column"},
        ).json()
        wrong_response = client.post(
            f"/api/tables/{wrong_kind['id']}/graphs/n-way-anova-means",
            json=_params(),
        )
        assert wrong_response.status_code == 422
        assert "Multiple variables" in wrong_response.json()["detail"]
        assert client.post("/api/tables/9999/graphs/n-way-anova-means").status_code == 404

        changed = client.patch(
            f"/api/tables/{table_id}/cells",
            json={"updates": [{"row": 0, "col": 0, "value": "25"}]},
        )
        assert changed.status_code == 200
        after_change = client.post(
            f"/api/tables/{table_id}/graphs/n-way-anova-means",
            json=_params(),
        )
        assert after_change.status_code == 200
        assert after_change.json()["figure"]["data"][0]["y"] != data["figure"]["data"][0]["y"]


def test_n_way_anova_means_graph_settings_export_and_scoping(app_factory, monkeypatch) -> None:
    from app.graphs.models import FigurePayload
    from app.services import n_way_anova_means_graphs as graph_service

    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id)
        table_id = table["id"]

        defaults = client.get(f"/api/tables/{table_id}/graphs/n-way-anova-means/settings")
        assert defaults.status_code == 200
        default_params = defaults.json()["params"]
        assert defaults.json()["saved"] is False
        assert default_params["analysis"]["margins"] == [[0]]
        assert default_params["bracket_by"] == []
        assert (
            "shapes"
            not in client.post(
                f"/api/tables/{table_id}/graphs/n-way-anova-means",
                json=default_params,
            ).json()["figure"]["layout"]
        )

        custom = _params(
            margin=[0, 1],
            show_brackets=True,
            bracket_by=[1],
            only_significant=False,
            title="Saved means",
        )
        saved = client.put(
            f"/api/tables/{table_id}/graphs/n-way-anova-means/settings",
            json=custom,
        )
        assert saved.status_code == 200, saved.text
        assert saved.json() == {"table_id": table_id, "params": custom, "saved": True}
        loaded = client.get(f"/api/tables/{table_id}/graphs/n-way-anova-means/settings")
        assert loaded.status_code == 200
        assert loaded.json() == saved.json()

        edited = client.patch(
            f"/api/tables/{table_id}/cells",
            json={"updates": [{"row": 0, "col": 4, "value": "500"}]},
        )
        assert edited.status_code == 200
        assert (
            client.get(f"/api/tables/{table_id}/graphs/n-way-anova-means/settings").json()
            == saved.json()
        )

        original = graph_service.render_graph_export
        captured: list[object] = []

        def capture(figure, export_params, *, filename_stem):
            captured.append(figure)
            return original(figure, export_params, filename_stem=filename_stem)

        monkeypatch.setattr(graph_service, "render_graph_export", capture)
        exported = client.post(
            f"/api/tables/{table_id}/graphs/n-way-anova-means/export",
            json={
                "graph": custom,
                "export": {"format": "svg", "width_inches": 6, "height_inches": 4, "dpi": 150},
            },
        )
        assert exported.status_code == 200, exported.text
        assert exported.headers["content-type"] == "image/svg+xml"
        assert exported.headers["content-disposition"] == (
            'attachment; filename="Factor-experiment-n-way-anova-means.svg"'
        )
        assert b"Saved means" in exported.content
        displayed = client.post(
            f"/api/tables/{table_id}/graphs/n-way-anova-means",
            json=custom,
        )
        assert captured == [FigurePayload.model_validate(displayed.json()["figure"])]

        cleared = client.delete(f"/api/tables/{table_id}/graphs/n-way-anova-means/settings")
        assert cleared.status_code == 200
        assert cleared.json() == {
            "table_id": table_id,
            "params": default_params,
            "saved": False,
        }
        assert (
            client.post(f"/api/tables/{table_id}/graphs/n-way-anova-means/export").status_code
            == 200
        )

        for payload in (
            {"analysis": {"response_column": 0, "factor_columns": [1, 2], "margins": [[0], [1]]}},
            {
                "analysis": {"response_column": 0, "factor_columns": [1, 2], "margins": [[0]]},
                "alpha": 0,
            },
            {
                "analysis": {"response_column": 0, "factor_columns": [1, 2], "margins": [[0]]},
                "style": {"color": "red"},
            },
        ):
            assert (
                client.put(
                    f"/api/tables/{table_id}/graphs/n-way-anova-means/settings",
                    json=payload,
                ).status_code
                == 422
            ), payload
            assert (
                client.post(
                    f"/api/tables/{table_id}/graphs/n-way-anova-means/export",
                    json={"graph": payload},
                ).status_code
                == 422
            ), payload
        assert (
            client.post(
                f"/api/tables/{table_id}/graphs/n-way-anova-means/export",
                json={"export": {"format": "gif"}},
            ).status_code
            == 422
        )
        assert client.post("/api/tables/9999/graphs/n-way-anova-means/export").status_code == 404

        wrong_kind = client.post(
            f"/api/projects/{project_id}/tables",
            json={"name": "Column data", "kind": "column"},
        ).json()
        assert (
            client.get(
                f"/api/tables/{wrong_kind['id']}/graphs/n-way-anova-means/settings"
            ).status_code
            == 422
        )
        assert (
            client.post(
                f"/api/tables/{wrong_kind['id']}/graphs/n-way-anova-means/export"
            ).status_code
            == 422
        )

    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client, "Alice project")
        table = _create_table(client, project_id)
        assert (
            client.post(
                f"/api/tables/{table['id']}/graphs/n-way-anova-means",
                json=_params(),
            ).status_code
            == 200
        )
        assert (
            client.put(
                f"/api/tables/{table['id']}/graphs/n-way-anova-means/settings",
                json=_params(title="Alice"),
            ).status_code
            == 200
        )
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        assert (
            client.post(
                f"/api/tables/{table['id']}/graphs/n-way-anova-means",
                json=_params(),
            ).status_code
            == 404
        )
        assert (
            client.get(f"/api/tables/{table['id']}/graphs/n-way-anova-means/settings").status_code
            == 404
        )
        assert (
            client.put(
                f"/api/tables/{table['id']}/graphs/n-way-anova-means/settings",
                json=_params(),
            ).status_code
            == 404
        )
        assert (
            client.delete(
                f"/api/tables/{table['id']}/graphs/n-way-anova-means/settings"
            ).status_code
            == 404
        )
