from __future__ import annotations

from app.graphs.contingency import compute_contingency_graph
from app.graphs.contingency_models import ContingencyGraphParams, ContingencyGraphStyle
from app.stats.contingency_models import ContingencyColumn, ContingencyInput


def _input(
    rows: list[list[str | None]],
    *,
    titles: list[str] | None = None,
) -> ContingencyInput:
    column_titles = titles if titles is not None else ["Column 1", "Column 2"]
    columns = [ContingencyColumn(title="Row", role="label")]
    columns.extend(ContingencyColumn(title=title, role="value") for title in column_titles)
    return ContingencyInput(
        table_id=79,
        table_name="Counts",
        kind="contingency",
        columns=columns,
        rows=rows,
    )


def test_contingency_graph_legend_uses_its_own_bottom_band() -> None:
    data = _input([["Exposed", "20", "10"], ["Unexposed", "8", "22"]])
    result = compute_contingency_graph(data, ContingencyGraphParams())

    layout = result.figure.layout
    legend = layout["legend"]
    assert legend["x"] == 0.5
    assert legend["xanchor"] == "center"
    assert legend["y"] == 0.0
    assert legend["yanchor"] == "bottom"
    assert legend["xref"] == "container"
    assert legend["yref"] == "container"
    assert legend["traceorder"] == "normal"
    assert layout["margin"]["b"] >= 90
    assert "annotations" not in layout


def test_contingency_graph_wide_legend_and_long_titles_get_room() -> None:
    titles = [f"Very long count column title {index}" for index in range(1, 9)]
    data = _input(
        [["Exposed", *["20"] * 8], ["Unexposed", *["8"] * 8]],
        titles=titles,
    )
    narrow = compute_contingency_graph(
        _input([["Exposed", "20", "10"], ["Unexposed", "8", "22"]]),
        ContingencyGraphParams(show_chi_square=True),
    )
    long_title = "A very long contingency figure title that stretches across the top of the graph"
    wide = compute_contingency_graph(
        data,
        ContingencyGraphParams(
            show_chi_square=True,
            style=ContingencyGraphStyle(title=long_title),
        ),
    )

    layout = wide.figure.layout
    assert layout["showlegend"] is True
    assert layout["legend"]["y"] == 0.0
    assert layout["legend"]["yref"] == "container"
    assert layout["annotations"][0]["y"] == 1.02
    assert layout["annotations"][0]["yref"] == "paper"
    assert layout["annotations"][0]["yanchor"] == "bottom"
    assert layout["margin"]["b"] > narrow.figure.layout["margin"]["b"]
    assert layout["margin"]["t"] > narrow.figure.layout["margin"]["t"]
    assert layout["margin"]["t"] >= 60
    assert layout["title"]["text"] == long_title


def test_contingency_graph_two_annotations_stack_with_extra_top_room() -> None:
    data = _input([["Exposed", "20", "10"], ["Unexposed", "8", "22"]])
    single = compute_contingency_graph(
        data,
        ContingencyGraphParams(show_chi_square=True),
    )
    both = compute_contingency_graph(
        data,
        ContingencyGraphParams(show_chi_square=True, show_fisher_exact=True),
    )
    titled = compute_contingency_graph(
        data,
        ContingencyGraphParams(
            show_chi_square=True,
            show_fisher_exact=True,
            style=ContingencyGraphStyle(title="Counts"),
        ),
    )

    annotations = both.figure.layout["annotations"]
    assert len(annotations) == 2
    assert annotations[0]["yshift"] > 0
    assert "yshift" not in annotations[1]
    assert annotations[0]["y"] == annotations[1]["y"] == 1.02
    assert both.figure.layout["margin"]["t"] > single.figure.layout["margin"]["t"]
    assert both.figure.layout["legend"]["y"] == 0.0
    assert titled.figure.layout["margin"]["t"] >= 80


def test_contingency_graph_annotation_band_below_title() -> None:
    data = _input([["Exposed", "20", "10"], ["Unexposed", "8", "22"]])
    no_title = compute_contingency_graph(
        data,
        ContingencyGraphParams(show_chi_square=True),
    )
    titles = compute_contingency_graph(
        data,
        ContingencyGraphParams(
            show_chi_square=True,
            style=ContingencyGraphStyle(title="One line"),
        ),
    )
    assert no_title.figure.layout["annotations"][0]["y"] == 1.02
    assert no_title.figure.layout["margin"]["t"] >= 35
    assert titles.figure.layout["margin"]["t"] > no_title.figure.layout["margin"]["t"]
    assert titles.figure.layout["margin"]["t"] >= 60
