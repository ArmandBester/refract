from __future__ import annotations

import json
import struct

import pytest

import app.graphs.export as export_module


@pytest.fixture
def app_factory(both_backends_app_factory):
    return both_backends_app_factory


def _figure() -> dict[str, object]:
    return {
        "data": [
            {
                "type": "scatter",
                "x": [1, 2, 3],
                "y": [2, 4, 6],
                "mode": "markers",
            }
        ],
        "layout": {"title": {"text": "Residuals"}},
    }


def test_analysis_figure_export_formats_and_echo(app_factory) -> None:
    with app_factory("single_user") as client:
        png = client.post(
            "/api/exports/figure",
            json={
                "figure": _figure(),
                "export": {"format": "png", "width_inches": 4, "height_inches": 3, "dpi": 150},
                "filename_stem": "MLR residuals",
            },
        )
        assert png.status_code == 200
        assert png.headers["content-type"] == "image/png"
        assert png.headers["content-disposition"] == 'attachment; filename="MLR-residuals.png"'
        assert png.headers["cache-control"] == "no-store"
        assert json.loads(png.headers["x-refract-export-params"]) == {
            "format": "png",
            "width_inches": 4.0,
            "height_inches": 3.0,
            "dpi": 150,
        }
        assert png.content.startswith(b"\x89PNG\r\n\x1a\n")
        assert struct.unpack(">II", png.content[16:24]) == (600, 450)

        for fmt, media_type, signature in [
            ("svg", "image/svg+xml", b"<svg"),
            ("pdf", "application/pdf", b"%PDF-"),
        ]:
            response = client.post(
                "/api/exports/figure",
                json={
                    "figure": _figure(),
                    "export": {"format": fmt, "width_inches": 6, "height_inches": 4},
                    "filename_stem": "MLR residuals",
                },
            )
            assert response.status_code == 200
            assert response.headers["content-type"] == media_type
            assert (
                response.headers["content-disposition"]
                == f'attachment; filename="MLR-residuals.{fmt}"'
            )
            assert response.content.startswith(signature)


def test_analysis_figure_export_rejects_invalid_payloads(app_factory) -> None:
    with app_factory("single_user") as client:
        invalid_payloads = [
            {"export": {"format": "png"}, "filename_stem": "x"},
            {"figure": {"data": []}, "filename_stem": "x"},
            {"figure": _figure(), "export": {"format": "gif"}, "filename_stem": "x"},
            {"figure": _figure(), "export": {"dpi": 601}, "filename_stem": "x"},
            {"figure": _figure(), "export": {"width_inches": 30, "dpi": 600}, "filename_stem": "x"},
            {"figure": _figure(), "filename_stem": ""},
        ]
        for payload in invalid_payloads:
            response = client.post("/api/exports/figure", json=payload)
            assert response.status_code == 422, payload


def test_analysis_figure_export_renderer_failure_returns_503(app_factory, monkeypatch) -> None:
    def fail(*_args, **_kwargs):
        raise RuntimeError("no browser")

    monkeypatch.setattr(export_module.pio, "to_image", fail)
    with app_factory("single_user") as client:
        response = client.post(
            "/api/exports/figure",
            json={"figure": _figure(), "filename_stem": "MLR residuals"},
        )
        assert response.status_code == 503
        assert "could not be rendered" in response.json()["detail"]


def test_analysis_table_export_returns_csv(app_factory) -> None:
    with app_factory("single_user") as client:
        response = client.post(
            "/api/exports/table",
            json={
                "filename_stem": "MLR / residuals",
                "columns": ["Pair", "Residual", "Flag"],
                "rows": [[1, 2.5, "Check"], [2, None, ""]],
            },
        )
        assert response.status_code == 200
        assert response.headers["content-type"] == "text/csv; charset=utf-8"
        assert response.headers["content-disposition"] == 'attachment; filename="MLR-residuals.csv"'
        assert response.headers["cache-control"] == "no-store"
        assert "x-refract-export-params" not in response.headers
        assert response.content == b"Pair,Residual,Flag\r\n1,2.5,Check\r\n2,,\r\n"


def test_analysis_table_export_rejects_invalid_payloads(app_factory) -> None:
    with app_factory("single_user") as client:
        invalid_payloads = [
            {"filename_stem": "x", "columns": [], "rows": []},
            {"filename_stem": "x", "columns": [""], "rows": []},
            {"filename_stem": "x", "columns": ["A", "B"], "rows": [["1"]]},
            {"filename_stem": "", "columns": ["A"], "rows": []},
        ]
        for payload in invalid_payloads:
            response = client.post("/api/exports/table", json=payload)
            assert response.status_code == 422, payload


@pytest.mark.parametrize(
    ("path", "payload"),
    [
        ("/api/exports/figure", {"figure": _figure(), "filename_stem": "x"}),
        (
            "/api/exports/table",
            {"filename_stem": "x", "columns": ["A"], "rows": [["1"]]},
        ),
    ],
)
def test_analysis_exports_require_authentication(app_factory, path: str, payload: dict) -> None:
    with app_factory("multi_user") as client:
        response = client.post(path, json=payload)
        assert response.status_code == 401
