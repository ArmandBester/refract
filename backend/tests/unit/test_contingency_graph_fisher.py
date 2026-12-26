from __future__ import annotations

import json

from app.graphs.contingency import compute_contingency_graph
from app.graphs.contingency_models import ContingencyGraphParams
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


def test_contingency_graph_fisher_exact_annotation_matches_analysis() -> None:
    data = _input([["Exposed", "20", "10"], ["Unexposed", "8", "22"]])
    expected = compute_contingency(data, ContingencyParams()).fisher_exact
    result = compute_contingency_graph(
        data,
        ContingencyGraphParams(show_fisher_exact=True),
    )

    assert result.params.show_fisher_exact is True
    assert result.chi_square is None
    assert result.fisher_exact == expected
    annotations = result.figure.layout["annotations"]
    assert len(annotations) == 1
    assert annotations[0]["text"] == "Fisher exact (two-sided) p = 0.0040"
    assert annotations[0]["xref"] == "paper"
    assert annotations[0]["yref"] == "paper"
    assert annotations[0]["showarrow"] is False
    assert annotations[0]["font"] == {"size": 14.0}
    assert "yshift" not in annotations[0]
    assert result.notes == []
    json.dumps(result.model_dump(), allow_nan=False)


def test_contingency_graph_chi_square_and_fisher_annotations_stack() -> None:
    data = _input([["Exposed", "20", "10"], ["Unexposed", "8", "22"]])
    single = compute_contingency_graph(
        data,
        ContingencyGraphParams(show_chi_square=True),
    )
    both = compute_contingency_graph(
        data,
        ContingencyGraphParams(
            graph_type="percent",
            orientation="horizontal",
            show_chi_square=True,
            show_fisher_exact=True,
        ),
    )

    annotations = both.figure.layout["annotations"]
    assert [item["text"] for item in annotations] == [
        "Chi-square = 9.64286, df = 1, p = 0.0019",
        "Fisher exact (two-sided) p = 0.0040",
    ]
    assert annotations[0]["y"] == 1.02
    assert annotations[1]["y"] == 1.02
    assert annotations[0]["yshift"] == 20
    assert "yshift" not in annotations[1]
    assert both.figure.layout["margin"]["t"] > single.figure.layout["margin"]["t"]
    assert both.figure.layout["legend"] == single.figure.layout["legend"]
    assert both.figure.layout["margin"]["b"] == single.figure.layout["margin"]["b"]
    json.dumps(both.model_dump(), allow_nan=False)


def test_contingency_graph_fisher_exact_unavailable_cases() -> None:
    larger = compute_contingency_graph(
        _input(
            [["A", "1", "2"], ["B", "3", "4"], ["C", "5", "6"]],
            titles=["X", "Y"],
        ),
        ContingencyGraphParams(show_fisher_exact=True),
    )
    assert larger.params.show_fisher_exact is True
    assert larger.fisher_exact is not None
    assert larger.fisher_exact.available is False
    assert larger.figure.layout["annotations"][0]["text"] == "Fisher exact test: not available"
    assert larger.notes == [
        "Fisher exact test is not available: Fisher exact test requires a 2 by 2 table."
    ]

    zero = compute_contingency_graph(
        _input([["Zero", "0", "0"], ["One", "1", "3"]]),
        ContingencyGraphParams(show_fisher_exact=True),
    )
    assert zero.fisher_exact is not None
    assert zero.fisher_exact.available is False
    assert zero.figure.layout["annotations"][0]["text"] == "Fisher exact test: not available"
    assert zero.notes == [
        "Fisher exact test is not available: Every row and column needs a positive total."
    ]

    single = compute_contingency_graph(
        _input([["Only", "3", "4"]]),
        ContingencyGraphParams(show_fisher_exact=True),
    )
    assert single.figure.layout["annotations"][0]["text"] == "Fisher exact test: not available"
    assert single.notes == [
        "Fisher exact test is not available: Fisher exact test requires a 2 by 2 table."
    ]

    empty = compute_contingency_graph(
        _input([]),
        ContingencyGraphParams(show_fisher_exact=True),
    )
    assert empty.fisher_exact is None
    assert empty.notes == ["The table has no rows to plot."]
    assert "annotations" not in empty.figure.layout
