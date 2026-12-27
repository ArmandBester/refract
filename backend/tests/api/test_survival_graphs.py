from __future__ import annotations

import pytest

from app.graphs.models import FigurePayload
from app.services import survival_graphs as survival_service


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def _create_project(client, name: str = "Survival graph") -> int:
    response = client.post("/api/projects", json={"name": name})
    assert response.status_code == 201
    return int(response.json()["id"])


def _survival_columns() -> list[dict[str, object]]:
    return [
        {"title": "Time", "role": "time", "group": None},
        {"title": "Event", "role": "event", "group": None},
        {"title": "Group", "role": "group", "group": None},
    ]


def _create_table(
    client,
    project_id: int,
    rows: list[list[str | None]] | None = None,
    name: str = "Times",
) -> dict:
    created = client.post(
        f"/api/projects/{project_id}/tables",
        json={"name": name, "kind": "survival", "columns": _survival_columns()},
    )
    assert created.status_code == 201, created.text
    table = created.json()
    if rows is not None:
        updated = client.patch(f"/api/tables/{table['id']}", json={"rows": rows})
        assert updated.status_code == 200, updated.text
        table = updated.json()
    return table


def _rows() -> list[list[str | None]]:
    return [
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
    ]


def test_survival_graph_defaults_traces_and_censor_marks(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id, rows=_rows())
        response = client.post(f"/api/tables/{table['id']}/graphs/survival")
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["table_id"] == table["id"]
        assert result["table_name"] == "Times"
        assert result["kind"] == "survival"
        assert result["params"] == {
            "show_confidence_bands": False,
            "show_at_risk_table": False,
            "show_median_annotations": False,
            "show_log_rank_annotation": False,
            "style": {
                "color": "#2f6f9f",
                "background_color": "#ffffff",
                "font_family": 'system-ui, -apple-system, "Segoe UI", sans-serif',
                "font_size": 14.0,
                "title": "",
                "x_axis_title": "Time",
                "y_axis_title": "Survival probability",
                "point_shape": "circle",
                "point_size": 9.0,
                "line_width": 2.0,
                "censor_tick_size": 0.02,
                "series_colors": [],
            },
        }
        assert result["groups"] == ["A", "B"]
        traces = result["figure"]["data"]
        curves = [trace for trace in traces if trace.get("showlegend") is True]
        censors = [trace for trace in traces if trace.get("showlegend") is False]
        assert [trace["name"] for trace in curves] == ["A", "B"]
        assert curves[0]["x"] == [1.0, 1.0, 2.0, 2.0, 3.0, 3.0, 4.0, 4.0]
        assert curves[0]["y"] == pytest.approx([1.0, 0.8, 0.8, 0.6, 0.6, 0.3, 0.3, 0.3])
        assert [trace["name"] for trace in censors] == ["A censored", "B censored"]
        assert censors[0]["x"] == [2.0, 2.0, None, 4.0, 4.0]
        assert censors[1]["x"] == [6.0, 6.0, None, 8.0, 8.0]
        assert result["figure"]["layout"]["yaxis"]["range"] == [0.0, 1.02]
        assert result["figure"]["layout"]["xaxis"]["rangemode"] == "tozero"
        assert result["figure"]["layout"]["showlegend"] is True
        assert result["notes"] == []


def test_survival_graph_explicit_style_and_recompute_after_edit(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id, rows=_rows())
        payload = {
            "style": {
                "title": "Kaplan-Meier",
                "x_axis_title": "Days",
                "y_axis_title": "Survival",
                "line_width": 3.0,
                "censor_tick_size": 0.05,
                "series_colors": ["#aa3300", "#0033aa"],
            },
        }
        response = client.post(f"/api/tables/{table['id']}/graphs/survival", json=payload)
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["params"]["style"]["censor_tick_size"] == 0.05
        curves = [trace for trace in result["figure"]["data"] if trace.get("showlegend") is True]
        assert [trace["line"]["color"] for trace in curves] == ["#aa3300", "#0033aa"]
        assert curves[0]["line"]["width"] == 3.0
        assert result["figure"]["layout"]["title"]["text"] == "Kaplan-Meier"
        assert result["figure"]["layout"]["xaxis"]["title"]["text"] == "Days"
        assert result["figure"]["layout"]["yaxis"]["title"]["text"] == "Survival"
        censors = [trace for trace in result["figure"]["data"] if trace.get("showlegend") is False]
        assert censors[0]["y"][0] == pytest.approx(0.6 - 0.05)

        edited = client.patch(
            f"/api/tables/{table['id']}/cells",
            json={"updates": [{"row": 1, "col": 0, "value": "7"}]},
        )
        assert edited.status_code == 200
        recomputed = client.post(f"/api/tables/{table['id']}/graphs/survival", json=payload)
        assert recomputed.status_code == 200
        curves = [
            trace
            for trace in recomputed.json()["figure"]["data"]
            if trace.get("showlegend") is True
        ]
        assert curves[0]["x"] == [1.0, 1.0, 2.0, 2.0, 3.0, 3.0, 4.0, 4.0, 7.0, 7.0]


