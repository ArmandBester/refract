from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from app.graphs.contingency import compute_contingency_graph
from app.graphs.contingency_models import (
    ContingencyGraphParams,
    ContingencyGraphStyle,
)
from app.graphs.models import GraphInputError
from app.stats.contingency_models import ContingencyColumn, ContingencyInput


def _input(
    rows: list[list[str | None]],
    *,
    titles: list[str] | None = None,
    label_title: str = "Row",
    kind: str = "contingency",
) -> ContingencyInput:
    column_titles = titles if titles is not None else ["Column 1", "Column 2"]
    columns = [ContingencyColumn(title=label_title, role="label")]
    columns.extend(ContingencyColumn(title=title, role="value") for title in column_titles)
    width = len(columns)
    padded = [list(row) + [None] * (width - len(row)) for row in rows]
    return ContingencyInput(
        table_id=79,
        table_name="Counts",
        kind=kind,
        columns=columns,
        rows=padded,
    )


def test_contingency_graph_defaults_traces_layout_and_json() -> None:
    data = _input([["Exposed", "20", "10"], ["Unexposed", "8", "22"]])
    params = ContingencyGraphParams()
    result = compute_contingency_graph(data, params)

    assert result.params == params
    assert result.params.show_labels is True
    assert result.params.style.color == "#2f6f9f"
    assert result.params.style.x_axis_title == "Rows"
    assert result.params.style.y_axis_title == "Count"
    assert result.params.style.series_colors == []
    assert result.table_id == 79
    assert result.table_name == "Counts"
    assert result.kind == "contingency"
    assert result.row_labels == ["Exposed", "Unexposed"]
    assert result.column_labels == ["Column 1", "Column 2"]
    assert result.counts == [[20, 10], [8, 22]]
    assert result.notes == []

    traces = result.figure.data
    assert [trace["type"] for trace in traces] == ["bar", "bar"]
    assert [trace["name"] for trace in traces] == ["Column 1", "Column 2"]
    assert [trace["x"] for trace in traces] == [[0.0, 1.0], [0.0, 1.0]]
    assert [trace["y"] for trace in traces] == [[20, 8], [10, 22]]
    assert [trace["marker"]["color"] for trace in traces] == ["#2f6f9f", "#2f6f9f"]
    assert [trace["text"] for trace in traces] == [["20", "8"], ["10", "22"]]
    assert all(trace["textposition"] == "outside" for trace in traces)
    assert traces[0]["customdata"] == ["Exposed", "Unexposed"]
    assert traces[0]["hovertemplate"] == ("%{customdata}<br>Column 1: %{y}<extra></extra>")

    layout = result.figure.layout
    assert layout["showlegend"] is True
    assert layout["xaxis"]["tickvals"] == [0.0, 1.0]
    assert layout["xaxis"]["ticktext"] == ["Exposed", "Unexposed"]
    assert layout["xaxis"]["title"]["text"] == "Rows"
    assert layout["yaxis"]["title"]["text"] == "Count"
    json.dumps(result.model_dump(), allow_nan=False)


def test_contingency_graph_table_sizes_and_blank_cells() -> None:
    single_row = compute_contingency_graph(_input([["Only", "3", "4"]]), ContingencyGraphParams())
    assert single_row.row_labels == ["Only"]
    assert single_row.counts == [[3, 4]]
    assert len(single_row.figure.data) == 2
    assert single_row.notes == []

    larger = compute_contingency_graph(
        _input(
            [["A", "1", "2", "3"], ["B", "4", "5", "6"], ["C", "7", "8", "9"]],
            titles=["X", "Y", "Z"],
        ),
        ContingencyGraphParams(),
    )
    assert larger.counts == [[1, 2, 3], [4, 5, 6], [7, 8, 9]]
    assert [trace["name"] for trace in larger.figure.data] == ["X", "Y", "Z"]
    assert [trace["y"] for trace in larger.figure.data] == [
        [1, 4, 7],
        [2, 5, 8],
        [3, 6, 9],
    ]

    blank = compute_contingency_graph(
        _input([["A", None, ""], [None, "2", "0"]]), ContingencyGraphParams()
    )
    assert blank.row_labels == ["A", "Row 2"]
    assert blank.counts == [[0, 0], [2, 0]]
    assert [trace["y"] for trace in blank.figure.data] == [[0, 2], [0, 0]]


