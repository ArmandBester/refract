from __future__ import annotations

import json
import math
from itertools import zip_longest

import pytest
from pydantic import ValidationError

from app.graphs.models import (
    VolcanoGraphParams,
    VolcanoGraphStyle,
)
from app.graphs.volcano import compute_volcano_graph
from app.stats.multiple_t import (
    MultipleTColumn,
    MultipleTInput,
    MultipleTParams,
    MultipleTResult,
    compute_multiple_t,
)

Cell = float | None | str

CONTROL = [10.0, 10.1, 9.9, 10.2, 9.8, 10.0]
HIGH = [12.0, 12.1, 11.9, 12.2, 11.8, 12.0]
LOW = [8.0, 8.1, 7.9, 8.2, 7.8, 8.0]
SIMILAR = [10.0, 10.2, 9.8, 10.1, 9.9, 10.0]


def _cell(value: Cell) -> str | None:
    return value if value is None or isinstance(value, str) else str(value)


def _multiple_result(
    columns: list[list[Cell]],
    titles: list[str],
    *,
    kind: str = "column",
    groups: list[str | None] | None = None,
    **params: object,
) -> MultipleTResult:
    group_labels = groups if groups is not None else [None] * len(columns)
    rows = [[_cell(value) for value in row] for row in zip_longest(*columns, fillvalue=None)]
    return compute_multiple_t(
        MultipleTInput(
            table_id=21,
            table_name="Volcano data",
            kind=kind,
            columns=[
                MultipleTColumn(title=title, group=group)
                for title, group in zip(titles, group_labels, strict=True)
            ],
            rows=rows,
        ),
        MultipleTParams(**params),  # type: ignore[arg-type]
    )


def _analysis() -> MultipleTResult:
    return _multiple_result(
        [CONTROL, HIGH, LOW, SIMILAR],
        ["Control", "High", "Low", "Similar"],
        comparison_mode="vs_control",
        control_group=0,
    )


def test_volcano_defaults_points_traces_and_reference_lines() -> None:
    analysis = _analysis()
    params = VolcanoGraphParams(analysis=analysis.params)
    result = compute_volcano_graph(analysis, params)
    assert result.params == params
    assert result.params.effect_metric == "mean_difference"
    assert result.params.p_value_type == "adjusted"
    assert result.params.alpha == 0.05
    assert result.params.effect_threshold == 0.0
    assert result.params.show_labels is True
    assert result.params.style.color == "#b23a48"
    assert result.params.style.down_color == "#2f6f9f"
    assert result.params.style.non_significant_color == "#9aa5b1"
    assert result.params.style.x_axis_title == "Effect size"
    assert result.params.style.y_axis_title == "-log10(p-value)"
    assert result.table_id == 21 and result.table_name == "Volcano data"

    assert len(result.points) == 3
    high_point, low_point, similar_point = result.points
    assert high_point.group_a_title == "High"
    assert high_point.group_b_title == "Control"
    assert high_point.direction == "up"
    assert high_point.significant is True
    assert high_point.effect is not None and high_point.effect > 0
    assert low_point.direction == "down"
    assert low_point.significant is True
    assert low_point.effect is not None and low_point.effect < 0
    assert similar_point.direction == "none"
    assert similar_point.significant is False
    for point in result.points:
        assert point.available is True
        assert point.p_value is not None
        assert point.neg_log10_p is not None
        assert point.neg_log10_p == pytest.approx(-math.log10(point.p_value))

    traces = result.figure.data
    assert [trace["name"] for trace in traces] == [
        "Up (significant)",
        "Down (significant)",
        "Not significant",
    ]
    assert [trace["marker"]["color"] for trace in traces] == [
        "#b23a48",
        "#2f6f9f",
        "#9aa5b1",
    ]
    assert traces[0]["x"] == [pytest.approx(high_point.effect)]
    assert traces[1]["x"] == [pytest.approx(low_point.effect)]
    assert traces[2]["x"] == [pytest.approx(similar_point.effect)]
    assert traces[0]["mode"] == "markers+text"
    assert traces[0]["text"] == ["High vs Control"]
    assert "p (adjusted)" in traces[0]["hovertemplate"]

    layout = result.figure.layout
    assert layout["showlegend"] is True
    assert layout["xaxis"]["title"]["text"] == "Effect size"
    assert layout["yaxis"]["title"]["text"] == "-log10(p-value)"
    shapes = layout["shapes"]
    assert len(shapes) == 2
    assert shapes[0]["y0"] == pytest.approx(-math.log10(0.05))
    assert shapes[1]["x0"] == 0.0
    assert result.notes == []
    json.dumps(result.model_dump(), allow_nan=False)


