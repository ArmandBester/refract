from __future__ import annotations

import csv
import html
import json
from pathlib import Path

from app.graphs.contingency import compute_contingency_graph
from app.graphs.contingency_models import ContingencyGraphParams, ContingencyGraphStyle
from app.stats.contingency import format_p_value, format_statistic
from app.stats.contingency_models import ContingencyColumn, ContingencyInput
from tests.golden.golden_checks import assert_close, assert_close_sequence

GOLDEN_DIR = Path(__file__).parent / "contingency"


def _load_table(file_name: str) -> tuple[list[str], list[list[str]]]:
    with (GOLDEN_DIR / file_name).open(newline="", encoding="utf-8") as handle:
        rows = list(csv.reader(handle))
    return rows[0], rows[1:]


def _input(
    file_name: str,
    *,
    row_labels: list[str] | None = None,
) -> ContingencyInput:
    header, rows = _load_table(file_name)
    if row_labels is not None:
        rows = [[label, *row[1:]] for label, row in zip(row_labels, rows, strict=True)]
    columns = [ContingencyColumn(title=header[0], role="label")]
    columns.extend(ContingencyColumn(title=title, role="value") for title in header[1:])
    return ContingencyInput(
        table_id=79,
        table_name="Contingency graph golden data",
        kind="contingency",
        columns=columns,
        rows=[[cell if cell != "" else None for cell in row] for row in rows],
    )


def test_contingency_graph_counts_match_r_golden() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["cases"]) >= 10

    for case in expected["cases"]:
        result = compute_contingency_graph(_input(case["input_file"]), ContingencyGraphParams())
        label = case["name"]

        assert result.table_id == 79
        assert result.table_name == "Contingency graph golden data"
        assert result.kind == "contingency"
        assert result.row_labels == case["row_labels"], f"{label}: row labels"
        assert result.column_labels == case["column_labels"], f"{label}: column labels"
        assert result.counts == case["counts"], f"{label}: counts"
        assert result.notes == []

        traces = result.figure.data
        assert len(traces) == len(case["column_labels"]), f"{label}: trace count"
        positions = [float(index) for index in range(len(case["row_labels"]))]
        for column_index, (trace, column_label) in enumerate(
            zip(traces, case["column_labels"], strict=True)
        ):
            assert trace["type"] == "bar"
            assert trace["name"] == html.escape(column_label)
            assert trace["x"] == positions
            assert trace["y"] == [row[column_index] for row in case["counts"]]
            assert trace["text"] == [str(row[column_index]) for row in case["counts"]]

        layout = result.figure.layout
        assert layout["xaxis"]["ticktext"] == [
            html.escape(row_label) for row_label in case["row_labels"]
        ]
        assert layout["yaxis"]["title"]["text"] == "Count"
        assert all(trace["outsidetextfont"] == {"color": "#000000"} for trace in traces)
        json.dumps(result.model_dump(), allow_nan=False)


def test_contingency_graph_stacked_and_percent_match_r_golden() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))

    for case in expected["cases"]:
        data = _input(case["input_file"])
        label = case["name"]
        counts = case["counts"]

        stacked = compute_contingency_graph(data, ContingencyGraphParams(graph_type="stacked"))
        assert stacked.params.graph_type == "stacked", label
        assert stacked.figure.layout["barmode"] == "stack", label
        assert [trace["y"] for trace in stacked.figure.data] == [
            [row[column_index] for row in counts]
            for column_index in range(len(case["column_labels"]))
        ], label

        percent = compute_contingency_graph(data, ContingencyGraphParams(graph_type="percent"))
        assert percent.params.graph_type == "percent", label
        assert percent.figure.layout["barmode"] == "stack", label
        assert all(
            trace["insidetextfont"] == {"color": "#ffffff"} for trace in percent.figure.data
        ), label
        assert all(
            trace["outsidetextfont"] == {"color": "#000000"} for trace in percent.figure.data
        ), label
        assert percent.figure.layout["yaxis"]["title"]["text"] == "Percent of row", label
        assert percent.figure.layout["yaxis"]["range"] == [0, 100], label
        assert percent.figure.layout["yaxis"]["ticktext"] == [
            "0%",
            "20%",
            "40%",
            "60%",
            "80%",
            "100%",
        ], label
        totals = [sum(row) for row in counts]
        for column_index, trace in enumerate(percent.figure.data):
            assert_close_sequence(
                trace["y"],
                [
                    (row[column_index] / total * 100) if total else 0.0
                    for row, total in zip(counts, totals, strict=True)
                ],
                label=f"{label}.percent.row[{column_index}]",
                rtol=1e-6,
                atol=1e-12,
            )
        json.dumps(percent.model_dump(), allow_nan=False)

        column_percent = compute_contingency_graph(
            data, ContingencyGraphParams(graph_type="percent", percent_base="column")
        )
        assert column_percent.params.percent_base == "column", label
        assert column_percent.figure.layout["yaxis"]["title"]["text"] == "Percent of column", label
        assert column_percent.figure.layout["yaxis"]["range"] == [0, 100], label
        assert column_percent.figure.layout["yaxis"]["ticktext"] == [
            "0%",
            "20%",
            "40%",
            "60%",
            "80%",
            "100%",
        ], label
        column_totals = [
            sum(row[column_index] for row in counts)
            for column_index in range(len(case["column_labels"]))
        ]
        for column_index, trace in enumerate(column_percent.figure.data):
            total = column_totals[column_index]
            assert_close_sequence(
                trace["y"],
                [(row[column_index] / total * 100) if total else 0.0 for row in counts],
                label=f"{label}.percent.column[{column_index}]",
                rtol=1e-6,
                atol=1e-12,
            )
        json.dumps(column_percent.model_dump(), allow_nan=False)


