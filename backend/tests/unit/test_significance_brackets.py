from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from app.graphs.brackets import stars_for_p_value
from app.graphs.models import (
    ColumnGraphInput,
    ColumnGraphParams,
    GraphColumnSpec,
    GraphInputError,
    GroupedGraphInput,
    GroupedGraphParams,
    SignificanceBracket,
)
from tests.unit.graph_analysis_support import build_column_graph as compute_column_graph
from tests.unit.graph_analysis_support import build_grouped_graph as compute_grouped_graph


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
            rows=rows if rows is not None else [["1", "3", "5"], ["2", "4", "6"]],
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


def test_stars_follow_alpha_and_conventional_thresholds() -> None:
    assert stars_for_p_value(0.2, 0.05) == "ns"
    assert stars_for_p_value(0.04, 0.05) == "*"
    assert stars_for_p_value(0.005, 0.05) == "**"
    assert stars_for_p_value(0.005, 0.005) == "ns"
    assert stars_for_p_value(0.0005, 0.05) == "***"
    assert stars_for_p_value(0.00005, 0.05) == "****"
    assert stars_for_p_value(0.00005, 0.00001) == "ns"


def test_bracket_source_covers_all_posthoc_methods() -> None:
    method_expected = {
        "tukey-hsd": 3,
        "games-howell": 3,
        "tamhane-t2": 3,
        "fisher-lsd": 3,
        "holm-sidak": 3,
        "dunnett-t3": 3,
        "newman-keuls": 3,
        "dunnett": 2,
        "dunn-posthoc": 3,
        "nemenyi": 3,
    }
    rows = [
        ["1", "5", "9"],
        ["2", "6", "10"],
        ["3", "7", "11"],
        ["4", "8", "12"],
    ]
    columns = [
        GraphColumnSpec(title="A", role="value", group=None),
        GraphColumnSpec(title="B", role="value", group=None),
        GraphColumnSpec(title="C", role="value", group=None),
    ]
    for analysis, expected_count in method_expected.items():
        source = {"analysis": analysis, "params": {}, "only_significant": False}
        if analysis == "nemenyi":
            result = compute_grouped_graph(
                GroupedGraphInput(
                    table_id=1,
                    table_name="Methods",
                    kind="grouped",
                    columns=columns,
                    rows=rows,
                ),
                GroupedGraphParams(
                    significance_brackets=[],
                    bracket_source=source,  # type: ignore[arg-type]
                ),
            )
            annotations = result.figure.layout.get("annotations", [])
        else:
            result = compute_column_graph(
                ColumnGraphInput(
                    table_id=1,
                    table_name="Methods",
                    kind="column",
                    column_titles=["A", "B", "C"],
                    rows=rows,
                ),
                ColumnGraphParams(
                    significance_brackets=[],
                    bracket_source=source,  # type: ignore[arg-type]
                ),
            )
            annotations = result.figure.layout.get("annotations", [])
        assert len(result.brackets) == expected_count, analysis
        assert [annotation["text"] for annotation in annotations] == [
            bracket.label for bracket in result.brackets
        ], analysis
        assert all(
            bracket.label in {"*", "**", "***", "****", "ns"} for bracket in result.brackets
        ), analysis
        json.dumps(result.model_dump(), allow_nan=False)


def test_bracket_source_filters_ns_and_skips_unavailable_comparisons() -> None:
    result = _column_graph(
        [
            {
                "group_a_index": 0,
                "group_b_index": 1,
                "label": "manual",
            }
        ]
    )
    assert result.brackets == result.params.significance_brackets

    filtered = compute_column_graph(
        ColumnGraphInput(
            table_id=1,
            table_name="Methods",
            kind="column",
            column_titles=["A", "B", "C"],
            rows=[["1", "5", "9"], ["2", "6", "10"], ["3", "7", "11"], ["4", "8", "12"]],
        ),
        ColumnGraphParams(
            bracket_source={
                "analysis": "tukey-hsd",
                "params": {"alpha": 0.0000001},
                "only_significant": True,
            }
        ),
    )
    assert filtered.brackets == []
    assert filtered.figure.layout.get("annotations", []) == []

    unavailable = compute_column_graph(
        ColumnGraphInput(
            table_id=1,
            table_name="Methods",
            kind="column",
            column_titles=["A", "B", "C"],
            rows=[["1", "5", None], ["2", "6", None], ["3", "7", None]],
        ),
        ColumnGraphParams(
            bracket_source={
                "analysis": "tukey-hsd",
                "params": {},
                "only_significant": False,
            }
        ),
    )
    assert unavailable.brackets == []
    assert any("unavailable" in note for note in unavailable.notes)


