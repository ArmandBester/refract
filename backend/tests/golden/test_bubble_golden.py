from __future__ import annotations

from pathlib import Path

from app.graphs.bubble import compute_bubble_graph
from app.graphs.bubble_models import BubbleGraphInput, BubbleGraphParams
from app.graphs.models import GraphColumnSpec
from tests.golden.golden_checks import (
    assert_close,
    assert_close_sequence,
    load_expected,
    load_table,
)

GOLDEN_DIR = Path(__file__).parent / "bubble"


def test_bubble_matches_golden() -> None:
    titles, rows = load_table(GOLDEN_DIR)
    expected = load_expected(GOLDEN_DIR)
    columns = [GraphColumnSpec(title=title, role="value", group=None) for title in titles]
    data = BubbleGraphInput(
        table_id=1,
        table_name="Bubble golden",
        kind="multiple_variables",
        columns=columns,
        rows=rows,
    )
    result = compute_bubble_graph(
        data,
        BubbleGraphParams(
            x_column=0,
            y_column=1,
            size_column=2,
            trend_line="none",
            show_size_legend=False,
        ),
    )
    assert len(result.figure.data) == int(expected["trace_count"])
    trace = result.figure.data[0]
    assert_close_sequence(
        trace["x"],
        expected["xs"],
        label="bubble.x",
        rtol=1e-12,
        atol=1e-12,
    )
    assert_close_sequence(
        trace["y"],
        expected["ys"],
        label="bubble.y",
        rtol=1e-12,
        atol=1e-12,
    )
    assert_close_sequence(
        trace["marker"]["size"],
        expected["marker_sizes"],
        label="bubble.marker_size",
        rtol=1e-9,
        atol=1e-9,
    )
    assert result.notes == expected["notes"]
    assert result.trend_line_results == []
    assert result.influence_plot is None