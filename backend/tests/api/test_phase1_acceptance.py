from __future__ import annotations

import random
import time

import pytest

import app.services.graphs as graph_service
from app.graphs.export import RenderedGraphExport


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def _create_project(client, name: str = "Acceptance") -> int:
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


def _numeric_rows(row_count: int, column_count: int) -> list[list[str | None]]:
    rng = random.Random(20261221)
    return [[f"{rng.gauss(10.0, 2.0):.6f}" for _ in range(column_count)] for _ in range(row_count)]


def test_column_edit_updates_results_and_graph_under_one_second_at_1000_rows(
    app_factory,
) -> None:
    columns = [
        {"title": f"Column {index + 1}", "role": "value", "group": None} for index in range(4)
    ]
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            name="Large column table",
            kind="column",
            columns=columns,
            rows=_numeric_rows(1000, len(columns)),
        )
        table_id = table["id"]

        # Warm up lazy imports/caches so the measurement reflects the edit update path.
        warmup = client.post(f"/api/tables/{table_id}/analyses/descriptive")
        assert warmup.status_code == 200
        assert client.post(f"/api/tables/{table_id}/analyses/one-sample").status_code == 200
        assert client.post(f"/api/tables/{table_id}/analyses/rout").status_code == 200
        assert client.post(f"/api/tables/{table_id}/graphs/column").status_code == 200
        before_mean = warmup.json()["columns"][0]["mean"]

        started = time.perf_counter()
        edited = client.patch(
            f"/api/tables/{table_id}/cells",
            json={"updates": [{"row": 0, "col": 0, "value": "1000"}]},
        )
        descriptive = client.post(f"/api/tables/{table_id}/analyses/descriptive")
        one_sample = client.post(f"/api/tables/{table_id}/analyses/one-sample")
        rout = client.post(f"/api/tables/{table_id}/analyses/rout")
        graph = client.post(f"/api/tables/{table_id}/graphs/column")
        elapsed = time.perf_counter() - started

        assert edited.status_code == 200
        assert descriptive.status_code == 200
        assert one_sample.status_code == 200
        assert rout.status_code == 200
        assert graph.status_code == 200
        assert descriptive.json()["columns"][0]["n"] == 1000
        assert descriptive.json()["columns"][0]["mean"] != before_mean
        assert graph.json()["columns"][0]["n"] == 1000
        assert elapsed < 1.0, (
            "Editing a cell and recomputing descriptive, one-sample, ROUT, and Column "
            f"graph results took {elapsed:.3f}s (budget 1.0s)."
        )


@pytest.mark.parametrize(
    ("kind", "columns", "route", "graph_params", "row_width"),
    [
        (
            "xy",
            [
                {"title": "X", "role": "x", "group": None},
                {"title": "Y", "role": "y", "group": None},
            ],
            "xy",
            {"graph_type": "line"},
            2,
        ),
        (
            "grouped",
            [
                {"title": "Group 1", "role": "value", "group": None},
                {"title": "Group 2", "role": "value", "group": None},
            ],
            "grouped",
            {"graph_type": "bar"},
            2,
        ),
    ],
)
def test_xy_and_grouped_edits_update_graph_under_one_second_at_1000_rows(
    app_factory,
    kind: str,
    columns: list[dict[str, object]],
    route: str,
    graph_params: dict[str, object],
    row_width: int,
) -> None:
    with app_factory("single_user") as client:
        project_id = _create_project(client)
        table = _create_table(
            client,
            project_id,
            name=f"Large {kind} table",
            kind=kind,
            columns=columns,
            rows=_numeric_rows(1000, row_width),
        )
        table_id = table["id"]
        assert (
            client.post(f"/api/tables/{table_id}/graphs/{route}", json=graph_params).status_code
            == 200
        )

        started = time.perf_counter()
        edited = client.patch(
            f"/api/tables/{table_id}/cells",
            json={"updates": [{"row": 0, "col": 0, "value": "1000"}]},
        )
        graph = client.post(f"/api/tables/{table_id}/graphs/{route}", json=graph_params)
        elapsed = time.perf_counter() - started

        assert edited.status_code == 200
        assert graph.status_code == 200
        assert elapsed < 1.0, (
            f"Editing a cell and recomputing the {kind} graph took {elapsed:.3f}s (budget 1.0s)."
        )


def test_exports_render_the_exact_displayed_figure_for_every_graph_family(
    app_factory,
    monkeypatch,
) -> None:
    cases = [
        (
            "column",
            [
                {"title": "Control", "role": "value", "group": None},
                {"title": "Treated", "role": "value", "group": None},
            ],
            [["1", "3"], ["2", "4"], ["3", "5"]],
            "column",
            {"graph_type": "bar", "error_bar": "ci"},
        ),
        (
            "column",
            [
                {"title": "Control", "role": "value", "group": None},
                {"title": "Treated", "role": "value", "group": None},
            ],
            [["1", "3"], ["2", "4"], ["3", "5"]],
            "column",
            {"graph_type": "qq"},
        ),
        (
            "column",
            [
                {"title": "Control", "role": "value", "group": None},
                {"title": "Treated", "role": "value", "group": None},
            ],
            [["1", "3"], ["2", "4"], ["3", "5"]],
            "column",
            {"graph_type": "histogram", "frequency_bins": 3},
        ),
        (
            "xy",
            [
                {"title": "X", "role": "x", "group": None},
                {"title": "Y", "role": "y", "group": None},
            ],
            [["1", "10"], ["2", "20"], ["3", "30"]],
            "xy",
            {"graph_type": "line"},
        ),
        (
            "grouped",
            [
                {"title": "A", "role": "value", "group": "Set 1"},
                {"title": "B", "role": "value", "group": "Set 2"},
            ],
            [["1", "5"], ["3", "7"]],
            "grouped",
            {"graph_type": "bar"},
        ),
    ]
    captured: list[dict[str, object]] = []

    def spy(figure, params, *, filename_stem):  # type: ignore[no-untyped-def]
        captured.append(
            {
                "figure": figure.model_dump(mode="json"),
                "export_params": params.model_dump(mode="json"),
                "filename_stem": filename_stem,
            }
        )
        return RenderedGraphExport(
            content=b"rendered-graph",
            media_type="image/png",
            filename="graph.png",
            params=params,
        )

    monkeypatch.setattr(graph_service, "render_graph_export", spy)

    with app_factory("single_user") as client:
        project_id = _create_project(client)
        for index, (kind, columns, rows, route, graph_params) in enumerate(cases):
            table = _create_table(
                client,
                project_id,
                name=f"Parity {index}",
                kind=kind,
                columns=columns,
                rows=rows,
            )
            table_id = table["id"]

            displayed = client.post(f"/api/tables/{table_id}/graphs/{route}", json=graph_params)
            assert displayed.status_code == 200
            displayed_body = displayed.json()

            exported = client.post(
                f"/api/tables/{table_id}/graphs/{route}/export",
                json={"graph": displayed_body["params"], "export": {"format": "png"}},
            )
            assert exported.status_code == 200
            assert exported.content == b"rendered-graph"
            assert captured[-1]["figure"] == displayed_body["figure"]
            assert captured[-1]["export_params"] == {
                "format": "png",
                "width_inches": 8.0,
                "height_inches": 5.0,
                "dpi": 300,
            }
            assert captured[-1]["filename_stem"] == f"{table['name']}-{route}"