def test_contingency_graph_horizontal_matches_r_golden() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))

    for case in expected["cases"]:
        data = _input(case["input_file"])
        label = case["name"]
        counts = case["counts"]
        positions = [float(index) for index in range(len(case["row_labels"]))]

        horizontal = compute_contingency_graph(
            data, ContingencyGraphParams(orientation="horizontal")
        )
        for column_index, trace in enumerate(horizontal.figure.data):
            assert trace["orientation"] == "h", label
            assert trace["x"] == [row[column_index] for row in counts], label
            assert trace["y"] == positions, label
        layout = horizontal.figure.layout
        assert layout["yaxis"]["ticktext"] == [
            html.escape(row_label) for row_label in case["row_labels"]
        ], label
        assert layout["yaxis"]["title"]["text"] == "Rows", label
        assert layout["xaxis"]["title"]["text"] == "Count", label

        horizontal_percent = compute_contingency_graph(
            data, ContingencyGraphParams(graph_type="percent", orientation="horizontal")
        )
        totals = [sum(row) for row in counts]
        assert horizontal_percent.figure.layout["xaxis"]["title"]["text"] == ("Percent of row"), (
            label
        )
        assert horizontal_percent.figure.layout["xaxis"]["range"] == [0, 100], label
        assert horizontal_percent.figure.layout["xaxis"]["ticktext"] == [
            "0%",
            "20%",
            "40%",
            "60%",
            "80%",
            "100%",
        ], label
        assert horizontal_percent.figure.layout["yaxis"]["ticktext"] == [
            html.escape(row_label) for row_label in case["row_labels"]
        ], label
        for column_index, trace in enumerate(horizontal_percent.figure.data):
            assert trace["orientation"] == "h", label
            assert_close_sequence(
                trace["x"],
                [
                    (row[column_index] / total * 100) if total else 0.0
                    for row, total in zip(counts, totals, strict=True)
                ],
                label=f"{label}.horizontal.percent[{column_index}]",
                rtol=1e-6,
                atol=1e-12,
            )
            assert trace["y"] == positions, label
        json.dumps(horizontal_percent.model_dump(), allow_nan=False)


def test_contingency_graph_chi_square_matches_r_golden() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))

    for case in expected["cases"]:
        data = _input(case["input_file"])
        label = case["name"]
        yates = bool(case["params"]["yates_correction"])
        result = compute_contingency_graph(
            data,
            ContingencyGraphParams(show_chi_square=True, chi_square_yates_correction=yates),
        )
        expected_chi = case["chi_square"]
        assert result.chi_square is not None, label
        if not expected_chi["available"]:
            assert result.chi_square.available is False, label
            assert result.figure.layout["annotations"][0]["text"] == (
                "Chi-square test: not available"
            ), label
        else:
            assert result.chi_square.available is True, label
            assert result.chi_square.df == expected_chi["df"], label
            assert_close(
                result.chi_square.statistic,
                expected_chi["statistic"],
                label=f"{label}.chi_square.statistic",
                rtol=1e-5,
                atol=1e-12,
            )
            assert_close(
                result.chi_square.p_value,
                expected_chi["p_value"],
                label=f"{label}.chi_square.p_value",
                rtol=1e-5,
                atol=1e-12,
            )
            name = "Chi-square (Yates-corrected)" if yates else "Chi-square"
            assert result.figure.layout["annotations"][0]["text"] == (
                f"{name} = {format_statistic(expected_chi['statistic'])}, "
                f"df = {expected_chi['df']}, "
                f"p = {format_p_value(expected_chi['p_value'])}"
            ), label
        json.dumps(result.model_dump(), allow_nan=False)


