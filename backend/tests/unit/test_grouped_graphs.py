from __future__ import annotations

import json

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from pydantic import ValidationError

from app.graphs.models import (
    GraphColumnSpec,
    GraphInputError,
    GroupedGraphInput,
    GroupedGraphParams,
    GroupedGraphResult,
    GroupedGraphStyle,
)
from app.stats.descriptive import (
    ColumnStats,
    DescriptiveInput,
    DescriptiveParams,
    compute_descriptive,
)
from tests.unit.graph_analysis_support import build_grouped_graph as compute_grouped_graph


def run_grouped(
    columns: list[tuple[str, str | None]],
    rows: list[list[str | None]],
    **params: object,
) -> GroupedGraphResult:
    return compute_grouped_graph(
        GroupedGraphInput(
            table_id=11,
            table_name="Grouped data",
            kind="grouped",
            columns=[
                GraphColumnSpec(title=title, role="value", group=group) for title, group in columns
            ],
            rows=rows,
        ),
        GroupedGraphParams(**params),  # type: ignore[arg-type]
    )


def descriptive(values: list[float], *, confidence_level: float = 0.95) -> ColumnStats:
    result = compute_descriptive(
        DescriptiveInput(
            table_id=0,
            table_name="Reference",
            kind="column",
            column_titles=["Group"],
            rows=[[str(value)] for value in values],
        ),
        DescriptiveParams(
            confidence_level=confidence_level,
            frequency_bins=1,
            alpha=0.05,
        ),
    )
    return result.columns[0]


def test_grouped_bars_pool_replicate_columns_by_group_header() -> None:
    result = run_grouped(
        [
            ("Control", "Set A"),
            ("Control", "Set A"),
            ("Treated", "Set B"),
            ("Solo", None),
        ],
        [
            ["1", "2", "5", "7"],
            ["3", "4", "6", "8"],
            ["5", None, "9", None],
        ],
    )
    assert result.params.graph_type == "bar"
    assert result.params.bar_statistic == "mean"
    assert result.params.error_bar == "sd"
    assert result.params.confidence_level == 0.95
    assert result.params.show_labels is True
    assert result.params.style.x_axis_title == "Groups"
    assert result.params.style.y_axis_title == "Value"
    assert result.figure.layout["xaxis"]["ticktext"] == ["Set A", "Set B", "Solo"]

    set_a = descriptive([1.0, 3.0, 5.0, 2.0, 4.0])
    set_b = descriptive([5.0, 6.0, 9.0])
    solo = descriptive([7.0, 8.0])
    expected = [set_a, set_b, solo]
    assert [(g.group_index, g.title, g.column_indices) for g in result.groups] == [
        (0, "Set A", [0, 1]),
        (1, "Set B", [2]),
        (2, "Solo", [3]),
    ]
    assert [(g.n, g.missing, g.non_numeric) for g in result.groups] == [
        (5, 1, 0),
        (3, 0, 0),
        (2, 1, 0),
    ]
    for position, (trace, stats, group) in enumerate(
        zip(result.figure.data, expected, result.groups, strict=True)
    ):
        assert trace["type"] == "bar"
        assert trace["x"] == [float(position)]
        assert trace["y"] == [pytest.approx(stats.mean)]
        assert trace["error_y"]["array"] == [pytest.approx(stats.sd)]
        assert trace["text"] == [f"mean = {stats.mean:.6g}, n = {group.n}"]
        assert trace["textposition"] == "outside"
        assert trace["cliponaxis"] is False
        assert group.available is True
        assert result.notes == []
    json.dumps(result.model_dump(), allow_nan=False)


def test_grouped_mean_error_bar_variants_and_median_validation() -> None:
    values = [2.0, 4.0, 4.0, 4.0, 5.0, 5.0, 7.0, 9.0]
    rows = [[str(value)] for value in values]
    stats = descriptive(values)

    for error_bar, expected_error in (
        ("sd", stats.sd),
        ("sem", stats.sem),
        ("ci", (stats.ci_upper - stats.ci_lower) / 2.0),
    ):
        result = run_grouped(
            [("Group", None)],
            rows,
            error_bar=error_bar,
            confidence_level=0.95,
        )
        trace = result.figure.data[0]
        assert trace["y"] == [pytest.approx(stats.mean)]
        assert trace["error_y"]["array"] == [pytest.approx(expected_error)]

    no_labels = run_grouped(
        [("Group", None)],
        rows,
        error_bar="none",
        show_labels=False,
    )
    trace = no_labels.figure.data[0]
    assert "error_y" not in trace
    assert "text" not in trace

    median = run_grouped(
        [("Group", None)],
        rows,
        bar_statistic="median",
        error_bar="none",
    )
    trace = median.figure.data[0]
    assert trace["y"] == [pytest.approx(stats.median)]
    assert trace["text"] == [f"median = {stats.median:.6g}, n = 8"]

    with pytest.raises(ValidationError, match="Error bars are only available"):
        GroupedGraphParams(bar_statistic="median", error_bar="sd")


