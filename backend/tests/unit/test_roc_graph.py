from __future__ import annotations

import json
from typing import Any

import pytest

from app.graphs.models import GraphInputError
from app.graphs.roc import compute_roc_graph
from app.graphs.roc_models import RocGraphParams, RocGraphStyle
from app.stats.roc import RocColumn, RocInput, RocParams, compute_roc


def _analysis(rows: list[list[str | None]]) -> Any:
    data = RocInput(
        table_id=9,
        table_name="Markers",
        kind="column",
        columns=[
            RocColumn(title="Negative", role="value"),
            RocColumn(title="Positive", role="value"),
        ],
        rows=rows,
    )
    return compute_roc(data, RocParams())


_ROWS: list[list[str | None]] = [["1", "2"], ["2", "3"], ["2", "4"], ["3", "5"], ["4", "6"]]


def test_roc_graph_defaults_curve_diagonal_and_axes() -> None:
    result = compute_roc_graph(_analysis(_ROWS), RocGraphParams())
    assert result.params == RocGraphParams()
    assert result.auc == pytest.approx(0.8)
    assert result.ci_lower == pytest.approx(0.5159742349)
    assert result.ci_upper == 1.0
    assert result.notes == []
    curve, diagonal = result.figure.data
    assert curve["mode"] == "lines"
    assert curve["showlegend"] is False
    assert curve["line"]["color"] == "#2f6f9f"
    assert curve["line"]["width"] == 2.0
    assert curve["y"] == pytest.approx([1.0, 1.0, 0.8, 0.6, 0.4, 0.2, 0.0])
    assert curve["x"] == pytest.approx([1.0, 0.8, 0.4, 0.2, 0.0, 0.0, 0.0])
    assert diagonal["x"] == [0.0, 1.0]
    assert diagonal["y"] == [0.0, 1.0]
    assert diagonal["line"]["dash"] == "dash"
    assert diagonal["showlegend"] is False
    layout = result.figure.layout
    assert layout["xaxis"]["title"]["text"] == "1 - specificity"
    assert layout["yaxis"]["title"]["text"] == "Sensitivity"
    assert layout["xaxis"]["range"] == [0.0, 1.02]
    assert layout["yaxis"]["range"] == [0.0, 1.02]
    assert "annotations" not in layout
    json.dumps(result.model_dump(), allow_nan=False)


def test_roc_graph_options_style_and_annotation() -> None:
    result = compute_roc_graph(
        _analysis(_ROWS),
        RocGraphParams(
            show_diagonal=False,
            show_auc_annotation=True,
            style=RocGraphStyle(
                color="#aa3300",
                line_width=3.0,
                title="Saved ROC",
                background_color="#fafafa",
            ),
        ),
    )
    assert len(result.figure.data) == 1
    assert result.figure.data[0]["line"]["color"] == "#aa3300"
    assert result.figure.data[0]["line"]["width"] == 3.0
    annotation = result.figure.layout["annotations"][0]
    assert annotation["text"] == "AUC = 0.8000 (CI 0.5160 to 1.0000)"
    assert annotation["showarrow"] is False
    assert result.figure.layout["title"]["text"] == "Saved ROC"


def test_roc_graph_unavailable_analysis_has_note_and_no_curve() -> None:
    result = compute_roc_graph(
        _analysis([["1", None], ["2", None]]),
        RocGraphParams(show_auc_annotation=True),
    )
    assert len(result.figure.data) == 1
    assert result.figure.data[0]["line"]["dash"] == "dash"
    assert any("not available" in note for note in result.notes)
    assert result.figure.layout["annotations"][0]["text"] == "AUC: not available"
    assert result.auc is None


def test_roc_graph_validation() -> None:
    for style in (
        {"line_width": 0.1},
        {"line_width": 11.0},
        {"color": "red"},
        {"x_axis_title": "x" * 201},
    ):
        with pytest.raises(ValueError):
            RocGraphParams(style=style)
    with pytest.raises(ValueError):
        RocGraphParams(analysis={"positive_group": 1, "negative_group": 1})

    from app.services.roc_graphs import _require_roc_table

    class Table:
        kind = "xy"

    with pytest.raises(GraphInputError, match="Column and Grouped"):
        _require_roc_table(Table())  # type: ignore[arg-type]

    class Grouped:
        kind = "grouped"

    _require_roc_table(Grouped())  # type: ignore[arg-type]
