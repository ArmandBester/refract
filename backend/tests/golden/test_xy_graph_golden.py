from __future__ import annotations

import json
from pathlib import Path

from app.graphs.models import GraphColumnSpec, XyGraphInput, XyGraphParams
from app.graphs.xy import compute_xy_graph
from tests.golden.golden_checks import assert_close_sequence, load_expected, load_table

GOLDEN_DIR = Path(__file__).parent / "simple_linear_regression"


def _input(rows: list[list[str | None]]) -> XyGraphInput:
    return XyGraphInput(
        table_id=1,
        table_name="XY golden data",
        kind="xy",
        columns=[
            GraphColumnSpec(title="X", role="x"),
            GraphColumnSpec(title="Y", role="y"),
        ],
        rows=rows,
    )


def test_xy_graph_scatter_matches_input() -> None:
    titles, rows = load_table(GOLDEN_DIR)
    # Use only the first two columns (X, Y).
    trimmed = [[row[0], row[1]] for row in rows]
    result = compute_xy_graph(_input(trimmed), XyGraphParams(graph_type="scatter"))

    pairs = [
        (float(row[0]), float(row[1]))
        for row in trimmed
        if row[0] is not None and row[1] is not None
    ]
    xs = [pair[0] for pair in pairs]
    ys = [pair[1] for pair in pairs]

    assert result.figure.data, "scatter figure should have a trace"
    trace = result.figure.data[0]
    assert trace["type"] == "scatter"
    assert trace["mode"] == "markers"
    assert_close_sequence(trace["x"], xs, label="xy.scatter.x", rtol=1e-12, atol=1e-12)
    assert_close_sequence(trace["y"], ys, label="xy.scatter.y", rtol=1e-12, atol=1e-12)

    json.dumps(result.model_dump(), allow_nan=False)
