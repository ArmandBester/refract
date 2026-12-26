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
from app.stats.contingency import compute_contingency
from app.stats.contingency_models import (
    ContingencyColumn,
    ContingencyInput,
    ContingencyParams,
)


def _input(
    rows: list[list[str | None]],
    *,
    titles: list[str] | None = None,
    kind: str = "contingency",
) -> ContingencyInput:
    column_titles = titles if titles is not None else ["Column 1", "Column 2"]
    columns = [ContingencyColumn(title="Row", role="label")]
    columns.extend(ContingencyColumn(title=title, role="value") for title in column_titles)
    return ContingencyInput(
        table_id=79,
        table_name="Counts",
        kind=kind,
        columns=columns,
        rows=rows,
    )


def test_contingency_graph_defaults_traces_layout_and_json() -> None:
    data = _input([["Exposed", "20", "10"], ["Unexposed", "8", "22"]])
    params = ContingencyGraphParams()
    result = compute_contingency_graph(data, params)

    assert result.params == params
    assert result.params.graph_type == "grouped"
    assert result.params.percent_base == "row"
    assert result.params.show_labels is True
    assert result.params.show_expected_residuals is False
    assert result.params.show_chi_square is False
    assert result.params.chi_square_yates_correction is False
    assert result.params.show_fisher_exact is False
    assert result.chi_square is None
    assert result.fisher_exact is None
    assert "annotations" not in result.figure.layout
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
    assert all(trace["outsidetextfont"] == {"color": "#000000"} for trace in traces)
    assert all("insidetextfont" not in trace for trace in traces)
    assert traces[0]["customdata"] == ["Exposed", "Unexposed"]
    assert traces[0]["hovertemplate"] == ("%{customdata}<br>Column 1: %{y}<extra></extra>")

    layout = result.figure.layout
    assert layout["showlegend"] is True
    assert layout["legend"]["traceorder"] == "normal"
    assert layout["barmode"] == "group"
    assert layout["xaxis"]["tickvals"] == [0.0, 1.0]
    assert layout["xaxis"]["ticktext"] == ["Exposed", "Unexposed"]
    assert layout["xaxis"]["title"]["text"] == "Rows"
    assert layout["yaxis"]["title"]["text"] == "Count"
    assert "range" not in layout["yaxis"]
    assert "tickvals" not in layout["yaxis"]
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


def test_contingency_graph_note_for_more_than_50_count_columns() -> None:
    at_limit_titles = [f"C{index}" for index in range(50)]
    at_limit = compute_contingency_graph(
        _input([["A", *(["1"] * 50)]], titles=at_limit_titles),
        ContingencyGraphParams(),
    )
    assert len(at_limit.figure.data) == 50
    assert at_limit.notes == []

    over_limit_titles = [f"C{index}" for index in range(51)]
    over_limit_data = _input([["A", *(["1"] * 51)]], titles=over_limit_titles)
    over_limit = compute_contingency_graph(
        over_limit_data,
        ContingencyGraphParams(style=ContingencyGraphStyle(series_colors=["#aa0000", "#00aa00"])),
    )
    assert len(over_limit.figure.data) == 51
    assert over_limit.figure.data[50]["marker"]["color"] == "#aa0000"
    assert over_limit.notes == [
        "This table has 51 count columns. The graph shows all of them, but the color list "
        "covers only the first 50 count columns, so later columns repeat colors."
    ]
    json.dumps(over_limit.model_dump(), allow_nan=False)

    one_color = compute_contingency_graph(over_limit_data, ContingencyGraphParams())
    assert len(one_color.figure.data) == 51
    assert all(trace["marker"]["color"] == "#2f6f9f" for trace in one_color.figure.data)
    assert one_color.notes == [
        "This table has 51 count columns. The graph shows all of them in one bar color. "
        "Only the first 50 count columns can have their own series color."
    ]
    json.dumps(one_color.model_dump(), allow_nan=False)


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