def test_volcano_p_value_type_effect_metric_alpha_thresholds_and_labels() -> None:
    analysis = _analysis()
    raw = compute_volcano_graph(
        analysis,
        VolcanoGraphParams(analysis=analysis.params, p_value_type="raw"),
    )
    adjusted = compute_volcano_graph(
        analysis,
        VolcanoGraphParams(analysis=analysis.params, p_value_type="adjusted"),
    )
    for point, comparison in zip(raw.points, analysis.comparisons, strict=True):
        assert point.p_value == pytest.approx(comparison.p_value)
    for point, comparison in zip(adjusted.points, analysis.comparisons, strict=True):
        assert point.p_value == pytest.approx(comparison.adjusted_p_value)

    d_effect = compute_volcano_graph(
        analysis,
        VolcanoGraphParams(analysis=analysis.params, effect_metric="cohens_d"),
    )
    for point, comparison in zip(d_effect.points, analysis.comparisons, strict=True):
        assert point.effect == pytest.approx(comparison.effect_size)

    custom = compute_volcano_graph(
        analysis,
        VolcanoGraphParams(
            analysis=analysis.params,
            alpha=0.01,
            effect_threshold=1.5,
            show_labels=False,
        ),
    )
    assert all(point.significant for point in custom.points[:2])
    traces = custom.figure.data
    assert all(trace["mode"] == "markers" for trace in traces)
    assert all("text" not in trace for trace in traces)
    shapes = custom.figure.layout["shapes"]
    assert len(shapes) == 3
    assert shapes[0]["y0"] == pytest.approx(2.0)
    assert sorted(shape["x0"] for shape in shapes[1:]) == [-1.5, 1.5]

    different_alpha = compute_volcano_graph(
        analysis,
        VolcanoGraphParams(analysis=analysis.params, alpha=0.5),
    )
    # Volcano alpha only drives the plot; it does not re-run the analysis.
    assert different_alpha.points[0].significant is True
    assert any("Volcano significance uses volcano alpha" in note for note in different_alpha.notes)


def test_volcano_grouped_tables_style_escaping_and_pooling() -> None:
    analysis = _multiple_result(
        [[10.0, 10.2, 9.8], [10.1, 9.9, 10.0], [13.0, 13.2, 12.8], [13.1, 12.9, 13.0]],
        ["A1", "A2", "B1", "B2"],
        kind="grouped",
        groups=["<A>", "<A>", "B & B", "B & B"],
    )
    params = VolcanoGraphParams(
        analysis=analysis.params,
        style=VolcanoGraphStyle(
            color="#aa3300",
            down_color="#0033aa",
            non_significant_color="#777777",
            background_color="#fafafa",
            font_family="Georgia, serif",
            font_size=16,
            title="<b>Volcano</b>",
            x_axis_title="X & Y",
            y_axis_title="<Z>",
            point_shape="diamond",
            point_size=12,
        ),
    )
    result = compute_volcano_graph(analysis, params)
    assert result.kind == "grouped"
    assert result.points[0].group_a_title == "<A>"
    assert result.points[0].group_b_title == "B & B"
    assert result.points[0].direction == "down"
    trace = result.figure.data[0]
    assert trace["name"] == "Down (significant)"
    assert trace["marker"]["color"] == "#0033aa"
    assert trace["marker"]["size"] == 12.0
    assert trace["marker"]["symbol"] == "diamond"
    assert trace["text"] == ["&lt;A&gt; vs B &amp; B"]
    layout = result.figure.layout
    assert layout["paper_bgcolor"] == "#fafafa"
    assert layout["font"]["family"] == "Georgia, serif"
    assert layout["title"]["text"] == "&lt;b&gt;Volcano&lt;/b&gt;"
    assert layout["xaxis"]["title"]["text"] == "X &amp; Y"
    assert layout["yaxis"]["title"]["text"] == "&lt;Z&gt;"


def test_volcano_unavailable_points_and_underflow_floor() -> None:
    sparse_analysis = _multiple_result(
        [[1.0, 2.0, 3.0, 4.0], [5.0, 6.0, 7.0, 8.0], [9.0]],
        ["A", "B", "Single"],
    )
    sparse = compute_volcano_graph(
        sparse_analysis,
        VolcanoGraphParams(analysis=sparse_analysis.params),
    )
    unavailable = [point for point in sparse.points if not point.available]
    assert len(unavailable) == 2
    assert all(point.direction is None and point.significant is None for point in unavailable)
    assert any("2 comparison(s) were unavailable" in note for note in sparse.notes)
    assert len(sparse.figure.data) == 1

    all_sparse = _multiple_result([[1.0], [2.0]], ["A", "B"])
    none_plot = compute_volcano_graph(
        all_sparse,
        VolcanoGraphParams(analysis=all_sparse.params),
    )
    assert none_plot.figure.data == []
    assert any("No comparisons could be plotted" in note for note in none_plot.notes)

    analysis = _analysis()
    first = analysis.comparisons[0].model_copy(update={"p_value": 0.0})
    floored_analysis = analysis.model_copy(
        update={"comparisons": [first, *analysis.comparisons[1:]]}
    )
    floored = compute_volcano_graph(
        floored_analysis,
        VolcanoGraphParams(analysis=floored_analysis.params, p_value_type="raw"),
    )
    assert floored.points[0].neg_log10_p == 300.0
    assert math.isfinite(floored.points[0].neg_log10_p or 0.0)
    assert any("underflowed to zero" in note for note in floored.notes)
    json.dumps(floored.model_dump(), allow_nan=False)


def test_volcano_params_validation() -> None:
    params = VolcanoGraphParams()
    assert params.analysis == MultipleTParams()
    for payload in (
        {"alpha": 0.0},
        {"alpha": 1.0},
        {"effect_threshold": float("inf")},
        {"effect_threshold": float("nan")},
        {"effect_metric": "odds_ratio"},
        {"p_value_type": "bogus"},
        {"style": {"color": "red"}},
        {"style": {"down_color": "#12345"}},
        {"style": {"font_size": 1}},
        {"analysis": {"test": "paired_t"}},
    ):
        with pytest.raises(ValidationError):
            VolcanoGraphParams.model_validate(payload)
