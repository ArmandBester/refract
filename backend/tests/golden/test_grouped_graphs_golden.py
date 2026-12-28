from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from app.graphs.models import (
    GraphColumnSpec,
    GroupedGraphInput,
    GroupedGraphParams,
)
from tests.golden.golden_checks import assert_close
from tests.unit.graph_analysis_support import build_grouped_graph as compute_grouped_graph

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
    return compute_grouped_graph(
        GroupedGraphInput(
            table_id=15,
            table_name="Golden grouped graphs",
            kind="grouped",
            columns=[GraphColumnSpec(title=title, role="value") for title in titles],
            rows=rows,
        ),
        GroupedGraphParams(**params),  # type: ignore[arg-type]
    )


def _trace_by_name(result: Any, title: str) -> dict[str, Any]:
    matches = [trace for trace in result.figure.data if trace.get("name") == title]
    assert len(matches) == 1, f"{title}: expected exactly one trace"
    trace: dict[str, Any] = matches[0]
    return trace


def _assert_close(actual: float, expected: float, *, label: str) -> None:
    assert_close(actual, expected, label=label, rtol=1e-8, atol=1e-10)


def test_grouped_bars_match_r_golden_descriptive_values() -> None:
    titles, rows = _load_input()
    expected = _load_expected()
    confidence_level = float(expected["params"]["confidence_level"])

    mean_sd = _graph(
        titles,
        rows,
        bar_statistic="mean",
        error_bar="sd",
        confidence_level=confidence_level,
    )
    mean_ci = _graph(
        titles,
        rows,
        bar_statistic="mean",
        error_bar="ci",
        confidence_level=confidence_level,
    )
    median_none = _graph(
        titles,
        rows,
        bar_statistic="median",
        error_bar="none",
        confidence_level=confidence_level,
    )
    assert mean_sd.figure.layout["xaxis"]["ticktext"] == titles

    for position, column in enumerate(expected["columns"]):
        title = column["column_title"]
        group = mean_sd.groups[position]
        assert group.group_index == position
        assert group.title == title
        assert group.column_indices == [position]
        assert group.n == column["n"]
        if column["n"] == 0:
            assert group.available is False
            assert group.note == "No numeric values"
            assert not any(trace.get("name") == title for trace in mean_sd.figure.data)
            continue

        assert group.available is True
        sd_trace = _trace_by_name(mean_sd, title)
        _assert_close(sd_trace["y"][0], column["mean"], label=f"{title}.mean")
        _assert_close(sd_trace["error_y"]["array"][0], column["sd"], label=f"{title}.sd")
        assert f"mean = {column['mean']:.6g}" in sd_trace["text"][0]
        assert f"n = {column['n']}" in sd_trace["text"][0]

        ci_trace = _trace_by_name(mean_ci, title)
        expected_half_width = (column["ci_upper"] - column["ci_lower"]) / 2.0
        _assert_close(
            ci_trace["error_y"]["array"][0],
            expected_half_width,
            label=f"{title}.ci",
        )

        median_trace = _trace_by_name(median_none, title)
        _assert_close(median_trace["y"][0], column["median"], label=f"{title}.median")
        assert f"median = {column['median']:.6g}" in median_trace["text"][0]
        assert f"n = {column['n']}" in median_trace["text"][0]

    json.dumps(mean_sd.model_dump(), allow_nan=False)
    json.dumps(mean_ci.model_dump(), allow_nan=False)
    json.dumps(median_none.model_dump(), allow_nan=False)