def test_bracket_source_validation_and_incompatible_cases() -> None:
    with pytest.raises(ValidationError, match="either bracket_source"):
        ColumnGraphParams(
            bracket_source={"analysis": "tukey-hsd"},
            significance_brackets=[{"group_a_index": 0, "group_b_index": 1, "label": "*"}],
        )
    with pytest.raises(ValidationError):
        ColumnGraphParams(bracket_source={"analysis": "not-a-method"})

    with pytest.raises(ValueError, match="Grouped tables only"):
        compute_column_graph(
            ColumnGraphInput(
                table_id=1,
                table_name="Methods",
                kind="column",
                column_titles=["A", "B"],
                rows=[["1", "2"], ["2", "3"], ["3", "4"]],
            ),
            ColumnGraphParams(bracket_source={"analysis": "nemenyi"}),
        )
    with pytest.raises(ValueError, match="out of range"):
        compute_column_graph(
            ColumnGraphInput(
                table_id=1,
                table_name="Methods",
                kind="column",
                column_titles=["A", "B"],
                rows=[["1", "2"], ["2", "3"], ["3", "4"]],
            ),
            ColumnGraphParams(
                bracket_source={
                    "analysis": "dunnett",
                    "params": {"control_group_index": 5},
                }
            ),
        )
    with pytest.raises(GraphInputError, match="only supported"):
        compute_column_graph(
            ColumnGraphInput(
                table_id=1,
                table_name="Methods",
                kind="column",
                column_titles=["A", "B"],
                rows=[["1", "2"], ["2", "3"], ["3", "4"]],
            ),
            ColumnGraphParams(
                graph_type="qq",
                bracket_source={"analysis": "tukey-hsd"},
            ),
        )


def test_effect_size_graph_requires_mean_posthoc_source() -> None:
    input_data = ColumnGraphInput(
        table_id=1,
        table_name="Effect Size",
        kind="column",
        column_titles=["A", "B", "C"],
        rows=[["1", "5", "9"], ["2", "6", "10"], ["3", "7", "11"], ["4", "8", "12"]],
    )
    result = compute_column_graph(
        input_data,
        ColumnGraphParams(
            graph_type="effect-size",
            bracket_source={
                "analysis": "tukey-hsd",
                "params": {"confidence_level": 0.9},
                "only_significant": False,
            },
        ),
    )
    trace = result.figure.data[0]
    assert trace["x"]
    assert trace["error_x"]["array"]
    first = trace["customdata"][0]
    assert first[1] == pytest.approx(trace["x"][0] - trace["error_x"]["arrayminus"][0])
    assert first[2] == pytest.approx(trace["x"][0] + trace["error_x"]["array"][0])
    assert first[3] == "90% CI"
    assert (
        "%{customdata[3]}: [%{customdata[1]:.4g}, %{customdata[2]:.4g}]" in trace["hovertemplate"]
    )
    assert result.figure.layout["xaxis"]["title"]["text"] == "Hedges' g"
    assert result.figure.layout["yaxis"]["title"]["text"] == "Comparison"
    assert result.brackets == []

    with pytest.raises(GraphInputError, match="require bracket_source"):
        compute_column_graph(input_data, ColumnGraphParams(graph_type="effect-size"))
    with pytest.raises(GraphInputError, match="mean-comparison"):
        compute_column_graph(
            input_data,
            ColumnGraphParams(
                graph_type="effect-size",
                bracket_source={"analysis": "dunn-posthoc"},
            ),
        )
    with pytest.raises(GraphInputError, match="Manual significance brackets"):
        compute_column_graph(
            input_data,
            ColumnGraphParams(
                graph_type="effect-size",
                significance_brackets=[{"group_a_index": 0, "group_b_index": 1, "label": "*"}],
            ),
        )


def test_rank_interval_graph_requires_rank_posthoc_source() -> None:
    input_data = ColumnGraphInput(
        table_id=1,
        table_name="Rank Intervals",
        kind="column",
        column_titles=["A", "B", "C"],
        rows=[["1", "5", "9"], ["2", "6", "10"], ["3", "7", "11"], ["4", "8", "12"]],
    )
    result = compute_column_graph(
        input_data,
        ColumnGraphParams(
            graph_type="rank-interval",
            bracket_source={
                "analysis": "dunn-posthoc",
                "params": {"confidence_level": 0.9},
                "only_significant": False,
            },
        ),
    )
    trace = result.figure.data[0]
    assert trace["x"]
    assert trace["error_x"]["array"]
    assert trace["customdata"][0][3] == "Pointwise 90% CI"
    assert result.figure.layout["xaxis"]["title"]["text"] == "Mean rank difference"
    assert result.figure.layout["yaxis"]["title"]["text"] == "Comparison"
    assert result.brackets == []

    with pytest.raises(GraphInputError, match="require bracket_source"):
        compute_column_graph(input_data, ColumnGraphParams(graph_type="rank-interval"))
    with pytest.raises(GraphInputError, match="require Dunn or Nemenyi"):
        compute_column_graph(
            input_data,
            ColumnGraphParams(
                graph_type="rank-interval",
                bracket_source={"analysis": "tukey-hsd"},
            ),
        )
    with pytest.raises(GraphInputError, match="Manual significance brackets"):
        compute_column_graph(
            input_data,
            ColumnGraphParams(
                graph_type="rank-interval",
                significance_brackets=[{"group_a_index": 0, "group_b_index": 1, "label": "*"}],
            ),
        )
    with pytest.raises(ValueError, match="Grouped tables only"):
        compute_column_graph(
            input_data,
            ColumnGraphParams(
                graph_type="rank-interval",
                bracket_source={"analysis": "nemenyi"},
            ),
        )


def test_rank_interval_graph_does_not_apply_bracket_limit() -> None:
    titles = [f"G{index}" for index in range(15)]
    rows = [[str(index) for index in range(15)], [str(index + 1) for index in range(15)]]
    result = compute_column_graph(
        ColumnGraphInput(
            table_id=1,
            table_name="Many groups",
            kind="column",
            column_titles=titles,
            rows=rows,
        ),
        ColumnGraphParams(
            graph_type="rank-interval",
            bracket_source={"analysis": "dunn-posthoc"},
        ),
    )
    assert len(result.figure.data[0]["x"]) == 105
    assert result.brackets == []
