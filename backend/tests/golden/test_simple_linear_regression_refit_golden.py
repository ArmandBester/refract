from pathlib import Path

import pytest

from app.stats.simple_linear_regression import compute_simple_linear_regression
from app.stats.simple_linear_regression_models import (
    SimpleLinearRegressionColumn,
    SimpleLinearRegressionInput,
    SimpleLinearRegressionParams,
)
from tests.golden.golden_checks import load_rows

GOLDEN_DIR = Path(__file__).resolve().parents[1] / "golden" / "simple_linear_regression_refit"


def test_simple_linear_regression_refit_golden() -> None:
    rows = load_rows(GOLDEN_DIR)
    data = SimpleLinearRegressionInput(
        table_id=1,
        table_name="golden",
        kind="xy",
        columns=[
            SimpleLinearRegressionColumn(title="X", role="x"),
            SimpleLinearRegressionColumn(title="Y", role="y"),
        ],
        rows=rows,
    )
    params = SimpleLinearRegressionParams(
        confidence_level=0.95,
        alpha=0.05,
        refit_omitted_indices=[11],
    )
    result = compute_simple_linear_regression(data, params)
    yr = result.y_results[0]
    # R-derived constants.
    assert yr.refit_omitted_indices == [11]
    assert yr.refit_regression is not None
    assert yr.refit_regression.available
    assert yr.refit_regression.slope == pytest.approx(1.995152, rel=1e-5)
    assert yr.refit_regression.intercept == pytest.approx(0.06666667, rel=1e-5)
    assert yr.refit_regression.r_squared == pytest.approx(0.9991418, rel=1e-5)
    assert yr.refit_regression.n == 10
    assert yr.refit_influence is not None
    assert yr.refit_influence.available
    assert yr.refit_influence.cooks_distance_threshold == pytest.approx(
        0.7568285, rel=1e-5
    )
    assert yr.refit_influence.leverage_threshold == pytest.approx(0.6, rel=1e-5)
    assert any("Refit omitting flagged points 11." in n for n in yr.notes)