def test_contingency_graph_stacked_bars() -> None:
    data = _input([["Exposed", "20", "10"], ["Unexposed", "8", "22"]])
    params = ContingencyGraphParams(graph_type="stacked")
    result = compute_contingency_graph(data, params)

    assert result.params.graph_type == "stacked"
    assert result.counts == [[20, 10], [8, 22]]
    traces = result.figure.data
    assert [trace["y"] for trace in traces] == [[20, 8], [10, 22]]
    assert [trace["text"] for trace in traces] == [["20", "8"], ["10", "22"]]
    assert all(trace["textposition"] == "auto" for trace in traces)
    assert all("cliponaxis" not in trace for trace in traces)
    assert result.figure.layout["barmode"] == "stack"
    assert "range" not in result.figure.layout["yaxis"]
    assert "tickvals" not in result.figure.layout["yaxis"]
    assert all(trace["insidetextfont"] == {"color": "#ffffff"} for trace in traces)
    assert all(trace["outsidetextfont"] == {"color": "#000000"} for trace in traces)
    assert result.notes == []
    json.dumps(result.model_dump(), allow_nan=False)


@pytest.mark.parametrize(
    ("params", "expected_percent"),
    [
        ({"graph_type": "percent", "show_labels": False}, False),
        ({"graph_type": "percent", "show_labels": True}, True),
    ],
)
def test_contingency_graph_percent_bars(params: dict[str, object], expected_percent: bool) -> None:
    data = _input([["Exposed", "20", "10"], ["Unexposed", "1", "3"]])
    result = compute_contingency_graph(data, ContingencyGraphParams.model_validate(params))

    assert result.params.graph_type == "percent"
    assert result.counts == [[20, 10], [1, 3]]
    traces = result.figure.data
    first = [20 / 30 * 100, 25.0]
    second = [10 / 30 * 100, 75.0]
    assert traces[0]["y"] == pytest.approx(first)
    assert traces[1]["y"] == pytest.approx(second)
    assert traces[0]["hovertemplate"] == (
        "%{customdata[0]}<br>Column 1: %{customdata[2]}% (%{customdata[1]})<extra></extra>"
    )
    assert traces[0]["customdata"] == [
        ["Exposed", 20, "66.6667"],
        ["Unexposed", 1, "25"],
    ]
    assert traces[1]["customdata"] == [
        ["Exposed", 10, "33.3333"],
        ["Unexposed", 3, "75"],
    ]
    if expected_percent:
        assert traces[0]["text"] == ["66.6667%", "25%"]
        assert traces[1]["text"] == ["33.3333%", "75%"]
        assert all(trace["textposition"] == "auto" for trace in traces)
        assert all(trace["insidetextfont"] == {"color": "#ffffff"} for trace in traces)
        assert all(trace["outsidetextfont"] == {"color": "#000000"} for trace in traces)
    else:
        assert all("text" not in trace for trace in traces)
        assert all("insidetextfont" not in trace for trace in traces)
        assert all("outsidetextfont" not in trace for trace in traces)
    assert result.figure.layout["barmode"] == "stack"
    yaxis = result.figure.layout["yaxis"]
    assert yaxis["title"]["text"] == "Percent of row"
    assert yaxis["range"] == [0, 100]
    assert yaxis["tickvals"] == [0, 20, 40, 60, 80, 100]
    assert yaxis["ticktext"] == ["0%", "20%", "40%", "60%", "80%", "100%"]
    assert result.notes == []
    json.dumps(result.model_dump(), allow_nan=False)


def test_contingency_graph_percent_column_base() -> None:
    data = _input([["Exposed", "20", "10"], ["Unexposed", "8", "22"]])
    result = compute_contingency_graph(
        data, ContingencyGraphParams(graph_type="percent", percent_base="column")
    )

    assert result.params.percent_base == "column"
    yaxis = result.figure.layout["yaxis"]
    assert yaxis["title"]["text"] == "Percent of column"
    assert yaxis["range"] == [0, 100]
    assert yaxis["ticktext"] == ["0%", "20%", "40%", "60%", "80%", "100%"]
    traces = result.figure.data
    assert traces[0]["y"] == pytest.approx([20 / 28 * 100, 8 / 28 * 100])
    assert traces[1]["y"] == pytest.approx([10 / 32 * 100, 22 / 32 * 100])
    assert traces[0]["text"] == ["71.4286%", "28.5714%"]
    assert traces[1]["text"] == ["31.25%", "68.75%"]
    assert traces[0]["customdata"] == [
        ["Exposed", 20, "71.4286"],
        ["Unexposed", 8, "28.5714"],
    ]
    assert result.figure.layout["barmode"] == "stack"
    assert result.notes == []
    json.dumps(result.model_dump(), allow_nan=False)


