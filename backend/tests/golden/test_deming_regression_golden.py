from __future__ import annotations

import csv
import json
import math
from pathlib import Path

from app.stats.deming_regression import compute_deming_regression
from app.stats.deming_regression_models import (
    DemingRegressionColumn,
    DemingRegressionInput,
    DemingRegressionParams,
)

GOLDEN_DIR = Path(__file__).resolve().parents[1] / "golden" / "deming_regression"


def _load_input() -> list[list[str | None]]:
    with (GOLDEN_DIR / "input.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.reader(handle))
    return [[cell if cell != "" else None for cell in row] for row in rows[1:]]


def _assert_close(actual, expected, *, label: str) -> None:
    if expected is None:
        assert actual is None, f"{label}: expected None, got {actual!r}"
        return
    assert actual is not None, f"{label}: expected {expected!r}, got None"
    assert math.isclose(actual, expected, rel_tol=1e-7, abs_tol=1e-9), (
        f"{label}: expected {expected!r}, got {actual!r}"
    )


def test_deming_regression_golden() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    rows = _load_input()
    data = DemingRegressionInput(
        table_id=1,
        table_name="golden",
        kind="xy",
        columns=[
            DemingRegressionColumn(title="X", role="x"),
            DemingRegressionColumn(title="Y", role="y"),
        ],
        rows=rows,
    )
    for case in expected["cases"]:
        params = DemingRegressionParams(**case["params"])
        result = compute_deming_regression(data, params)
        assert result.n_pairs == case["n_pairs"]
        assert result.available is case["available"]
        assert result.residual_degrees_of_freedom == case["residual_degrees_of_freedom"]
        _assert_close(result.slope, case["slope"], label="slope")
        _assert_close(result.intercept, case["intercept"], label="intercept")
        _assert_close(
            result.slope_standard_error,
            case["slope_standard_error"],
            label="slope_se",
        )
        _assert_close(
            result.intercept_standard_error,
            case["intercept_standard_error"],
            label="intercept_se",
        )
        _assert_close(
            result.slope_ci_lower,
            case["slope_ci_lower"],
            label="slope_ci_lower",
        )
        _assert_close(
            result.slope_ci_upper,
            case["slope_ci_upper"],
            label="slope_ci_upper",
        )
        _assert_close(
            result.intercept_ci_lower,
            case["intercept_ci_lower"],
            label="intercept_ci_lower",
        )
        _assert_close(
            result.intercept_ci_upper,
            case["intercept_ci_upper"],
            label="intercept_ci_upper",
        )