def test_contingency_graph_zero_rows_and_all_zero_counts() -> None:
    empty = compute_contingency_graph(_input([]), ContingencyGraphParams())
    assert empty.row_labels == []
    assert empty.counts == []
    assert empty.column_labels == ["Column 1", "Column 2"]
    assert empty.figure.data == []
    assert empty.notes == ["The table has no rows to plot."]
    assert empty.figure.layout["xaxis"]["title"]["text"] == "Rows"
    json.dumps(empty.model_dump(), allow_nan=False)

    zeros = compute_contingency_graph(
        _input([["A", "0", "0"], ["B", "0", "0"]]), ContingencyGraphParams()
    )
    assert zeros.notes == []
    assert [trace["y"] for trace in zeros.figure.data] == [[0, 0], [0, 0]]
    assert [trace["text"] for trace in zeros.figure.data] == [["0", "0"], ["0", "0"]]


def test_contingency_graph_colors_labels_and_escaping() -> None:
    data = _input(
        [["<A> & B", "1", "2", "3"], ["C", "4", "5", "6"]],
        titles=["<X>", "Y & Z", "Q"],
        label_title="<label>",
    )
    params = ContingencyGraphParams(
        show_labels=False,
        style=ContingencyGraphStyle(
            color="#112233",
            series_colors=["#aa0000", "#00aa00"],
            background_color="#fafafa",
            font_family="Georgia, serif",
            font_size=16,
            title="<b>Counts</b>",
            x_axis_title="X & Y",
            y_axis_title="<Count>",
        ),
    )
    result = compute_contingency_graph(data, params)
    traces = result.figure.data
    assert [trace["marker"]["color"] for trace in traces] == [
        "#aa0000",
        "#00aa00",
        "#aa0000",
    ]
    assert all("text" not in trace for trace in traces)
    assert [trace["name"] for trace in traces] == ["&lt;X&gt;", "Y &amp; Z", "Q"]
    assert traces[0]["customdata"] == ["&lt;A&gt; &amp; B", "C"]
    assert traces[0]["hovertemplate"] == ("%{customdata}<br>&lt;X&gt;: %{y}<extra></extra>")
    layout = result.figure.layout
    assert layout["paper_bgcolor"] == "#fafafa"
    assert layout["plot_bgcolor"] == "#fafafa"
    assert layout["font"] == {"family": "Georgia, serif", "size": 16.0}
    assert layout["title"]["text"] == "&lt;b&gt;Counts&lt;/b&gt;"
    assert layout["xaxis"]["title"]["text"] == "X &amp; Y"
    assert layout["yaxis"]["title"]["text"] == "&lt;Count&gt;"
    assert layout["xaxis"]["ticktext"] == ["&lt;A&gt; &amp; B", "C"]
    json.dumps(result.model_dump(), allow_nan=False)


def test_contingency_graph_rejects_wrong_table_kind() -> None:
    data = _input([["A", "1", "2"]], kind="column")
    with pytest.raises(GraphInputError, match="Contingency table analysis"):
        compute_contingency_graph(data, ContingencyGraphParams())


def test_contingency_graph_params_validation() -> None:
    params = ContingencyGraphParams()
    assert params.style.x_axis_title == "Rows"
    assert params.style.y_axis_title == "Count"
    assert params.style.series_colors == []
    for payload in (
        {"style": {"color": "red"}},
        {"style": {"series_colors": ["#12345"]}},
        {"style": {"series_colors": ["#112233"] * 51}},
        {"style": {"font_size": 1}},
        {"style": {"font_size": 73}},
        {"style": {"point_size": 0}},
        {"show_labels": "maybe"},
    ):
        with pytest.raises(ValidationError):
            ContingencyGraphParams.model_validate(payload)


def test_contingency_graph_wide_table_with_unary_counts() -> None:
    data = _input([["Row 1", "0", "1", "2", "3"]], titles=["A", "B", "C", "D"])
    result = compute_contingency_graph(data, ContingencyGraphParams())
    assert result.counts == [[0, 1, 2, 3]]
    assert result.row_labels == ["Row 1"]
    assert [trace["y"] for trace in result.figure.data] == [[0], [1], [2], [3]]