def test_contingency_graph_percent_zero_column_totals() -> None:
    data = _input([["A", "0", "3"], ["B", "0", "8"]])
    result = compute_contingency_graph(
        data, ContingencyGraphParams(graph_type="percent", percent_base="column")
    )

    assert result.figure.data[0]["y"] == [0.0, 0.0]
    assert result.figure.data[1]["y"] == pytest.approx([3 / 11 * 100, 8 / 11 * 100])
    assert result.notes == ["Columns with a total of zero show zero percentages: Column 1."]
    json.dumps(result.model_dump(), allow_nan=False)


def test_contingency_graph_percent_zero_row_totals() -> None:
    data = _input([["Zero", "0", "0"], ["One", "1", "1"]])
    result = compute_contingency_graph(data, ContingencyGraphParams(graph_type="percent"))

    assert result.figure.data[0]["y"] == [0.0, 50.0]
    assert result.figure.data[1]["y"] == [0.0, 50.0]
    assert result.notes == ["Rows with a total of zero show zero percentages: Zero."]
    assert result.figure.layout["barmode"] == "stack"
    assert result.figure.layout["yaxis"]["range"] == [0, 100]
    json.dumps(result.model_dump(), allow_nan=False)


def test_contingency_graph_percent_y_axis_title_default_and_explicit() -> None:
    data = _input([["Exposed", "20", "10"], ["Unexposed", "8", "22"]])
    explicit = compute_contingency_graph(
        data,
        ContingencyGraphParams(
            graph_type="percent",
            style=ContingencyGraphStyle(y_axis_title="Share of row"),
        ),
    )
    assert explicit.figure.layout["yaxis"]["title"]["text"] == "Share of row"
    assert explicit.figure.layout["yaxis"]["range"] == [0, 100]
    assert explicit.figure.layout["yaxis"]["ticktext"] == [
        "0%",
        "20%",
        "40%",
        "60%",
        "80%",
        "100%",
    ]

    default_count = compute_contingency_graph(
        data,
        ContingencyGraphParams(
            graph_type="percent",
            style=ContingencyGraphStyle(y_axis_title="Count"),
        ),
    )
    assert default_count.figure.layout["yaxis"]["title"]["text"] == "Percent of row"

    styled_without_title = compute_contingency_graph(
        data,
        ContingencyGraphParams(
            graph_type="percent",
            percent_base="column",
            style=ContingencyGraphStyle(color="#112233"),
        ),
    )
    assert styled_without_title.figure.layout["yaxis"]["title"]["text"] == "Percent of column"
    json.dumps(styled_without_title.model_dump(), allow_nan=False)

    reloaded_params = ContingencyGraphParams.model_validate(
        ContingencyGraphParams(
            graph_type="percent",
            style=ContingencyGraphStyle(color="#112233"),
        ).model_dump()
    )
    reloaded = compute_contingency_graph(data, reloaded_params)
    assert reloaded.figure.layout["yaxis"]["title"]["text"] == "Percent of row"

    grouped = compute_contingency_graph(
        data,
        ContingencyGraphParams(graph_type="grouped", style=ContingencyGraphStyle(color="#112233")),
    )
    assert grouped.figure.layout["yaxis"]["title"]["text"] == "Count"
    assert "range" not in grouped.figure.layout["yaxis"]
    assert "tickvals" not in grouped.figure.layout["yaxis"]


