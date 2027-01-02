from __future__ import annotations

import json
from pathlib import Path

from app.graphs.auc import compute_auc_graph
from app.graphs.auc_models import AucGraphParams
from app.stats.area_under_curve import compute_area_under_curve
from app.stats.area_under_curve_models import AreaUnderCurveInput, AreaUnderCurveParams
from tests.golden.golden_checks import assert_close_sequence, load_expected, load_table

GOLDEN_DIR = Path(__file__).parent / "area_under_curve"


def _input() -> AreaUnderCurveInput:
    header, body = load_table(GOLDEN_DIR)
    from app.stats.area_under_curve_models import AreaUnderCurveColumn

    columns = [AreaUnderCurveColumn(title=header[0], role="x")]
    columns.extend(AreaUnderCurveColumn(title=title, role="y") for title in header[1:])
    return AreaUnderCurveInput(
        table_id=93,
        table_name="Area under the curve golden data",
        kind="xy",
        columns=columns,
        rows=body,
    )


def test_auc_graph_matches_auc_golden() -> None:
    expected = load_expected(GOLDEN_DIR)
    assert len(expected["cases"]) >= 1

    for case in expected["cases"]:
        params = AreaUnderCurveParams(**case["params"])
        analysis = compute_area_under_curve(_input(), params)
        graph = compute_auc_graph(analysis, AucGraphParams(analysis=params))

        assert graph.auc == analysis.y_results[0].auc if analysis.y_results else None

        if analysis.y_results and analysis.y_results[0].points:
            xs = [point[0] for point in analysis.y_results[0].points]
            # The graph sorts points by X for plotting.
            order = sorted(range(len(xs)), key=lambda i: xs[i])
            sorted_xs = [xs[i] for i in order]
            sorted_ys = [analysis.y_results[0].points[i][1] for i in order]
            curve = graph.figure.data[0]
            assert curve["type"] == "scatter"
            assert_close_sequence(
                curve["x"], sorted_xs, label=f"{case['name']}.curve.x", rtol=1e-9, atol=1e-12
            )
            assert_close_sequence(
                curve["y"], sorted_ys, label=f"{case['name']}.curve.y", rtol=1e-9, atol=1e-12
            )

        json.dumps(graph.model_dump(), allow_nan=False)