from __future__ import annotations

import json
from pathlib import Path

from app.graphs.models import GraphColumnSpec, XyGraphInput, XyGraphParams
from app.graphs.xy import compute_xy_graph
from tests.golden.golden_checks import assert_close, load_expected, load_table

GOLDEN_DIR = Path(__file__).parent / "simple_linear_regression"


def _input(rows: list[list[str | None]]) -> XyGraphInput:
    trimmed = [[row[0], row[1]] for row in rows]
    return XyGraphInput(
        table_id=1,
        table_name="XY golden data",
        kind="xy",
        columns=[
            GraphColumnSpec(title="X", role="x"),
            GraphColumnSpec(title="Y", role="y"),
        ],
        rows=trimmed,
    )


def test_xy_graph_scatter_matches_input() -> None:
    _titles, rows = load_table(GOLDEN_DIR)
    result = compute_xy_graph(_input(rows), XyGraphParams(graph_type="scatter"))

    pairs = [
        (float(row[0]), float(row[1]))
        for row in rows
        if row[0] is not None and row[1] is not None
    ]
    xs = [pair[0] for pair in pairs]
    ys = [pair[1] for pair in pairs]

    assert result.figure.data, "scatter figure should have a trace"
    trace = result.figure.data[0]
    assert trace["type"] == "scatter"
    assert trace["mode"] == "markers"
    assert trace["x"] == xs
    assert trace["y"] == ys

    json.dumps(result.model_dump(), allow_nan=False)


def test_xy_graph_regression_matches_r() -> None:
    _titles, rows = load_table(GOLDEN_DIR)
    expected = load_expected(GOLDEN_DIR)
    case = expected["cases"][0]
    want = case["y_results"][0]["regression"]
    result = compute_xy_graph(_input(rows), XyGraphParams(graph_type="regression"))

    fitted = next(trace for trace in result.figure.data if trace.get("name") == "Fitted line")
    slope = (fitted["y"][-1] - fitted["y"][0]) / (fitted["x"][-1] - fitted["x"][0])
    intercept = fitted["y"][0] - slope * fitted["x"][0]

    assert_close(slope, want["slope"], label="xy.regression.slope", rtol=1e-9, atol=1e-9)
    assert_close(intercept, want["intercept"], label="xy.regression.intercept", rtol=1e-9, atol=1e-9)

    json.dumps(result.model_dump(), allow_nan=False)
