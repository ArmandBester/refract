from __future__ import annotations

import json
from typing import Any

import pytest

from app.graphs.models import GraphInputError
from app.graphs.survival import compute_survival_graph
from app.graphs.survival_models import SurvivalGraphParams, SurvivalGraphStyle
from app.stats.survival import (
    SurvivalColumn,
    SurvivalInput,
    SurvivalParams,
    _format_p_value,
    _format_statistic,
    compute_survival,
)


def _analysis(
    rows: list[list[str | None]],
    *,
    columns: list[SurvivalColumn] | None = None,
    kind: str = "survival",
) -> Any:
    data = SurvivalInput(
        table_id=11,
        table_name="Times",
        kind=kind,
        columns=columns
        if columns is not None
        else [
            SurvivalColumn(title="Time", role="time"),
            SurvivalColumn(title="Event", role="event"),
            SurvivalColumn(title="Group", role="group"),
        ],
        rows=rows,
    )
    return compute_survival(data, SurvivalParams())


def _curves(result: Any) -> list[dict[str, Any]]:
    return [trace for trace in result.figure.data if trace.get("showlegend") is True]


def _censor_traces(result: Any) -> list[dict[str, Any]]:
    return [trace for trace in result.figure.data if trace.get("showlegend") is False]


def test_survival_graph_steps_and_censor_ticks() -> None:
    analysis = _analysis(
        [
            ["1", "1", "A"],
            ["2", "0", "A"],
            ["3", "1", "A"],
            ["1", "1", "B"],
            ["2", "1", "B"],
            ["4", "0", "B"],
        ]
    )
    result = compute_survival_graph(analysis, SurvivalGraphParams())
    assert result.groups == ["A", "B"]

    first, second = _curves(result)
    assert first["name"] == "A"
    assert first["x"] == pytest.approx([1.0, 1.0, 2.0, 2.0, 3.0, 3.0])
    assert first["y"] == pytest.approx([1.0, 2 / 3, 2 / 3, 2 / 3, 2 / 3, 0.0])
    assert second["name"] == "B"
    assert second["x"] == pytest.approx([1.0, 1.0, 2.0, 2.0, 4.0, 4.0])
    assert second["y"] == pytest.approx([1.0, 2 / 3, 2 / 3, 1 / 3, 1 / 3, 1 / 3])

    censor = _censor_traces(result)
    assert len(censor) == 2
    assert censor[0]["name"] == "A censored"
    assert censor[0]["x"] == [2.0, 2.0]
    assert censor[0]["y"] == pytest.approx([2 / 3 - 0.02, 2 / 3 + 0.02])
    assert censor[1]["name"] == "B censored"
    assert censor[1]["x"] == [4.0, 4.0]
    assert censor[1]["y"] == pytest.approx([1 / 3 - 0.02, 1 / 3 + 0.02])
    assert result.figure.layout["xaxis"]["title"]["text"] == "Time"
    assert result.figure.layout["yaxis"]["title"]["text"] == "Survival probability"
    json.dumps(result.model_dump(), allow_nan=False)


def test_survival_graph_single_group_without_censor_marks() -> None:
    analysis = _analysis([["1", "1", "A"], ["2", "1", "A"]])
    result = compute_survival_graph(analysis, SurvivalGraphParams())
    assert len(result.groups) == 1
    assert len(result.figure.data) == 1
    assert _censor_traces(result) == []
    assert result.figure.layout["showlegend"] is True


def test_survival_graph_empty_zero_time_and_notes() -> None:
    empty = compute_survival_graph(
        _analysis([["", "", ""], ["0", "1", "A"]]), SurvivalGraphParams()
    )
    assert empty.groups == []
    assert empty.figure.data == []
    assert empty.figure.layout["showlegend"] is False
    assert any("time 0" in note for note in empty.notes)
    assert any("no rows to plot" in note for note in empty.notes)

    noted = compute_survival_graph(
        _analysis([["1", "1", "A"], ["0", "0", "A"]]), SurvivalGraphParams()
    )
    assert any("time 0" in note for note in noted.notes)


