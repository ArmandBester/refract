from __future__ import annotations

import json

from app.graphs.auc import compute_auc_graph
from app.graphs.auc_models import AucGraphParams
from app.stats.area_under_curve import compute_area_under_curve
from app.stats.area_under_curve_models import (
    AreaUnderCurveColumn,
    AreaUnderCurveInput,
    AreaUnderCurveParams,
)


def _analysis():
    rows = [["1", "2"], ["2", "4"], ["3", "5"], ["4", "7"]]
    columns = [
        AreaUnderCurveColumn(title="X", role="x"),
        AreaUnderCurveColumn(title="Y", role="y"),
    ]
    inp = AreaUnderCurveInput(
        table_id=7, table_name="Methods", kind="xy", columns=columns, rows=rows
    )
    return compute_area_under_curve(inp, AreaUnderCurveParams())


def test_auc_graph_defaults() -> None:
    result = compute_auc_graph(_analysis(), AucGraphParams())
    assert result.figure is not None
    assert result.auc is not None
    assert result.notes == []
    json.dumps(result.figure.model_dump(), allow_nan=False)


def test_auc_graph_validation() -> None:
    params = AucGraphParams()
    assert params.show_baseline is True
    assert params.show_range is True