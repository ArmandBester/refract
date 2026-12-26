from __future__ import annotations

import json

from app.graphs.contingency import compute_contingency_graph
from app.graphs.contingency_models import ContingencyGraphParams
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


def test_contingency_graph_wraps_long_row_labels_on_both_axes() -> None:
    long_label = "Very long treatment group label"
    data = _input([[long_label, "20", "10"], ["Short control", "8", "22"]])

    vertical = compute_contingency_graph(data, ContingencyGraphParams())
    assert vertical.row_labels == [long_label, "Short control"]
    assert vertical.figure.layout["xaxis"]["ticktext"] == [
        "Very long treatment<br>group label",
        "Short control",
    ]
    assert vertical.figure.data[0]["customdata"] == [
        "Very long treatment group label",
        "Short control",
    ]
    assert vertical.figure.layout["xaxis"]["automargin"] is True

    horizontal = compute_contingency_graph(
        data,
        ContingencyGraphParams(orientation="horizontal", graph_type="percent"),
    )
    assert horizontal.row_labels == [long_label, "Short control"]
    assert horizontal.figure.layout["yaxis"]["ticktext"] == [
        "Very long treatment<br>group label",
        "Short control",
    ]
    assert horizontal.figure.layout["yaxis"]["automargin"] is True
    assert horizontal.figure.data[0]["customdata"][0][0] == long_label
    json.dumps(horizontal.model_dump(), allow_nan=False)


def test_contingency_graph_keeps_short_row_labels_unchanged() -> None:
    label = "Short\t& <label>"
    result = compute_contingency_graph(
        _input([[label, "1", "2"]]),
        ContingencyGraphParams(),
    )

    assert result.figure.layout["xaxis"]["ticktext"] == ["Short\t&amp; &lt;label&gt;"]
    assert result.figure.data[0]["customdata"] == ["Short\t&amp; &lt;label&gt;"]


def test_contingency_graph_wraps_long_words_and_escapes_each_line() -> None:
    long_word = "A" * 25
    mixed = "First & second <tag> third"
    data = _input([[long_word, "1", "2"], [mixed, "3", "4"]])

    result = compute_contingency_graph(
        data,
        ContingencyGraphParams(orientation="horizontal"),
    )

    assert result.figure.layout["yaxis"]["ticktext"] == [
        f"{'A' * 20}<br>{'A' * 5}",
        "First &amp; second &lt;tag&gt;<br>third",
    ]
    assert result.figure.data[0]["customdata"] == [
        long_word,
        "First &amp; second &lt;tag&gt; third",
    ]
