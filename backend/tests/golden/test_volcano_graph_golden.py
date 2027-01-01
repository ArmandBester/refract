from __future__ import annotations

import json
import math
from pathlib import Path

from app.graphs.models import VolcanoGraphParams
from app.graphs.volcano import compute_volcano_graph
from app.stats.multiple_t import (
    MultipleTColumn,
    MultipleTInput,
    MultipleTParams,
    compute_multiple_t,
)
from tests.golden.golden_checks import assert_close_sequence, load_expected, load_table

GOLDEN_DIR = Path(__file__).parent / "multiple_t"


def _build_input(case: dict, titles: list[str], rows: list[list[str | None]]) -> MultipleTInput:
    input_columns = case["input_columns"]
    source_indices = [int(column["source_index"]) for column in input_columns]
    columns = [
        MultipleTColumn(
            title=str(column["title"]),
            role="value",
            group=column["group"],
        )
        for column in input_columns
    ]
    remapped_rows = [[row[source_index] for source_index in source_indices] for row in rows]
    return MultipleTInput(
        table_id=12,
        table_name="Multiple t golden data",
        kind=case["expected_kind"],
        columns=columns,
        rows=remapped_rows,
    )


def test_volcano_graph_matches_multiple_t_golden() -> None:
    titles, rows = load_table(GOLDEN_DIR)
    expected = load_expected(GOLDEN_DIR)
    assert len(expected["cases"]) >= 10

    for case in expected["cases"]:
        params = MultipleTParams(**case["params"])
        analysis = compute_multiple_t(_build_input(case, titles, rows), params)
        label = case["name"]
        graph = compute_volcano_graph(
            analysis,
            VolcanoGraphParams(
                alpha=case["params"].get("alpha", 0.05),
            ),
        )

        # Collect available comparisons in case order.
        available = [
            comparison
            for comparison in case["comparisons"]
            if comparison["available"]
            and comparison["estimate"] is not None
            and comparison["adjusted_p_value"] is not None
        ]
        xs = [comparison["estimate"] for comparison in available]
        ys = [
            -math.log10(comparison["adjusted_p_value"])
            if comparison["adjusted_p_value"] > 0
            else 300.0
            for comparison in available
        ]

        assert len(graph.points) == len(case["comparisons"])
        got_xs = [point.effect for point in graph.points if point.available]
        got_ys = [point.neg_log10_p for point in graph.points if point.available]
        assert_close_sequence(
            got_xs, xs, label=f"{label}.x", rtol=1e-6, atol=1e-9
        )
        assert_close_sequence(
            got_ys, ys, label=f"{label}.y", rtol=1e-6, atol=1e-9
        )
        if available:
            assert graph.figure.data, f"{label}: figure has traces"
        else:
            assert graph.figure.data == []

        json.dumps(graph.model_dump(), allow_nan=False)
