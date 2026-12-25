from __future__ import annotations

import csv
import json
import math
from pathlib import Path

from app.stats.nonlinear_regression import compute_nonlinear_regression
from app.stats.nonlinear_regression_models import (
    NonlinearRegressionColumn,
    NonlinearRegressionInput,
    NonlinearRegressionParams,
)

GOLDEN_DIR = Path(__file__).resolve().parents[1] / "golden" / "nonlinear_custom"


def _load_input(name: str) -> list[list[str | None]]:
    with (GOLDEN_DIR / name).open(newline="", encoding="utf-8") as handle:
        rows = list(csv.reader(handle))
    return [[cell if cell != "" else None for cell in row] for row in rows[1:]]


def _close(actual, expected, *, label: str, rtol: float, atol: float) -> None:
    if expected is None:
        assert actual is None, f"{label}: expected None, got {actual!r}"
        return
    assert actual is not None, f"{label}: expected {expected!r}, got None"
    assert math.isclose(actual, expected, rel_tol=rtol, abs_tol=atol), (
        f"{label}: expected {expected!r}, got {actual!r}"
    )


def test_nonlinear_custom_golden() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["cases"]) == 4
    for case in expected["cases"]:
        params = NonlinearRegressionParams(**case["params"])
        data = NonlinearRegressionInput(
            table_id=1,
            table_name="golden",
            kind="xy",
            columns=[
                NonlinearRegressionColumn(title="X", role="x"),
                NonlinearRegressionColumn(title="Y", role="y"),
            ],
            rows=_load_input(case["input"]),
        )
        result = compute_nonlinear_regression(data, params)
        assert result.params == params
        y_result = result.y_results[0]
        assert y_result.n_pairs == case["n_pairs"]
        assert y_result.missing_pairs == case["missing_pairs"]
        assert y_result.non_numeric_pairs == 0
        fit = y_result.fit
        want = case["fit"]
        assert fit.available is want["available"]
        assert fit.equation == want["equation"]
        assert fit.equation_label == want["equation_label"]
        assert fit.formula == want["formula"]
        assert fit.n == want["n"]
        assert fit.parameter_count == want["parameter_count"]
        assert fit.fitted_parameter_count == want["fitted_parameter_count"]
        assert fit.residual_degrees_of_freedom == want["residual_degrees_of_freedom"]
        assert len(fit.parameters) == len(want["parameters"])
        for got, expected_param in zip(fit.parameters, want["parameters"], strict=True):
            assert got.name == expected_param["name"]
            assert got.fixed is expected_param["fixed"]
            _close(
                got.estimate,
                expected_param["estimate"],
                label=f"{case['id']}.{got.name}.estimate",
                rtol=1e-3,
                atol=1e-4,
            )
            _close(
                got.standard_error,
                expected_param["standard_error"],
                label=f"{case['id']}.{got.name}.se",
                rtol=1e-3,
                atol=2e-4,
            )
            for field in ("t", "p_value"):
                _close(
                    getattr(got, field),
                    expected_param[field],
                    label=f"{case['id']}.{got.name}.{field}",
                    rtol=2e-3,
                    atol=5e-4,
                )
            for field in ("ci_lower", "ci_upper"):
                _close(
                    getattr(got, field),
                    expected_param[field],
                    label=f"{case['id']}.{got.name}.{field}",
                    rtol=1e-3,
                    atol=2e-4,
                )
        _close(
            fit.r_squared,
            want["r_squared"],
            label=f"{case['id']}.r_squared",
            rtol=1e-4,
            atol=1e-5,
        )
        _close(
            fit.residual_standard_error,
            want["residual_standard_error"],
            label=f"{case['id']}.rse",
            rtol=1e-3,
            atol=2e-4,
        )
        assert len(fit.curve) == len(want["curve"])
        for got_point, expected_point in zip(fit.curve, want["curve"], strict=True):
            _close(
                got_point.x,
                expected_point["x"],
                label=f"{case['id']}.curve.x",
                rtol=1e-9,
                atol=1e-10,
            )
            _close(
                got_point.y,
                expected_point["y"],
                label=f"{case['id']}.curve.y",
                rtol=2e-4,
                atol=2e-4,
            )
