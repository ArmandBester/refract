from __future__ import annotations

import re
import struct

import pytest
from pydantic import ValidationError

import app.graphs.export as export_module
from app.graphs.export import GraphExportError, render_graph_export
from app.graphs.models import FigurePayload, GraphExportParams


def _figure() -> FigurePayload:
    return FigurePayload(
        data=[
            {
                "type": "bar",
                "x": ["Control", "Treated"],
                "y": [1.5, 2.5],
                "marker": {"color": "#2f6f9f"},
            }
        ],
        layout={
            "template": {},
            "title": {"text": "Export fixture"},
            "font": {"family": "Georgia, serif", "size": 14},
        },
    )


def test_export_params_defaults_and_validation() -> None:
    defaults = GraphExportParams()
    assert defaults.model_dump() == {
        "format": "png",
        "width_inches": 8.0,
        "height_inches": 5.0,
        "dpi": 300,
    }

    with pytest.raises(ValidationError):
        GraphExportParams(format="gif")  # type: ignore[arg-type]
    with pytest.raises(ValidationError):
        GraphExportParams(width_inches=0.5)
    with pytest.raises(ValidationError):
        GraphExportParams(height_inches=51)
    with pytest.raises(ValidationError):
        GraphExportParams(dpi=71)
    with pytest.raises(ValidationError):
        GraphExportParams(dpi=601)
    with pytest.raises(ValidationError, match="16000 pixels"):
        GraphExportParams(width_inches=30, height_inches=5, dpi=600)
    with pytest.raises(ValidationError, match="40,000,000 pixels"):
        GraphExportParams(width_inches=20, height_inches=20, dpi=400)


def test_png_export_has_expected_dimensions_and_preserves_figure(monkeypatch) -> None:
    captured: dict[str, object] = {}
    real_to_image = export_module.pio.to_image

    def spy(figure, **kwargs):  # type: ignore[no-untyped-def]
        captured["figure"] = figure
        captured["kwargs"] = kwargs
        return real_to_image(figure, **kwargs)

    monkeypatch.setattr(export_module.pio, "to_image", spy)
    rendered = render_graph_export(
        _figure(),
        GraphExportParams(format="png", width_inches=4, height_inches=3, dpi=150),
        filename_stem="Dose response",
    )
    assert rendered.media_type == "image/png"
    assert rendered.filename == "Dose-response.png"
    assert rendered.content.startswith(b"\x89PNG\r\n\x1a\n")
    assert struct.unpack(">II", rendered.content[16:24]) == (600, 450)
    assert captured["kwargs"] == {
        "format": "png",
        "width": 384,
        "height": 288,
        "scale": 150 / 96,
        "validate": True,
    }
    figure = captured["figure"]
    assert figure.to_dict()["data"][0]["x"] == ["Control", "Treated"]
    assert figure.to_dict()["data"][0]["y"] == [1.5, 2.5]
    assert figure.to_dict()["layout"]["title"]["text"] == "Export fixture"


@pytest.mark.parametrize(
    ("fmt", "media_type", "signature"),
    [
        ("svg", "image/svg+xml", b"<svg"),
        ("pdf", "application/pdf", b"%PDF-"),
    ],
)
def test_vector_exports_use_physical_size(fmt: str, media_type: str, signature: bytes) -> None:
    rendered = render_graph_export(
        _figure(),
        GraphExportParams(format=fmt, width_inches=8, height_inches=5, dpi=300),  # type: ignore[arg-type]
        filename_stem="Curve",
    )
    assert rendered.media_type == media_type
    assert rendered.filename == f"Curve.{fmt}"
    assert rendered.content.startswith(signature)
    if fmt == "svg":
        text = rendered.content.decode("utf-8")
        match = re.search(r'width="([^"]+)" height="([^"]+)"', text)
        assert match is not None
        assert match.groups() == ("768", "480")
    else:
        match = re.search(rb"/MediaBox\s*\[([^\]]+)\]", rendered.content)
        assert match is not None
        numbers = [float(value) for value in match.group(1).split()]
        assert numbers == pytest.approx([0.0, 0.0, 576.0, 360.0], abs=0.01)


def test_export_filename_is_sanitized() -> None:
    rendered = render_graph_export(
        _figure(),
        GraphExportParams(format="png", width_inches=1, height_inches=1, dpi=72),
        filename_stem="  Dose/response: trial #2  ",
    )
    assert rendered.filename == "Dose-response-trial-2.png"


def test_renderer_failure_is_wrapped(monkeypatch) -> None:
    def fail(*_args, **_kwargs):
        raise RuntimeError("browser missing")

    monkeypatch.setattr(export_module.pio, "to_image", fail)
    with pytest.raises(GraphExportError, match="could not be rendered"):
        render_graph_export(
            _figure(),
            GraphExportParams(format="png", width_inches=1, height_inches=1, dpi=72),
            filename_stem="Graph",
        )
