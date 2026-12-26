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
    assert layout["title"]["text"] == (
        "A very long contingency figure title that stretches across<br>the top of the graph"
    )


def test_contingency_graph_long_title_wraps_and_grows_top_margin() -> None:
    data = _input([["Exposed", "20", "10"], ["Unexposed", "8", "22"]])
    short_title = "Counts"
    long_title = "A very long contingency figure title that stretches across the top of the graph"
    longer_title = long_title + " and keeps going for a third line with extra words"

    short = compute_contingency_graph(
        data,
        ContingencyGraphParams(style=ContingencyGraphStyle(title=short_title)),
    )
    long = compute_contingency_graph(
        data,
        ContingencyGraphParams(style=ContingencyGraphStyle(title=long_title)),
    )
    longer = compute_contingency_graph(
        data,
        ContingencyGraphParams(style=ContingencyGraphStyle(title=longer_title)),
    )

    assert short.figure.layout["title"]["text"] == short_title
    assert short.figure.layout["title"]["yref"] == "container"
    assert short.figure.layout["title"]["y"] == 1.0
    assert short.figure.layout["title"]["yanchor"] == "top"
    assert short.figure.layout["title"]["pad"] == {"t": 30}
    assert long.figure.layout["title"]["text"] == (
        "A very long contingency figure title that stretches across<br>the top of the graph"
    )
    assert longer.figure.layout["title"]["text"] == (
        "A very long contingency figure title that stretches across<br>"
        "the top of the graph and keeps going for a third line with<br>"
        "extra words"
    )
    assert long.figure.layout["margin"]["t"] > short.figure.layout["margin"]["t"]
    assert longer.figure.layout["margin"]["t"] > long.figure.layout["margin"]["t"]

    annotated_short = compute_contingency_graph(
        data,
        ContingencyGraphParams(
            show_chi_square=True,
            style=ContingencyGraphStyle(title=short_title),
        ),
    )
    annotated_long = compute_contingency_graph(
        data,
        ContingencyGraphParams(
            show_chi_square=True,
            style=ContingencyGraphStyle(title=long_title),
        ),
    )
    assert (
        annotated_long.figure.layout["margin"]["t"] > annotated_short.figure.layout["margin"]["t"]
    )


def test_contingency_graph_title_scales_with_font_size() -> None:
    data = _input([["Exposed", "20", "10"], ["Unexposed", "8", "22"]])
    long_title = "A very long contingency figure title that stretches across the top of the graph"
    default = compute_contingency_graph(
        data,
        ContingencyGraphParams(style=ContingencyGraphStyle(title=long_title)),
    )
    large = compute_contingency_graph(
        data,
        ContingencyGraphParams(style=ContingencyGraphStyle(title=long_title, font_size=36)),
    )
    large_annotated = compute_contingency_graph(
        data,
        ContingencyGraphParams(
            show_chi_square=True,
            show_fisher_exact=True,
            style=ContingencyGraphStyle(title=long_title, font_size=36),
        ),
    )

    assert large.figure.layout["title"]["pad"] == {"t": 76}
    assert large.figure.layout["title"]["text"] == (
        "A very long contingency<br>figure title that<br>stretches across the<br>top of the graph"
    )
    assert large.figure.layout["margin"]["t"] > default.figure.layout["margin"]["t"]
    assert large_annotated.figure.layout["margin"]["t"] > large.figure.layout["margin"]["t"]


def test_contingency_graph_annotations_wrap_at_large_font() -> None:
    data = _input([["Exposed", "20", "10"], ["Unexposed", "8", "22"]])
    default = compute_contingency_graph(
        data,
        ContingencyGraphParams(show_chi_square=True, show_fisher_exact=True),
    )
    chi_only = compute_contingency_graph(
        data,
        ContingencyGraphParams(
            show_chi_square=True,
            style=ContingencyGraphStyle(font_size=36),
        ),
    )
    large = compute_contingency_graph(
        data,
        ContingencyGraphParams(
            show_chi_square=True,
            show_fisher_exact=True,
            style=ContingencyGraphStyle(font_size=36),
        ),
    )

    annotations = large.figure.layout["annotations"]
    assert [item["text"] for item in annotations] == [
        "Chi-square = 9.64286,<br>df = 1, p = 0.0019",
        "Fisher exact<br>(two-sided) p = 0.0040",
    ]
    assert annotations[0]["y"] == annotations[1]["y"] == 1.02
    assert annotations[0]["yshift"] == 104
    assert "yshift" not in annotations[1]
    assert large.figure.layout["margin"]["t"] > chi_only.figure.layout["margin"]["t"]
    assert large.figure.layout["margin"]["t"] > default.figure.layout["margin"]["t"]


def test_contingency_graph_long_title_escapes_lines_and_splits_long_words() -> None:
    data = _input([["Exposed", "20", "10"], ["Unexposed", "8", "22"]])
    special_title = "A very long contingency & <special> title that wraps across more than one line"
    special = compute_contingency_graph(
        data,
        ContingencyGraphParams(style=ContingencyGraphStyle(title=special_title)),
    )
    assert special.figure.layout["title"]["text"] == (
        "A very long contingency &amp; &lt;special&gt; title that wraps across<br>"
        "more than one line"
    )

    long_word = "X" * 75
    split = compute_contingency_graph(
        data,
        ContingencyGraphParams(style=ContingencyGraphStyle(title=long_word)),
    )
    assert split.figure.layout["title"]["text"] == f"{'X' * 60}<br>{'X' * 15}"

    short_spaces = compute_contingency_graph(
        data,
        ContingencyGraphParams(style=ContingencyGraphStyle(title="Short\tTitle")),
    )
    assert short_spaces.figure.layout["title"]["text"] == "Short\tTitle"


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
