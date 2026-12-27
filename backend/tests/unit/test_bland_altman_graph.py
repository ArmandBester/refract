from __future__ import annotations

import json
from typing import Any

import pytest

from app.graphs.bland_altman import compute_bland_altman_graph
from app.graphs.bland_altman_models import BlandAltmanGraphParams, BlandAltmanGraphStyle
from app.graphs.models import GraphInputError
from app.stats.bland_altman import (
    BlandAltmanColumn,
    BlandAltmanInput,
    BlandAltmanParams,
    compute_bland_altman,
)


def _analysis(rows: list[list[str | None]]) -> Any:
    data = BlandAltmanInput(
        table_id=11,
        table_name="Methods",
        kind="xy",
        columns=[
            BlandAltmanColumn(title="X", role="x"),
            BlandAltmanColumn(title="Y", role="y"),
        ],
        rows=rows,
    )
    return compute_bland_altman(data, BlandAltmanParams())


_ROWS: list[list[str | None]] = [["1", "2"], ["2", "4"], ["3", "5"], ["4", "7"]]


def test_bland_altman_graph_defaults_points_lines_and_axes() -> None:
    result = compute_bland_altman_graph(_analysis(_ROWS), BlandAltmanGraphParams())
    assert result.params == BlandAltmanGraphParams()
    assert result.params.show_proportional_bias_annotation is False
    assert result.bias == pytest.approx(2.0)
    assert result.notes == []
    assert len(result.figure.data) == 1
    points = result.figure.data[0]
    assert points["mode"] == "markers"
    assert points["showlegend"] is False
    assert points["x"] == [1.5, 3.0, 4.0, 5.5]
    assert points["y"] == [1.0, 2.0, 2.0, 3.0]
    assert points["marker"]["color"] == "#2f6f9f"
    assert points["marker"]["symbol"] == "circle"
    assert points["marker"]["size"] == 9.0
    shapes = result.figure.layout["shapes"]
    assert len(shapes) == 4
    assert shapes[0]["y0"] == 0.0
    assert shapes[0]["line"]["dash"] == "dot"
    assert shapes[1]["y0"] == pytest.approx(2.0)
    assert shapes[1]["line"]["dash"] == "solid"
    assert shapes[1]["line"]["color"] == "#2f6f9f"
    assert shapes[1]["line"]["width"] == 2.0
    assert [shape["y0"] for shape in shapes[2:]] == [
        result.lower_loa,
        result.upper_loa,
    ]
    assert all(shape["line"]["dash"] == "dash" for shape in shapes[2:])
    layout = result.figure.layout
    assert layout["xaxis"]["title"]["text"] == "Mean of measurements"
    assert layout["yaxis"]["title"]["text"] == "Difference (Y - X)"
    annotation = layout["annotations"][0]
    assert annotation["text"].startswith("Bias = 2<br>LoA = ")
    assert "Proportional bias" not in annotation["text"]
    assert annotation["showarrow"] is False
    json.dumps(result.model_dump(), allow_nan=False)

    annotated = compute_bland_altman_graph(
        _analysis(_ROWS),
        BlandAltmanGraphParams(show_proportional_bias_annotation=True),
    )
    text = annotated.figure.layout["annotations"][0]["text"]
    assert text.startswith("Bias = 2<br>LoA = ")
    assert "<br>Proportional bias: slope = 0.4706, p = " in text

    proportional_only = compute_bland_altman_graph(
        _analysis(_ROWS),
        BlandAltmanGraphParams(
            show_annotations=False,
            show_proportional_bias_annotation=True,
        ),
    )
    only_text = proportional_only.figure.layout["annotations"][0]["text"]
    assert only_text.startswith("Proportional bias: slope = 0.4706, p = ")


def test_bland_altman_graph_options_and_style() -> None:
    result = compute_bland_altman_graph(
        _analysis(_ROWS),
        BlandAltmanGraphParams(
            show_bias_line=False,
            show_loa_lines=False,
            show_zero_line=False,
            show_annotations=False,
            style=BlandAltmanGraphStyle(
                color="#aa3300",
                point_shape="diamond",
                point_size=12.0,
                line_width=3.0,
                title="Saved Bland-Altman",
                x_axis_title="Mean",
                y_axis_title="Y - X",
            ),
        ),
    )
    assert len(result.figure.data) == 1
    assert result.figure.data[0]["marker"]["color"] == "#aa3300"
    assert result.figure.data[0]["marker"]["symbol"] == "diamond"
    assert result.figure.data[0]["marker"]["size"] == 12.0
    assert "shapes" not in result.figure.layout
    assert "annotations" not in result.figure.layout
    assert result.figure.layout["title"]["text"] == "Saved Bland-Altman"
    assert result.figure.layout["xaxis"]["title"]["text"] == "Mean"
    assert result.figure.layout["yaxis"]["title"]["text"] == "Y - X"

    lines_only = compute_bland_altman_graph(
        _analysis(_ROWS),
        BlandAltmanGraphParams(
            style=BlandAltmanGraphStyle(line_width=4.0),
        ),
    )
    assert len(lines_only.figure.layout["shapes"]) == 4
    assert all(shape["line"]["width"] in {1.0, 4.0} for shape in lines_only.figure.layout["shapes"])


def test_bland_altman_graph_unavailable_analysis() -> None:
    result = compute_bland_altman_graph(
        _analysis([["1", "2"]]),
        BlandAltmanGraphParams(),
    )
    assert result.figure.data == []
    assert "shapes" not in result.figure.layout
    assert result.figure.layout["annotations"][0]["text"] == "Bland-Altman: not available"
    assert any("not available" in note for note in result.notes)
    assert result.bias is None

    with_proportional = compute_bland_altman_graph(
        _analysis([["1", "2"]]),
        BlandAltmanGraphParams(show_proportional_bias_annotation=True),
    )
    assert with_proportional.figure.layout["annotations"][0]["text"] == (
        "Bland-Altman: not available<br>Proportional bias: not available"
    )


def test_bland_altman_graph_validation_and_table_kind() -> None:
    for style in (
        {"line_width": 0.1},
        {"line_width": 11.0},
        {"color": "red"},
        {"x_axis_title": "x" * 201},
    ):
        with pytest.raises(ValueError):
            BlandAltmanGraphParams(style=style)
    with pytest.raises(ValueError):
        BlandAltmanGraphParams(analysis={"alpha": 0})

    from app.services.bland_altman_graphs import _require_bland_altman_table

    class Table:
        kind = "column"

    with pytest.raises(GraphInputError, match="XY tables"):
        _require_bland_altman_table(Table())  # type: ignore[arg-type]

    class Xy:
        kind = "xy"

    _require_bland_altman_table(Xy())  # type: ignore[arg-type]
