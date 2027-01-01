from __future__ import annotations

import json
from pathlib import Path

from app.graphs.pie import compute_pie_graph
from app.graphs.pie_models import PieGraphParams
from app.stats.parts_of_whole import (
    PartsOfWholeColumn,
    PartsOfWholeInput,
    PartsOfWholeParams,
    compute_parts_of_whole,
)
from tests.golden.golden_checks import assert_close_sequence, load_expected, load_table

GOLDEN_DIR = Path(__file__).parent / "parts_of_whole"


def _input(file_name: str) -> PartsOfWholeInput:
    header, body = load_table(GOLDEN_DIR, file_name)
    columns = [
        PartsOfWholeColumn(title=header[0], role="label"),
        PartsOfWholeColumn(title=header[1], role="value"),
    ]
    return PartsOfWholeInput(
        table_id=91,
        table_name="Parts golden data",
        kind="parts_of_whole",
        columns=columns,
        rows=body,
    )


def test_pie_graph_matches_parts_of_whole_golden() -> None:
    expected = load_expected(GOLDEN_DIR)
    assert len(expected["cases"]) >= 6

    for case in expected["cases"]:
        analysis = compute_parts_of_whole(_input(case["input_file"]), PartsOfWholeParams())
        label = case["name"]
        pie = compute_pie_graph(analysis, PieGraphParams())

        expected_labels = [slice_["label"] for slice_ in case["slices"]]
        expected_values = [slice_["value"] for slice_ in case["slices"]]
        assert pie.labels == expected_labels, f"{label}: labels"
        assert_close_sequence(
            pie.values,
            expected_values,
            label=f"{label}.values",
            rtol=1e-9,
            atol=1e-12,
        )

        if analysis.available:
            trace = pie.figure.data[0]
            assert trace["type"] == "pie"
            assert trace["labels"] == expected_labels, f"{label}: trace labels"
            assert_close_sequence(
                trace["values"],
                expected_values,
                label=f"{label}.trace.values",
                rtol=1e-9,
                atol=1e-12,
            )
        else:
            assert pie.figure.data == [], f"{label}: empty figure"

        json.dumps(pie.model_dump(), allow_nan=False)
