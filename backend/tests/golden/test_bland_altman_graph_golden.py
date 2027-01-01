from __future__ import annotations

import json
from pathlib import Path

from app.graphs.bland_altman import compute_bland_altman_graph
from app.graphs.bland_altman_models import BlandAltmanGraphParams
from app.stats.bland_altman import (
    BlandAltmanColumn,
    BlandAltmanInput,
    BlandAltmanParams,
    compute_bland_altman,
)
from tests.golden.golden_checks import assert_close_sequence, load_expected, load_table

GOLDEN_DIR = Path(__file__).parent / "bland_altman"


def _input(file_name: str) -> BlandAltmanInput:
    header, body = load_table(GOLDEN_DIR, file_name)
    columns = [
        BlandAltmanColumn(title=header[0], role="x"),
        BlandAltmanColumn(title=header[1], role="y"),
    ]
    return BlandAltmanInput(
        table_id=93,
        table_name="Bland-Altman golden data",
        kind="xy",
        columns=columns,
        rows=body,
    )


def test_bland_altman_graph_matches_golden() -> None:
    expected = load_expected(GOLDEN_DIR)
    assert len(expected["cases"]) >= 10

    for case in expected["cases"]:
        params = BlandAltmanParams(
            confidence_level=case["params"]["confidence_level"],
            alpha=case["params"]["alpha"],
        )
        analysis = compute_bland_altman(_input(case["input_file"]), params)
        label = case["name"]
        graph = compute_bland_altman_graph(analysis, BlandAltmanGraphParams())

        result = case["result"]
        if result["available"]:
            means = [point["mean"] for point in result["points"]]
            differences = [point["difference"] for point in result["points"]]
            points = graph.figure.data[0]
            assert points["type"] == "scatter"
            assert points["mode"] == "markers"
            assert_close_sequence(
                points["x"], means, label=f"{label}.points.x", rtol=1e-9, atol=1e-12
            )
            assert_close_sequence(
                points["y"],
                differences,
                label=f"{label}.points.y",
                rtol=1e-9,
                atol=1e-12,
            )
            # bias line present
            shapes = graph.figure.layout.get("shapes", [])
            assert len(shapes) >= 1
        else:
            assert graph.figure.data == []

        json.dumps(graph.model_dump(), allow_nan=False)