def test_grouped_unavailable_groups_notes_and_cell_counts() -> None:
    single = run_grouped([("One", None)], [["5"]], error_bar="sd")
    trace = single.figure.data[0]
    assert trace["y"] == [5.0]
    assert "error_y" not in trace
    assert single.groups[0].available is True
    assert any(
        "Error bar could not be computed for this group" in n for n in single.groups[0].notes
    )

    empty = run_grouped([("Empty", "Set E")], [[None], [""], ["abc"]])
    group = empty.groups[0]
    assert group.available is False
    assert group.note == "No numeric values"
    assert (group.n, group.missing, group.non_numeric) == (0, 2, 1)
    assert any("non-numeric or non-finite" in note for note in group.notes)
    assert empty.figure.data == []
    assert empty.notes == ["No groups could be plotted for this graph."]

    mixed = run_grouped(
        [("A", "Set A"), ("B", "Set A")],
        [["1", "2"], ["abc", "3"], [None, "NaN"]],
    )
    group = mixed.groups[0]
    assert group.column_indices == [0, 1]
    assert (group.n, group.missing, group.non_numeric) == (3, 1, 2)
    assert any("2 non-numeric or non-finite" in note for note in group.notes)
    assert group.available is True


def test_group_labels_are_trimmed_and_blank_groups_use_column_titles() -> None:
    result = run_grouped(
        [
            ("First", " Set A "),
            ("Second", "Set A"),
            ("Standalone", "   "),
        ],
        [["1", "2", "3"], ["4", "5", "6"]],
    )
    assert [g.title for g in result.groups] == ["Set A", "Standalone"]
    assert [g.column_indices for g in result.groups] == [[0, 1], [2]]
    assert result.figure.layout["xaxis"]["ticktext"] == ["Set A", "Standalone"]


def test_grouped_style_is_applied_and_user_text_is_escaped() -> None:
    style = GroupedGraphStyle(
        color="#aa3300",
        background_color="#000000",
        font_family="Georgia, serif",
        font_size=16.0,
        title="<b>Title</b>",
        x_axis_title="X & Y",
        y_axis_title="<Z>",
        point_shape="diamond",
        point_size=12.0,
    )
    result = run_grouped(
        [("<script>alert(1)</script>", "A & B")],
        [["1"], ["2"]],
        style=style,
    )
    layout = result.figure.layout
    assert layout["title"]["text"] == "&lt;b&gt;Title&lt;/b&gt;"
    assert layout["paper_bgcolor"] == "#000000"
    assert layout["plot_bgcolor"] == "#000000"
    assert layout["font"] == {"family": "Georgia, serif", "size": 16.0}
    assert layout["xaxis"]["title"]["text"] == "X &amp; Y"
    assert layout["yaxis"]["title"]["text"] == "&lt;Z&gt;"
    assert layout["xaxis"]["ticktext"] == ["A &amp; B"]
    assert layout["template"] == {}
    trace = result.figure.data[0]
    assert trace["marker"] == {"color": "#aa3300"}
    assert trace["hovertemplate"].startswith("A &amp; B<br>")
    assert result.params.style.point_shape == "diamond"
    assert result.params.style.point_size == 12.0
    json.dumps(result.model_dump(), allow_nan=False)


def test_grouped_invalid_inputs_and_params_are_rejected() -> None:
    with pytest.raises(GraphInputError, match="Grouped graphs are supported for Grouped tables"):
        compute_grouped_graph(
            GroupedGraphInput(
                table_id=1,
                table_name="Column",
                kind="column",
                columns=[GraphColumnSpec(title="A")],
                rows=[],
            ),
            GroupedGraphParams(),
        )
    with pytest.raises(GraphInputError, match="no columns"):
        compute_grouped_graph(
            GroupedGraphInput(
                table_id=1,
                table_name="Grouped",
                kind="grouped",
                columns=[],
                rows=[],
            ),
            GroupedGraphParams(),
        )
    with pytest.raises(GraphInputError, match="only allow value columns"):
        compute_grouped_graph(
            GroupedGraphInput(
                table_id=1,
                table_name="Grouped",
                kind="grouped",
                columns=[GraphColumnSpec(title="X", role="x")],
                rows=[],
            ),
            GroupedGraphParams(),
        )
    for params in (
        {"graph_type": "line"},
        {"confidence_level": 1.5},
        {"style": {"color": "red"}},
        {"style": {"font_size": 1}},
        {"style": {"point_size": 100}},
    ):
        with pytest.raises(ValidationError):
            GroupedGraphParams(**params)  # type: ignore[arg-type]


def test_grouped_extreme_finite_values_are_json_safe() -> None:
    rows = [["1e308"], ["-1e308"], ["0"], ["1e307"]]
    result = run_grouped([("Extreme", None)], rows)
    json.dumps(result.model_dump(), allow_nan=False)
    json.dumps(result.figure.model_dump(), allow_nan=False)


@settings(max_examples=20, deadline=None)
@given(
    values=st.lists(
        st.floats(min_value=-1e6, max_value=1e6, allow_nan=False, allow_infinity=False),
        min_size=1,
        max_size=20,
    )
)
def test_grouped_outputs_are_json_safe_and_bar_is_bounded(values: list[float]) -> None:
    rows = [[str(value)] for value in values]
    result = run_grouped([("Group", None)], rows)
    json.dumps(result.model_dump(), allow_nan=False)
    trace = result.figure.data[0]
    assert min(values) - 1e-9 <= trace["y"][0] <= max(values) + 1e-9
    if "error_y" in trace:
        assert trace["error_y"]["array"][0] >= 0
