from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from app.graphs.models import ColumnGraphInput, ColumnGraphParams
from tests.golden.golden_checks import assert_close, assert_close_sequence
from tests.unit.graph_analysis_support import build_column_graph as compute_column_graph

GOLDEN_DIR = Path(__file__).parent / "descriptive"


def _load_input() -> tuple[list[str], list[list[str | None]]]:
    with (GOLDEN_DIR / "input.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.reader(handle))
    titles = rows[0]
    data: list[list[str | None]] = [
        [cell if cell != "" else None for cell in row] for row in rows[1:]
    ]
    return titles, data


def _load_expected() -> dict[str, Any]:
    expected: dict[str, Any] = json.loads(
        (GOLDEN_DIR / "expected.json").read_text(encoding="utf-8")
    )
    return expected


def _graph(
    titles: list[str],
    rows: list[list[str | None]],
    **params: object,
) -> Any:
    return compute_column_graph(
        ColumnGraphInput(
            table_id=12,
            table_name="Golden graphs",
            kind="column",
            column_titles=titles,
            rows=rows,
        ),
        ColumnGraphParams(**params),  # type: ignore[arg-type]
    )


def _trace_by_name(
    result: Any,
    title: str,
    *,
    fill: str | None = None,
    mode: str | None = None,
) -> dict[str, Any]:
    matches = [
        trace
        for trace in result.figure.data
        if trace.get("name") == title
        and trace.get("fill") == fill
        and (mode is None or trace.get("mode") == mode)
    ]
    assert len(matches) == 1, f"{title}: expected one trace with fill={fill!r}"
    trace: dict[str, Any] = matches[0]
    return trace


def _assert_close(actual: float, expected: float, *, label: str) -> None:
    assert_close(actual, expected, label=label, rtol=1e-8, atol=1e-10)


def test_column_graphs_match_r_golden_descriptive_values() -> None:
    titles, rows = _load_input()
    expected = _load_expected()
    confidence_level = float(expected["params"]["confidence_level"])
    frequency_bins = int(expected["params"]["frequency_bins"])

    dot = _graph(titles, rows, graph_type="dot")
    for column in expected["columns"]:
        title = column["column_title"]
        if column["n"] == 0:
            assert not next(c for c in dot.columns if c.title == title).available
            continue
        values: list[float] = []
        for row in rows:
            cell = row[titles.index(title)]
            if cell is not None and cell not in ("abc", "NaN"):
                values.append(float(cell))
        trace = _trace_by_name(dot, title)
        assert_close_sequence(trace["y"], values, label=f"{title}.dot.y", rtol=1e-12, atol=1e-12)

    bar_sd = _graph(
        titles,
        rows,
        graph_type="bar",
        bar_statistic="mean",
        error_bar="sd",
        confidence_level=confidence_level,
    )
    bar_median = _graph(
        titles,
        rows,
        graph_type="bar",
        bar_statistic="median",
        error_bar="none",
        confidence_level=confidence_level,
    )
    bar_ci = _graph(
        titles,
        rows,
        graph_type="bar",
        bar_statistic="mean",
        error_bar="ci",
        confidence_level=confidence_level,
    )
    box = _graph(titles, rows, graph_type="box", confidence_level=confidence_level)
    violin = _graph(titles, rows, graph_type="violin", confidence_level=confidence_level)
    qq = _graph(titles, rows, graph_type="qq", confidence_level=confidence_level)
    histogram = _graph(
        titles,
        rows,
        graph_type="histogram",
        confidence_level=confidence_level,
        frequency_bins=frequency_bins,
    )

    for column in expected["columns"]:
        title = column["column_title"]
        if column["n"] == 0:
            assert not next(c for c in violin.columns if c.title == title).available
            assert not next(c for c in qq.columns if c.title == title).available
            assert not next(c for c in histogram.columns if c.title == title).available
            continue

        sd_trace = _trace_by_name(bar_sd, title)
        _assert_close(sd_trace["y"][0], column["mean"], label=f"{title}.bar.mean")
        _assert_close(sd_trace["error_y"]["array"][0], column["sd"], label=f"{title}.bar.sd")
        assert f"mean = {column['mean']:.6g}" in sd_trace["text"][0]
        assert f"n = {column['n']}" in sd_trace["text"][0]

        median_trace = _trace_by_name(bar_median, title)
        _assert_close(median_trace["y"][0], column["median"], label=f"{title}.bar.median")
        assert f"median = {column['median']:.6g}" in median_trace["text"][0]
        assert f"n = {column['n']}" in median_trace["text"][0]

        ci_trace = _trace_by_name(bar_ci, title)
        expected_half_width = (column["ci_upper"] - column["ci_lower"]) / 2.0
        _assert_close(
            ci_trace["error_y"]["array"][0],
            expected_half_width,
            label=f"{title}.bar.ci",
        )

        box_trace = _trace_by_name(box, title, fill="toself")
        assert_close_sequence(
            box_trace["y"],
            [column["q1"], column["q1"], column["q3"], column["q3"], column["q1"]],
            label=f"{title}.box",
            rtol=1e-8,
            atol=1e-10,
        )
        median_box = _trace_by_name(box, title, fill=None, mode="lines")
        assert_close_sequence(
            median_box["y"],
            [column["median"], column["median"]],
            label=f"{title}.box.median",
            rtol=1e-8,
            atol=1e-10,
        )

        violin_available = column["n"] >= 2 and column["q1"] != column["q3"]
        violin_column = next(c for c in violin.columns if c.title == title)
        assert violin_column.available is violin_available, title
        if violin_available:
            polygon = _trace_by_name(violin, title, fill="toself")
            assert len(polygon["x"]) == 2 * 65 + 1

        qq_column = next(c for c in qq.columns if c.title == title)
        if column["qq"]:
            assert qq_column.available is True, title
            qq_trace = _trace_by_name(qq, title, mode="markers")
            assert_close_sequence(
                qq_trace["x"],
                [point["theoretical"] for point in column["qq"]],
                label=f"{title}.qq.x",
                rtol=1e-8,
                atol=1e-10,
            )
            assert_close_sequence(
                qq_trace["y"],
                [point["sample"] for point in column["qq"]],
                label=f"{title}.qq.y",
                rtol=1e-8,
                atol=1e-10,
            )
        else:
            assert qq_column.available is False, title

        histogram_column = next(c for c in histogram.columns if c.title == title)
        assert histogram_column.available is True, title
        histogram_trace = _trace_by_name(histogram, title)
        assert histogram_trace["type"] == "bar"
        assert histogram_trace["y"] == [item["count"] for item in column["frequency"]]
        if len(column["frequency"]) == 1:
            constant_bin = column["frequency"][0]
            assert_close_sequence(
                histogram_trace["x"],
                [constant_bin["lower"]],
                label=f"{title}.histogram.x",
                rtol=1e-6,
                atol=1e-12,
            )
        else:
            assert_close_sequence(
                histogram_trace["x"],
                [(item["lower"] + item["upper"]) / 2.0 for item in column["frequency"]],
                label=f"{title}.histogram.x",
                rtol=1e-8,
                atol=1e-10,
            )
            assert_close_sequence(
                histogram_trace["width"],
                [item["upper"] - item["lower"] for item in column["frequency"]],
                label=f"{title}.histogram.width",
                rtol=1e-8,
                atol=1e-10,
            )

    json.dumps(bar_ci.model_dump(), allow_nan=False)
    json.dumps(box.model_dump(), allow_nan=False)
    json.dumps(violin.model_dump(), allow_nan=False)
    json.dumps(qq.model_dump(), allow_nan=False)
    json.dumps(histogram.model_dump(), allow_nan=False)
