from __future__ import annotations

import json
from pathlib import Path

from app.graphs.bubble import compute_bubble_graph
from app.graphs.bubble_models import BubbleGraphParams
from app.graphs.bubble_models import BubbleGraphInput
from app.graphs.models import GraphColumnSpec
from tests.golden.golden_checks import assert_close_sequence, load_table

GOLDEN_DIR = Path(__file__).parent / "pca"


def _input(rows: list[list[str | None]]) -> BubbleGraphInput:
    # Use the first three columns of the PCA golden input as X, Y, and size.
    trimmed = [[row[0], row[1], row[2]] for row in rows]
    return BubbleGraphInput(
        table_id=42,
        table_name="Bubble golden data",
        kind="multiple_variables",
        columns=[
            GraphColumnSpec(title="X", role="value"),
            GraphColumnSpec(title="Y", role="value"),
            GraphColumnSpec(title="Size", role="value"),
        ],
        rows=trimmed,
    )


def test_bubble_graph_scatter_matches_input() -> None:
    _titles, rows = load_table(GOLDEN_DIR, "basic.csv")
    result = compute_bubble_graph(
        _input(rows), BubbleGraphParams(x_column=0, y_column=1, size_column=2)
    )

    pairs = [
        (float(row[0]), float(row[1]))
        for row in rows
        if row[0] is not None and row[1] is not None and row[2] is not None
    ]
    # _parse_value may skip non-numeric; keep simple numeric pairs.
    xs = [pair[0] for pair in pairs]
    ys = [pair[1] for pair in pairs]

    assert result.figure.data, "bubble figure should have a trace"
    trace = result.figure.data[0]
    assert trace["type"] == "scatter"
    assert trace["mode"] == "markers"
    assert_close_sequence(trace["x"], xs, label="bubble.x", rtol=1e-12, atol=1e-12)
    assert_close_sequence(trace["y"], ys, label="bubble.y", rtol=1e-12, atol=1e-12)
    assert len(trace["marker"]["size"]) == len(xs)
    assert all(size > 0 for size in trace["marker"]["size"])

    json.dumps(result.model_dump(), allow_nan=False)