def test_contingency_graph_label_colors_follow_bar_and_background_contrast() -> None:
    data = _input([["Exposed", "20", "10"], ["Unexposed", "8", "22"]])
    percent = compute_contingency_graph(
        data,
        ContingencyGraphParams(
            graph_type="percent",
            style=ContingencyGraphStyle(
                series_colors=["#ffff00", "#2f6f9f"],
                background_color="#111111",
            ),
        ),
    )
    traces = percent.figure.data
    assert traces[0]["insidetextfont"] == {"color": "#000000"}
    assert traces[1]["insidetextfont"] == {"color": "#ffffff"}
    assert all(trace["outsidetextfont"] == {"color": "#ffffff"} for trace in traces)

    stacked = compute_contingency_graph(
        data,
        ContingencyGraphParams(
            graph_type="stacked",
            style=ContingencyGraphStyle(color="#f5f5f5", background_color="#ffffff"),
        ),
    )
    assert all(trace["insidetextfont"] == {"color": "#000000"} for trace in stacked.figure.data)
    assert all(trace["outsidetextfont"] == {"color": "#000000"} for trace in stacked.figure.data)

    grouped = compute_contingency_graph(
        data,
        ContingencyGraphParams(
            style=ContingencyGraphStyle(color="#ffff00", background_color="#ffffff"),
        ),
    )
    assert all(trace["outsidetextfont"] == {"color": "#000000"} for trace in grouped.figure.data)
    assert all("insidetextfont" not in trace for trace in grouped.figure.data)
    json.dumps(grouped.model_dump(), allow_nan=False)