def test_survival_graph_colors_repeat_and_notes_more_than_50_groups() -> None:
    rows = [["1", "1", "A"], ["2", "1", "B"], ["3", "1", "C"]]
    params = SurvivalGraphParams(style=SurvivalGraphStyle(series_colors=["#aa3300", "#0033aa"]))
    result = compute_survival_graph(_analysis(rows), params)
    colors = [trace["line"]["color"] for trace in _curves(result)]
    assert colors == ["#aa3300", "#0033aa", "#aa3300"]

    plain = compute_survival_graph(_analysis(rows), SurvivalGraphParams())
    assert [trace["line"]["color"] for trace in _curves(plain)] == ["#2f6f9f"] * 3

    many_rows = [[str(index + 1), "1", f"G{index}"] for index in range(51)]
    many = compute_survival_graph(_analysis(many_rows), SurvivalGraphParams())
    assert len(many.groups) == 51
    assert any("51 groups" in note for note in many.notes)
    with_colors = compute_survival_graph(
        _analysis(many_rows),
        SurvivalGraphParams(style=SurvivalGraphStyle(series_colors=["#aa3300"])),
    )
    assert any("later groups repeat colors" in note for note in with_colors.notes)


def test_survival_graph_style_validation_and_wrong_kind() -> None:
    for style in (
        {"color": "red"},
        {"series_colors": ["#112233"] * 51},
        {"line_width": 0.4},
        {"line_width": 10.1},
        {"censor_tick_size": 0.0},
        {"censor_tick_size": 0.21},
    ):
        with pytest.raises(ValueError):
            SurvivalGraphParams(style=style)
    with pytest.raises(GraphInputError, match="Survival graphs"):
        from app.services.survival_graphs import _require_survival_table

        class Table:
            kind = "column"

        _require_survival_table(Table())  # type: ignore[arg-type]

    result = compute_survival_graph(
        _analysis([["1", "1", "A & <B>"]], columns=None),
        SurvivalGraphParams(style=SurvivalGraphStyle(title="A & <B>", censor_tick_size=0.05)),
    )
    assert result.figure.layout["title"]["text"] == "A &amp; &lt;B&gt;"
    assert _curves(result)[0]["name"] == "A &amp; &lt;B&gt;"


def test_survival_graph_median_and_log_rank_annotations() -> None:
    analysis = _analysis(
        [
            ["1", "1", "A"],
            ["2", "0", "A"],
            ["3", "1", "A"],
            ["1", "1", "B"],
            ["2", "1", "B"],
            ["4", "0", "B"],
        ]
    )
    result = compute_survival_graph(
        analysis,
        SurvivalGraphParams(show_median_annotations=True, show_log_rank_annotation=True),
    )
    annotations = result.figure.layout["annotations"]
    assert len(annotations) == 2
    assert annotations[0]["text"] == "Median survival: A = 3, B = 2"
    log_rank = analysis.log_rank
    expected_log_rank = (
        f"Log-rank: \u03c7\u00b2 = {_format_statistic(log_rank.statistic)}, "
        f"df = {log_rank.df}, p = {_format_p_value(log_rank.p_value)}"
    )
    assert annotations[1]["text"] == expected_log_rank
    assert annotations[0]["xref"] == "paper"
    assert annotations[0]["y"] == 1.02
    assert annotations[0].get("yshift", 0) > 0
    assert all(annotation["showarrow"] is False for annotation in annotations)


def test_survival_graph_annotations_absent_by_default() -> None:
    analysis = _analysis([["1", "1", "A"], ["2", "1", "A"], ["3", "1", "B"], ["4", "1", "B"]])
    result = compute_survival_graph(analysis, SurvivalGraphParams())
    assert "annotations" not in result.figure.layout


def test_survival_graph_median_not_reached_and_log_rank_unavailable() -> None:
    analysis = _analysis([["1", "0", "A"]])
    result = compute_survival_graph(
        analysis,
        SurvivalGraphParams(show_median_annotations=True, show_log_rank_annotation=True),
    )
    annotations = result.figure.layout["annotations"]
    assert annotations[0]["text"] == "Median survival: A = not reached"
    assert annotations[1]["text"] == "Log-rank test: not available"


def test_survival_graph_median_annotation_escapes_group_once() -> None:
    analysis = _analysis([["1", "1", "A & <B>"], ["2", "1", "A & <B>"]])
    result = compute_survival_graph(analysis, SurvivalGraphParams(show_median_annotations=True))
    annotations = result.figure.layout["annotations"]
    median = analysis.curves[0].median_survival
    assert median is not None
    assert annotations[0]["text"] == (
        f"Median survival: A &amp; &lt;B&gt; = {_format_statistic(median)}"
    )
