from __future__ import annotations

import json
from typing import Any

import pytest

from app.graphs.models import GraphInputError
from app.graphs.pie import compute_pie_graph
from app.graphs.pie_models import DEFAULT_PIE_COLORS, PieGraphParams, PieGraphStyle
from app.stats.parts_of_whole import (
    PartsOfWholeColumn,
    PartsOfWholeInput,
    PartsOfWholeParams,
    compute_parts_of_whole,
)


def _analysis(rows: list[list[str | None]]) -> Any:
    data = PartsOfWholeInput(
        table_id=9,
        table_name="Shares",
        kind="parts_of_whole",
        columns=[
            PartsOfWholeColumn(title="Label", role="label"),
            PartsOfWholeColumn(title="Value", role="value"),
        ],
        rows=rows,
    )
    return compute_parts_of_whole(data, PartsOfWholeParams())


def test_pie_graph_defaults_labels_colors_and_hole() -> None:
    result = compute_pie_graph(_analysis([["A", "1"], ["B", "3"]]), PieGraphParams())
    assert result.labels == ["A", "B"]
    assert result.values == [1.0, 3.0]
    trace = result.figure.data[0]
    assert trace["type"] == "pie"
    assert trace["labels"] == ["A", "B"]
    assert trace["values"] == [1.0, 3.0]
    assert trace["hole"] == 0.0
    assert trace["sort"] is False
    assert trace["textinfo"] == "label+percent"
    assert trace["marker"]["colors"] == DEFAULT_PIE_COLORS[:2]
    assert result.figure.layout["showlegend"] is True
    assert result.notes == []
    json.dumps(result.model_dump(), allow_nan=False)


def test_pie_graph_donut_and_options() -> None:
    result = compute_pie_graph(
        _analysis([["A", "1"], ["B", "3"]]),
        PieGraphParams(
            graph_type="donut",
            hole=0.6,
            show_labels=False,
            show_legend=False,
            style=PieGraphStyle(series_colors=["#aa3300", "#0033aa"]),
        ),
    )
    trace = result.figure.data[0]
    assert trace["hole"] == 0.6
    assert trace["textinfo"] == "none"
    assert trace["marker"]["colors"] == ["#aa3300", "#0033aa"]
    assert result.figure.layout["showlegend"] is False


def test_pie_graph_empty_or_zero_total_has_no_trace_and_note() -> None:
    result = compute_pie_graph(_analysis([["A", "0"]]), PieGraphParams())
    assert result.figure.data == []
    assert result.labels == ["A"]
    assert any("no non-zero slices" in note for note in result.notes)


def test_pie_graph_repeats_colors_and_notes_more_than_50_slices() -> None:
    rows = [[f"P{index}", "1"] for index in range(51)]
    result = compute_pie_graph(
        _analysis(rows),
        PieGraphParams(style=PieGraphStyle(series_colors=["#aa3300", "#0033aa"])),
    )
    colors = result.figure.data[0]["marker"]["colors"]
    assert colors[0] == "#aa3300"
    assert colors[1] == "#0033aa"
    assert colors[2] == "#aa3300"
    assert colors[49] == "#0033aa"
    assert colors[50] == "#aa3300"
    assert any("51 slices" in note for note in result.notes)


def test_pie_graph_escapes_labels_and_validates_style() -> None:
    result = compute_pie_graph(_analysis([["A & <B>", "1"]]), PieGraphParams())
    assert result.figure.data[0]["labels"] == ["A &amp; &lt;B&gt;"]
    for style in (
        {"series_colors": []},
        {"series_colors": ["red"]},
        {"series_colors": ["#112233"] * 51},
    ):
        with pytest.raises(ValueError):
            PieGraphParams(style=style)
    for hole in (0.0, 1.0, -0.1):
        with pytest.raises(ValueError):
            PieGraphParams(hole=hole)
    with pytest.raises(GraphInputError, match="Parts-of-whole"):
        from app.services.pie_graphs import _require_parts_of_whole_table

        class Table:
            kind = "column"

        _require_parts_of_whole_table(Table())  # type: ignore[arg-type]