def test_contingency_graph_long_row_labels_wrap_on_both_axes() -> None:
    labels = ["Very long treatment group label", "Short control"]
    data = _input("input_2x2.csv", row_labels=labels)
    expected = ["Very long treatment<br>group label", "Short control"]

    vertical = compute_contingency_graph(data, ContingencyGraphParams())
    assert vertical.row_labels == labels
    assert vertical.figure.layout["xaxis"]["ticktext"] == expected

    horizontal = compute_contingency_graph(
        data,
        ContingencyGraphParams(orientation="horizontal"),
    )
    assert horizontal.row_labels == labels
    assert horizontal.figure.layout["yaxis"]["ticktext"] == expected
    json.dumps(horizontal.model_dump(), allow_nan=False)


def test_contingency_graph_long_title_wraps_with_r_fixture_counts() -> None:
    data = _input("input_2x2.csv")
    title = "A very long contingency figure title that stretches across the top of the graph"
    short = compute_contingency_graph(
        data,
        ContingencyGraphParams(style=ContingencyGraphStyle(title="Counts")),
    )
    wrapped = compute_contingency_graph(
        data,
        ContingencyGraphParams(style=ContingencyGraphStyle(title=title)),
    )

    assert wrapped.params.style.title == title
    assert wrapped.figure.layout["title"]["text"] == (
        "A very long contingency figure title that stretches across<br>the top of the graph"
    )
    assert wrapped.figure.layout["margin"]["t"] > short.figure.layout["margin"]["t"]
    json.dumps(wrapped.model_dump(), allow_nan=False)


def test_contingency_graph_fisher_exact_matches_r_golden() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))

    for case in expected["cases"]:
        data = _input(case["input_file"])
        label = case["name"]
        result = compute_contingency_graph(
            data,
            ContingencyGraphParams(show_fisher_exact=True),
        )
        expected_fisher = case["fisher_exact"]
        assert result.params.show_fisher_exact is True, label
        assert result.fisher_exact is not None, label
        assert result.fisher_exact.available is expected_fisher["available"], label
        annotation_text = result.figure.layout["annotations"][0]["text"]
        if expected_fisher["available"]:
            assert_close(
                result.fisher_exact.p_value,
                expected_fisher["p_value"],
                label=f"{label}.fisher_exact.p_value",
                rtol=1e-5,
                atol=1e-12,
            )
            assert annotation_text == (
                f"Fisher exact (two-sided) p = {format_p_value(expected_fisher['p_value'])}"
            ), label
            assert result.notes == [], label
        else:
            assert annotation_text == "Fisher exact test: not available", label
            assert result.notes == [
                f"Fisher exact test is not available: {expected_fisher['note']}"
            ], label
        json.dumps(result.model_dump(), allow_nan=False)


def test_contingency_graph_expected_and_residuals_match_r_golden() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))

    for case in expected["cases"]:
        data = _input(case["input_file"])
        label = case["name"]
        result = compute_contingency_graph(
            data, ContingencyGraphParams(show_expected_residuals=True)
        )
        for column_index, trace in enumerate(result.figure.data):
            for row_index, item in enumerate(trace["customdata"]):
                assert item[0] == html.escape(case["row_labels"][row_index]), label
                expected_value = (
                    None if case["expected"] is None else case["expected"][row_index][column_index]
                )
                residual_value = (
                    None
                    if case["pearson_residuals"] is None
                    else case["pearson_residuals"][row_index][column_index]
                )
                if expected_value is None or residual_value is None:
                    assert item[1:] == ["not available", "not available"], label
                else:
                    assert_close(
                        float(item[1]),
                        expected_value,
                        label=f"{label}.expected[{row_index}][{column_index}]",
                        rtol=1e-5,
                        atol=1e-12,
                    )
                    assert_close(
                        float(item[2]),
                        residual_value,
                        label=f"{label}.residual[{row_index}][{column_index}]",
                        rtol=1e-5,
                        atol=1e-12,
                    )
        if case["expected"] is None:
            assert result.notes, label
        else:
            assert result.notes == [], label
        json.dumps(result.model_dump(), allow_nan=False)
