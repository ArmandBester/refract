from pathlib import Path

import pytest

from app.stats.multiple_linear_regression import compute_multiple_linear_regression
from app.stats.multiple_linear_regression_models import (
    MultipleLinearRegressionColumn,
    MultipleLinearRegressionInput,
    MultipleLinearRegressionParams,
)
from tests.golden.golden_checks import load_rows

GOLDEN_DIR = Path(__file__).resolve().parents[1] / "golden" / "multiple_linear_regression_refit"


def test_multiple_linear_regression_refit_golden() -> None:
    rows = load_rows(GOLDEN_DIR)
    result = compute_multiple_linear_regression(
        MultipleLinearRegressionInput(
            table_id=1,
            table_name="golden",
            kind="xy",
            columns=[
                MultipleLinearRegressionColumn(title="X1", role="x"),
                MultipleLinearRegressionColumn(title="X2", role="x"),
                MultipleLinearRegressionColumn(title="Y", role="y"),
            ],
            rows=rows,
        ),
        MultipleLinearRegressionParams(
            confidence_level=0.95,
            alpha=0.05,
            refit_omitted_indices=[11],
        ),
    )
    yr = result.y_results[0]
    assert yr.refit_omitted_indices == [11]
    assert yr.refit_regression is not None
    assert yr.refit_regression.available
    assert yr.refit_regression.r_squared == pytest.approx(0.9965436, rel=1e-5)
    assert yr.refit_regression.adjusted_r_squared == pytest.approx(0.9955561, rel=1e-5)
    assert yr.refit_regression.residual_standard_error == pytest.approx(0.349285, rel=1e-5)
    assert yr.refit_regression.n == 10
    assert yr.refit_influence is not None
    assert yr.refit_influence.available
    assert yr.refit_influence.cooks_distance_threshold == pytest.approx(0.8709443, rel=1e-5)
    assert yr.refit_influence.leverage_threshold == pytest.approx(0.9, rel=1e-5)
    assert any("Refit omitting flagged points 11." in n for n in yr.notes)
