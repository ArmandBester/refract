from __future__ import annotations

import json

import pytest

from app.stats.area_under_curve import compute_area_under_curve
from app.stats.area_under_curve_models import (
    AreaUnderCurveColumn,
    AreaUnderCurveInput,
    AreaUnderCurveInputError,
    AreaUnderCurveParams,
)


def _input(rows, *, columns=None, kind="xy"):
    return AreaUnderCurveInput(
        table_id=7,
        table_name="Methods",
        kind=kind,
        columns=columns
        or [
            AreaUnderCurveColumn(title="X", role="x"),
            AreaUnderCurveColumn(title="Y", role="y"),
        ],
        rows=rows,
    )


def test_area_under_curve_basic():
    result = compute_area_under_curve(
        _input([["1", "2"], ["2", "4"], ["3", "5"], ["4", "7"]]),
        AreaUnderCurveParams(),
    )
    assert result.x_column_index == 0
    assert result.x_column_title == "X"
    assert len(result.y_results) == 1
    yr = result.y_results[0]
    assert yr.title == "Y"
    assert yr.n_pairs == 4
    assert yr.missing_pairs == 0
    assert yr.non_numeric_pairs == 0
    assert yr.auc == pytest.approx(13.5)
    assert result.summary
    json.dumps(result.model_dump(), allow_nan=False)


def test_area_under_curve_validation_errors():
    with pytest.raises(AreaUnderCurveInputError, match="XY tables"):
        compute_area_under_curve(_input([["1", "2"]], kind="column"), AreaUnderCurveParams())
    with pytest.raises(AreaUnderCurveInputError, match="exactly one X column"):
        compute_area_under_curve(
            _input(
                [["1", "2"]],
                columns=[
                    AreaUnderCurveColumn(title="Y1", role="y"),
                    AreaUnderCurveColumn(title="Y2", role="y"),
                ],
            ),
            AreaUnderCurveParams(),
        )
    with pytest.raises(AreaUnderCurveInputError, match="at least one Y column"):
        compute_area_under_curve(
            _input([["1", "2"]], columns=[AreaUnderCurveColumn(title="X", role="x")]),
            AreaUnderCurveParams(),
        )


def test_area_under_curve_bootstrap_reproducible_and_bounded():
    result_a = compute_area_under_curve(
        _input([["1", "2"], ["2", "4"], ["3", "5"], ["4", "7"]]),
        AreaUnderCurveParams(bootstrap_replicates=100, bootstrap_seed=7),
    )
    result_b = compute_area_under_curve(
        _input([["1", "2"], ["2", "4"], ["3", "5"], ["4", "7"]]),
        AreaUnderCurveParams(bootstrap_replicates=100, bootstrap_seed=7),
    )
    yr_a = result_a.y_results[0]
    yr_b = result_b.y_results[0]
    assert yr_a.auc_ci_lower is not None
    assert yr_a.auc_ci_upper is not None
    assert yr_a.auc_ci_lower == yr_b.auc_ci_lower
    assert yr_a.auc_ci_upper == yr_b.auc_ci_upper
    assert yr_a.auc_ci_lower <= yr_a.auc <= yr_a.auc_ci_upper


def test_area_under_curve_bootstrap_disabled():
    result = compute_area_under_curve(
        _input([["1", "2"], ["2", "4"], ["3", "5"], ["4", "7"]]),
        AreaUnderCurveParams(),
    )
    yr = result.y_results[0]
    assert yr.auc_ci_lower is None
    assert yr.auc_ci_upper is None


def test_area_under_curve_edge_cases():
    # single paired point -> zero area
    result = compute_area_under_curve(
        _input([["1", "2"]]), AreaUnderCurveParams()
    )
    assert result.y_results[0].auc == pytest.approx(0.0)
    assert result.y_results[0].n_pairs == 1

    # all X equal -> zero area
    result = compute_area_under_curve(
        _input([["1", "2"], ["1", "4"], ["1", "5"]]), AreaUnderCurveParams()
    )
    assert result.y_results[0].auc == pytest.approx(0.0)

    # negative baseline
    result = compute_area_under_curve(
        _input([["1", "2"], ["2", "4"], ["3", "5"], ["4", "7"]]),
        AreaUnderCurveParams(baseline=-1.0),
    )
    assert result.y_results[0].auc == pytest.approx(13.5 + 3.0)

    # unsorted X produces a warning check
    result = compute_area_under_curve(
        _input([["1", "2"], ["3", "4"], ["2", "5"]]), AreaUnderCurveParams()
    )
    statuses = {check.name: check.status for check in result.checks}
    assert statuses["X in ascending order"] == "warning"