def test_survival_graph_validation_wrong_kind_and_owner_scoping(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id, rows=_rows())
        for payload in (
            {"style": {"color": "red"}},
            {"style": {"series_colors": ["#112233"] * 51}},
            {"style": {"line_width": 0.4}},
            {"style": {"censor_tick_size": 0.0}},
        ):
            response = client.post(f"/api/tables/{table['id']}/graphs/survival", json=payload)
            assert response.status_code == 422, payload

        column = client.post(
            f"/api/projects/{project_id}/tables",
            json={"name": "Columns", "kind": "column"},
        ).json()
        wrong_kind = client.post(f"/api/tables/{column['id']}/graphs/survival")
        assert wrong_kind.status_code == 422
        assert "Survival graphs" in wrong_kind.json()["detail"]
        assert client.post("/api/tables/9999/graphs/survival").status_code == 404
        assert client.get(f"/api/tables/{column['id']}/graphs/survival/settings").status_code == 422
        assert client.post(f"/api/tables/{column['id']}/graphs/survival/export").status_code == 422

    with app_factory("multi_user") as client:
        client.post("/api/auth/register", json={"username": "alice", "password": "password123"})
        client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
        project_id = _create_project(client)
        table = _create_table(client, project_id, rows=_rows())
        assert client.post(f"/api/tables/{table['id']}/graphs/survival").status_code == 200
        client.post("/api/auth/logout")

        client.post("/api/auth/register", json={"username": "bob", "password": "password456"})
        client.post("/api/auth/login", json={"username": "bob", "password": "password456"})
        assert client.post(f"/api/tables/{table['id']}/graphs/survival").status_code == 404
        assert client.get(f"/api/tables/{table['id']}/graphs/survival/settings").status_code == 404


def _survival_params_payload() -> dict:
    return {
        "show_confidence_bands": True,
        "show_at_risk_table": True,
        "show_median_annotations": True,
        "show_log_rank_annotation": True,
        "style": {
            "color": "#aa3300",
            "background_color": "#fafafa",
            "font_family": "Georgia, serif",
            "font_size": 16,
            "title": "Saved survival",
            "x_axis_title": "Days",
            "y_axis_title": "Survival",
            "point_shape": "circle",
            "point_size": 9,
            "line_width": 2.5,
            "censor_tick_size": 0.03,
            "series_colors": ["#aa3300", "#0033aa"],
        },
    }


def test_survival_settings_roundtrip_and_reset(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id, rows=_rows())
        table_id = table["id"]
        defaults = client.post(f"/api/tables/{table_id}/graphs/survival").json()["params"]
        initial = client.get(f"/api/tables/{table_id}/graphs/survival/settings")
        assert initial.status_code == 200
        assert initial.json() == {"table_id": table_id, "params": defaults, "saved": False}

        custom = _survival_params_payload()
        saved = client.put(f"/api/tables/{table_id}/graphs/survival/settings", json=custom)
        assert saved.status_code == 200
        assert saved.json() == {"table_id": table_id, "params": custom, "saved": True}
        assert client.get(f"/api/tables/{table_id}/graphs/survival/settings").json() == saved.json()

        cleared = client.delete(f"/api/tables/{table_id}/graphs/survival/settings")
        assert cleared.status_code == 200
        assert cleared.json() == {"table_id": table_id, "params": defaults, "saved": False}


def test_survival_graph_endpoint_includes_annotations_when_enabled(app_factory) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id, rows=_rows())
        response = client.post(
            f"/api/tables/{table['id']}/graphs/survival",
            json={"show_median_annotations": True, "show_log_rank_annotation": True},
        )
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["params"]["show_median_annotations"] is True
        assert result["params"]["show_log_rank_annotation"] is True
        annotations = result["figure"]["layout"]["annotations"]
        assert len(annotations) == 2
        assert annotations[0]["text"] == "Median survival: A = 3, B = 7"
        assert annotations[1]["text"].startswith("Log-rank: ")
        assert "df = 1, p = " in annotations[1]["text"]
        assert all(annotation["showarrow"] is False for annotation in annotations)


def test_survival_graph_export_matches_displayed_figure(app_factory, monkeypatch) -> None:
    original = survival_service.render_graph_export
    captured: list[object] = []

    def capture(figure, export_params, *, filename_stem):
        captured.append(figure)
        return original(figure, export_params, filename_stem=filename_stem)

    monkeypatch.setattr(survival_service, "render_graph_export", capture)
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(client, project_id, rows=_rows())
        params_payload = {"style": {"title": "Survival export"}}
        displayed = client.post(f"/api/tables/{table['id']}/graphs/survival", json=params_payload)
        assert displayed.status_code == 200
        response = client.post(
            f"/api/tables/{table['id']}/graphs/survival/export",
            json={
                "graph": params_payload,
                "export": {
                    "format": "svg",
                    "width_inches": 6,
                    "height_inches": 4,
                    "dpi": 150,
                },
            },
        )
        assert response.status_code == 200
        assert response.headers["content-type"] == "image/svg+xml"
        assert response.headers["content-disposition"] == (
            'attachment; filename="Times-survival.svg"'
        )
        assert response.content.startswith(b"<svg")
        assert b"Survival export" in response.content
        assert captured == [FigurePayload.model_validate(displayed.json()["figure"])]
