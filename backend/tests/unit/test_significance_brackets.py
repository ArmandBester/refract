from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from app.graphs.column import compute_column_graph
from app.graphs.grouped import compute_grouped_graph
from app.graphs.models import (
    ColumnGraphInput,
    ColumnGraphParams,
    GraphColumnSpec,
    GraphInputError,
    GroupedGraphInput,
    GroupedGraphParams,
    SignificanceBracket,
)


def _column_graph(
    brackets: list[dict[str, object]],
    *,
    graph_type: str = "bar",
    rows: list[list[str | None]] | None = None,
) -> object:
    return compute_column_graph(
        ColumnGraphInput(
            table_id=1,
            table_name="Brackets",
            kind="column",
            column_titles=["A", "B", "C"],
            rows=rows
            if rows is not None
            else [["1", "3", "5"], ["2", "4", "6"]],
        ),
        ColumnGraphParams(
            graph_type=graph_type,  # type: ignore[arg-type]
            significance_brackets=brackets,  # type: ignore[arg-type]
        ),
    )


def _grouped_graph(brackets: list[dict[str, object]]) -> object:
    return compute_grouped_graph(
        GroupedGraphInput(
            table_id=1,
            table_name="Brackets",
            kind="grouped",
            columns=[
                GraphColumnSpec(title="A", role="value", group="A"),
                GraphColumnSpec(title="B", role="value", group="B"),
                GraphColumnSpec(title="C", role="value", group="C"),
            ],
            rows=[["1", "3", "5"], ["2", "4", "6"]],
        ),
        GroupedGraphParams(significance_brackets=brackets),  # type: ignore[arg-type]
    )


def test_column_bar_brackets_add_shapes_annotations_and_y_range() -> None:
    result = _column_graph(
        [
            {"group_a_index": 0, "group_b_index": 1, "label": "***", "p_value": 0.0005},
            {"group_a_index": 0, "group_b_index": 2, "label": "ns", "p_value": 0.2},
        ]
    )
    layout = result.figure.layout
    shapes = layout["shapes"]
    annotations = layout["annotations"]
    assert len(shapes) == 6
    assert [annotation["text"] for annotation in annotations] == ["***", "ns"]
    assert annotations[1]["y"] > annotations[0]["y"]
    bracket_y = max(float(shape["y0"]) for shape in shapes)
    assert layout["yaxis"]["range"][1] > bracket_y
    assert layout["yaxis"]["range"][0] <= 0.0
    json.dumps(result.model_dump(), allow_nan=False)


def test_dot_bracket_y_range_keeps_data_minimum() -> None:
    result = _column_graph(
        [{"group_a_index": 0, "group_b_index": 2, "label": "*"}],
        graph_type="dot",
    )
    y_range = result.figure.layout["yaxis"]["range"]
    assert y_range[0] <= 1.0
    assert y_range[1] > 6.0


def test_grouped_bar_brackets_add_shapes_and_annotations() -> None:
    result = _grouped_graph(
        [
            {"group_a_index": 0, "group_b_index": 2, "label": "*", "p_value": 0.03},
        ]
    )
    layout = result.figure.layout
    assert len(layout["shapes"]) == 3
    assert layout["annotations"][0]["text"] == "*"
    assert layout["annotations"][0]["x"] == 1.0
    assert result.params.significance_brackets[0].label == "*"
    json.dumps(result.model_dump(), allow_nan=False)


def test_bracket_validation_rejects_bad_targets_and_graphs() -> None:
    with pytest.raises(ValidationError, match="different categories"):
        SignificanceBracket(group_a_index=1, group_b_index=1, label="*")
    with pytest.raises(ValidationError):
        SignificanceBracket(group_a_index=0, group_b_index=1, label="*", p_value=1.5)

    with pytest.raises(GraphInputError, match="does not exist"):
        _column_graph([{"group_a_index": 0, "group_b_index": 3, "label": "*"}])
    with pytest.raises(GraphInputError, match="Only one significance bracket"):
        _column_graph(
            [
                {"group_a_index": 0, "group_b_index": 1, "label": "*"},
                {"group_a_index": 1, "group_b_index": 0, "label": "**"},
            ]
        )
    for graph_type in ("qq", "histogram"):
        with pytest.raises(GraphInputError, match="only supported"):
            _column_graph(
                [{"group_a_index": 0, "group_b_index": 1, "label": "*"}],
                graph_type=graph_type,
            )


def test_bracket_is_skipped_when_a_category_has_no_data() -> None:
    result = _column_graph(
        [
            {"group_a_index": 0, "group_b_index": 1, "label": "*"},
            {"group_a_index": 0, "group_b_index": 2, "label": "**"},
        ],
        rows=[["1", "3", None], ["2", "4", None]],
    )
    layout = result.figure.layout
    assert len(layout["shapes"]) == 3
    assert len(layout["annotations"]) == 1
    assert any("skipped" in note for note in result.notes)
