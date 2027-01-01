from __future__ import annotations

import json
from pathlib import Path

from app.graphs.roc import compute_roc_graph
from app.graphs.roc_models import RocGraphParams
from app.stats.roc import RocColumn, RocInput, RocParams, compute_roc
from tests.golden.golden_checks import assert_close_sequence, load_expected, load_table

GOLDEN_DIR = Path(__file__).parent / "roc"


def _input(file_name: str) -> RocInput:
    header, body = load_table(GOLDEN_DIR, file_name)
    columns = [
        RocColumn(title=header[0], role="value"),
        RocColumn(title=header[1], role="value"),
    ]
    return RocInput(
        table_id=92,
        table_name="ROC golden data",
        kind="column",
        columns=columns,
        rows=body,
    )


def test_roc_graph_matches_roc_golden() -> None:
    expected = load_expected(GOLDEN_DIR)
    assert len(expected["cases"]) >= 10

    for case in expected["cases"]:
        params = RocParams(**case["params"])
        analysis = compute_roc(_input(case["input_file"]), params)
        label = case["name"]
        graph = compute_roc_graph(analysis, RocGraphParams())

        assert graph.auc == analysis.auc
        assert graph.ci_lower == analysis.ci_lower
        assert graph.ci_upper == analysis.ci_upper

        if analysis.available:
            xs = [1.0 - point["specificity"] for point in case["result"]["points"]]
            ys = [point["sensitivity"] for point in case["result"]["points"]]
            curve = graph.figure.data[0]
            assert curve["type"] == "scatter"
            assert curve["name"] == "ROC curve"
            assert_close_sequence(
                curve["x"], xs, label=f"{label}.curve.x", rtol=1e-9, atol=1e-12
            )
            assert_close_sequence(
                curve["y"], ys, label=f"{label}.curve.y", rtol=1e-9, atol=1e-12
            )
            # diagonal reference line is always drawn
            diagonal = graph.figure.data[1]
            assert diagonal["name"] == "Chance"
            assert diagonal["x"] == [0.0, 1.0]
            assert diagonal["y"] == [0.0, 1.0]
        else:
            assert graph.figure.data[0]["name"] == "Chance"

        json.dumps(graph.model_dump(), allow_nan=False)