def test_contingency_graph_colors_labels_and_escaping() -> None:
    data = _input(
        [["<A> & B", "1", "2", "3"], ["C", "4", "5", "6"]],
        titles=["<X>", "Y & Z", "Q"],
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


def test_contingency_graph_expected_residuals_hover() -> None:
    data = _input([["Exposed", "20", "10"], ["Unexposed", "8", "22"]])
    params = ContingencyGraphParams(show_expected_residuals=True)
    result = compute_contingency_graph(data, params)

    assert result.params.show_expected_residuals is True
    assert result.notes == []
    traces = result.figure.data
    assert traces[0]["customdata"] == [
        ["Exposed", "14", "1.60357"],
        ["Unexposed", "14", "-1.60357"],
    ]
    assert traces[1]["customdata"] == [
        ["Exposed", "16", "-1.5"],
        ["Unexposed", "16", "1.5"],
    ]
    assert traces[0]["hovertemplate"] == (
        "%{customdata[0]}<br>Column 1: %{y}<br>Expected: %{customdata[1]}"
        "<br>Pearson residual: %{customdata[2]}<extra></extra>"
    )
    json.dumps(result.model_dump(), allow_nan=False)


def test_contingency_graph_expected_residuals_hover_percent() -> None:
    data = _input([["Exposed", "20", "10"], ["Unexposed", "8", "22"]])
    params = ContingencyGraphParams(graph_type="percent", show_expected_residuals=True)
    result = compute_contingency_graph(data, params)

    traces = result.figure.data
    assert traces[0]["customdata"] == [
        ["Exposed", 20, "66.6667", "14", "1.60357"],
        ["Unexposed", 8, "26.6667", "14", "-1.60357"],
    ]
    assert traces[1]["customdata"] == [
        ["Exposed", 10, "33.3333", "16", "-1.5"],
        ["Unexposed", 22, "73.3333", "16", "1.5"],
    ]
    assert traces[0]["hovertemplate"] == (
        "%{customdata[0]}<br>Column 1: %{customdata[2]}% (%{customdata[1]})"
        "<br>Expected: %{customdata[3]}"
        "<br>Pearson residual: %{customdata[4]}<extra></extra>"
    )
    json.dumps(result.model_dump(), allow_nan=False)


def test_contingency_graph_expected_residuals_unavailable_with_zero_total() -> None:
    data = _input([["Zero", "0", "0"], ["One", "1", "3"]])
    params = ContingencyGraphParams(show_expected_residuals=True)
    result = compute_contingency_graph(data, params)

    assert result.notes == [
        "Expected counts and Pearson residuals are not available because "
        "a row or column total is zero."
    ]
    assert result.figure.data[0]["customdata"] == [
        ["Zero", "not available", "not available"],
        ["One", "not available", "not available"],
    ]
    json.dumps(result.model_dump(), allow_nan=False)

    empty = compute_contingency_graph(_input([]), params)
    assert empty.notes == ["The table has no rows to plot."]
    assert empty.figure.data == []


def test_contingency_graph_default_orientation_is_vertical() -> None:
    data = _input([["Exposed", "20", "10"], ["Unexposed", "8", "22"]])
    result = compute_contingency_graph(data, ContingencyGraphParams())
    assert result.params.orientation == "vertical"
    assert all(trace["orientation"] == "v" for trace in result.figure.data)
    assert all(trace["x"] == [0.0, 1.0] for trace in result.figure.data)
    assert [trace["y"] for trace in result.figure.data] == [[20, 8], [10, 22]]
    assert result.figure.layout["xaxis"]["ticktext"] == ["Exposed", "Unexposed"]
    assert result.figure.layout["xaxis"]["title"]["text"] == "Rows"
    assert result.figure.layout["yaxis"]["title"]["text"] == "Count"


def test_contingency_graph_horizontal_grouped_bars() -> None:
    data = _input([["Exposed", "20", "10"], ["Unexposed", "8", "22"]])
    params = ContingencyGraphParams(orientation="horizontal")
    result = compute_contingency_graph(data, params)

    assert result.params.orientation == "horizontal"
    assert result.counts == [[20, 10], [8, 22]]
    traces = result.figure.data
    assert all(trace["orientation"] == "h" for trace in traces)
    assert [trace["x"] for trace in traces] == [[20, 8], [10, 22]]
    assert [trace["y"] for trace in traces] == [[0.0, 1.0], [0.0, 1.0]]
    assert [trace["text"] for trace in traces] == [["20", "8"], ["10", "22"]]
    assert all(trace["textposition"] == "outside" for trace in traces)
    assert all(trace["outsidetextfont"] == {"color": "#000000"} for trace in traces)
    assert all("insidetextfont" not in trace for trace in traces)
    assert traces[0]["hovertemplate"] == ("%{customdata}<br>Column 1: %{x}<extra></extra>")

    layout = result.figure.layout
    assert layout["barmode"] == "group"
    assert layout["yaxis"]["tickvals"] == [0.0, 1.0]
    assert layout["yaxis"]["ticktext"] == ["Exposed", "Unexposed"]
    assert layout["yaxis"]["range"] == [-0.6, 1.6]
    assert layout["yaxis"]["title"]["text"] == "Rows"
    assert layout["xaxis"]["title"]["text"] == "Count"
    assert "range" not in layout["xaxis"]
    assert "tickvals" not in layout["xaxis"]
    assert result.notes == []
    json.dumps(result.model_dump(), allow_nan=False)


def test_contingency_graph_horizontal_stacked_bars() -> None:
    data = _input([["Exposed", "20", "10"], ["Unexposed", "8", "22"]])
    params = ContingencyGraphParams(graph_type="stacked", orientation="horizontal")
    result = compute_contingency_graph(data, params)

    traces = result.figure.data
    assert all(trace["orientation"] == "h" for trace in traces)
    assert [trace["x"] for trace in traces] == [[20, 8], [10, 22]]
    assert [trace["y"] for trace in traces] == [[0.0, 1.0], [0.0, 1.0]]
    assert all(trace["textposition"] == "auto" for trace in traces)
    assert all(trace["insidetextfont"] == {"color": "#ffffff"} for trace in traces)
    assert result.figure.layout["barmode"] == "stack"
    assert result.figure.layout["yaxis"]["ticktext"] == ["Exposed", "Unexposed"]
    assert result.figure.layout["yaxis"]["title"]["text"] == "Rows"
    assert result.figure.layout["xaxis"]["title"]["text"] == "Count"
    json.dumps(result.model_dump(), allow_nan=False)


def test_contingency_graph_horizontal_percent_bars() -> None:
    data = _input([["Exposed", "20", "10"], ["Unexposed", "1", "3"]])
    params = ContingencyGraphParams(graph_type="percent", orientation="horizontal")
    result = compute_contingency_graph(data, params)

    traces = result.figure.data
    assert all(trace["orientation"] == "h" for trace in traces)
    assert traces[0]["x"] == pytest.approx([20 / 30 * 100, 25.0])
    assert traces[1]["x"] == pytest.approx([10 / 30 * 100, 75.0])
    assert traces[0]["text"] == ["66.6667%", "25%"]
    assert traces[0]["hovertemplate"] == (
        "%{customdata[0]}<br>Column 1: %{customdata[2]}% (%{customdata[1]})<extra></extra>"
    )
    layout = result.figure.layout
    assert layout["barmode"] == "stack"
    assert layout["yaxis"]["ticktext"] == ["Exposed", "Unexposed"]
    assert layout["yaxis"]["title"]["text"] == "Rows"
    xaxis = layout["xaxis"]
    assert xaxis["title"]["text"] == "Percent of row"
    assert xaxis["range"] == [0, 100]
    assert xaxis["tickvals"] == [0, 20, 40, 60, 80, 100]
    assert xaxis["ticktext"] == ["0%", "20%", "40%", "60%", "80%", "100%"]
    assert layout["yaxis"]["range"] == [-0.6, 1.6]
    json.dumps(result.model_dump(), allow_nan=False)


def test_contingency_graph_horizontal_percent_value_title_default() -> None:
    data = _input([["Exposed", "20", "10"], ["Unexposed", "8", "22"]])
    custom_category = compute_contingency_graph(
        data,
        ContingencyGraphParams(
            graph_type="percent",
            orientation="horizontal",
            percent_base="column",
            style=ContingencyGraphStyle(x_axis_title="Exposure"),
        ),
    )
    assert custom_category.figure.layout["xaxis"]["title"]["text"] == "Percent of column"
    assert custom_category.figure.layout["yaxis"]["title"]["text"] == "Exposure"

    custom_value = compute_contingency_graph(
        data,
        ContingencyGraphParams(
            graph_type="percent",
            orientation="horizontal",
            style=ContingencyGraphStyle(y_axis_title="Share of row"),
        ),
    )
    assert custom_value.figure.layout["xaxis"]["title"]["text"] == "Share of row"
    assert custom_value.figure.layout["yaxis"]["title"]["text"] == "Rows"
    json.dumps(custom_value.model_dump(), allow_nan=False)


def test_contingency_graph_horizontal_percent_titles_and_expected_hover() -> None:
    data = _input([["Exposed", "20", "10"], ["Unexposed", "8", "22"]])
    column_percent = compute_contingency_graph(
        data,
        ContingencyGraphParams(
            graph_type="percent",
            orientation="horizontal",
            percent_base="column",
            show_expected_residuals=True,
        ),
    )
    assert column_percent.figure.layout["xaxis"]["title"]["text"] == "Percent of column"
    assert column_percent.figure.layout["xaxis"]["range"] == [0, 100]
    assert column_percent.figure.layout["yaxis"]["title"]["text"] == "Rows"
    first = column_percent.figure.data[0]
    assert first["customdata"][0] == ["Exposed", 20, "71.4286", "14", "1.60357"]
    assert first["hovertemplate"] == (
        "%{customdata[0]}<br>Column 1: %{customdata[2]}% (%{customdata[1]})"
        "<br>Expected: %{customdata[3]}"
        "<br>Pearson residual: %{customdata[4]}<extra></extra>"
    )

    custom = compute_contingency_graph(
        data,
        ContingencyGraphParams(
            orientation="horizontal",
            style=ContingencyGraphStyle(
                x_axis_title="People",
                y_axis_title="Exposure",
            ),
        ),
    )
    assert custom.figure.layout["xaxis"]["title"]["text"] == "Exposure"
    assert custom.figure.layout["yaxis"]["title"]["text"] == "People"
    json.dumps(custom.model_dump(), allow_nan=False)

    count_hover = compute_contingency_graph(
        data,
        ContingencyGraphParams(orientation="horizontal", show_expected_residuals=True),
    )
    assert count_hover.figure.data[0]["hovertemplate"] == (
        "%{customdata[0]}<br>Column 1: %{x}"
        "<br>Expected: %{customdata[1]}"
        "<br>Pearson residual: %{customdata[2]}<extra></extra>"
    )

    empty = compute_contingency_graph(_input([]), ContingencyGraphParams(orientation="horizontal"))
    assert empty.figure.data == []
    assert empty.notes == ["The table has no rows to plot."]
    assert empty.figure.layout["yaxis"]["title"]["text"] == "Rows"
    assert empty.figure.layout["xaxis"]["title"]["text"] == "Count"
    json.dumps(empty.model_dump(), allow_nan=False)


def test_contingency_graph_chi_square_annotation_matches_analysis() -> None:
    data = _input([["Exposed", "20", "10"], ["Unexposed", "8", "22"]])
    expected = compute_contingency(data, ContingencyParams()).chi_square
    result = compute_contingency_graph(data, ContingencyGraphParams(show_chi_square=True))

    assert result.params.show_chi_square is True
    assert result.params.chi_square_yates_correction is False
    assert result.chi_square == expected
    annotations = result.figure.layout["annotations"]
    assert len(annotations) == 1
    assert annotations[0]["text"] == "Chi-square = 9.64286, df = 1, p = 0.0019"
    assert annotations[0]["xref"] == "paper"
    assert annotations[0]["yref"] == "paper"
    assert annotations[0]["showarrow"] is False
    assert annotations[0]["font"] == {"size": 14.0}
    assert result.notes == []
    json.dumps(result.model_dump(), allow_nan=False)

    yates = compute_contingency_graph(
        data,
        ContingencyGraphParams(
            graph_type="percent",
            orientation="horizontal",
            show_chi_square=True,
            chi_square_yates_correction=True,
        ),
    )
    yates_expected = compute_contingency(data, ContingencyParams(yates_correction=True)).chi_square
    assert yates.params.chi_square_yates_correction is True
    assert yates.chi_square == yates_expected
    assert yates.figure.layout["annotations"][0]["text"] == (
        "Chi-square (Yates-corrected) = 8.10268, df = 1, p = 0.0044"
    )
    json.dumps(yates.model_dump(), allow_nan=False)


def test_contingency_graph_yates_label_only_on_2x2_tables() -> None:
    data = _input(
        [["A", "1", "2"], ["B", "3", "4"], ["C", "5", "6"]],
        titles=["X", "Y"],
    )
    uncorrected = compute_contingency_graph(
        data,
        ContingencyGraphParams(show_chi_square=True, chi_square_yates_correction=False),
    )
    yates = compute_contingency_graph(
        data,
        ContingencyGraphParams(show_chi_square=True, chi_square_yates_correction=True),
    )

    assert yates.params.chi_square_yates_correction is True
    assert yates.chi_square is not None
    assert yates.chi_square.yates_correction is True
    assert (
        yates.figure.layout["annotations"][0]["text"]
        == (uncorrected.figure.layout["annotations"][0]["text"])
    )
    assert yates.figure.layout["annotations"][0]["text"].startswith("Chi-square = ")
    assert "Yates-corrected" not in yates.figure.layout["annotations"][0]["text"]
    json.dumps(yates.model_dump(), allow_nan=False)


def test_contingency_graph_chi_square_unavailable_cases() -> None:
    single_row_data = _input([["Only", "3", "4"]])
    single_row = compute_contingency_graph(
        single_row_data, ContingencyGraphParams(show_chi_square=True)
    )
    assert single_row.chi_square is not None
    assert single_row.chi_square.available is False
    assert single_row.figure.layout["annotations"][0]["text"] == ("Chi-square test: not available")
    assert single_row.notes == [
        "Chi-square test is not available: Chi-square test requires at least two rows and "
        "two columns."
    ]

    zero_data = _input([["Zero", "0", "0"], ["One", "1", "3"]])
    zero = compute_contingency_graph(zero_data, ContingencyGraphParams(show_chi_square=True))
    assert zero.chi_square is not None
    assert zero.chi_square.available is False
    assert zero.figure.layout["annotations"][0]["text"] == "Chi-square test: not available"
    assert zero.notes == [
        "Chi-square test is not available: Every row and column needs a positive total."
    ]
    json.dumps(zero.model_dump(), allow_nan=False)

    empty = compute_contingency_graph(_input([]), ContingencyGraphParams(show_chi_square=True))
    assert empty.chi_square is None
    assert empty.notes == ["The table has no rows to plot."]
    assert "annotations" not in empty.figure.layout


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
        {"graph_type": "pie"},
        {"orientation": "diagonal"},
        {"percent_base": "diagonal"},
        {"show_expected_residuals": "maybe"},
        {"show_chi_square": "maybe"},
        {"chi_square_yates_correction": "maybe"},
        {"show_fisher_exact": "maybe"},
    ):
        with pytest.raises(ValidationError):
            ContingencyGraphParams.model_validate(payload)
