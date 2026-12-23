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

GOLDEN_DIR = Path(__file__).resolve().parents[1] / "golden" / "nonlinear_regression"


def _load_input(filename: str) -> list[list[str | None]]:
    with (GOLDEN_DIR / filename).open(newline="", encoding="utf-8") as handle:
        rows = list(csv.reader(handle))
    return [[cell if cell != "" else None for cell in row] for row in rows[1:]]


def _assert_close(
    actual: float | None,
    expected: float | None,
    *,
    label: str,
    atol: float = 1e-6,
    rtol: float = 1e-4,
) -> None:
    if expected is None:
        assert actual is None, f"{label}: expected None, got {actual!r}"
        return
    assert actual is not None, f"{label}: expected {expected!r}, got None"
    assert math.isclose(actual, expected, rel_tol=rtol, abs_tol=atol), (
        f"{label}: expected {expected!r}, got {actual!r}"
    )


def test_nonlinear_regression_golden_against_r_nls() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    assert len(expected["cases"]) == 6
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
        assert result.x_column_index == case["x_column_index"]
        assert result.x_column_title == case["x_column_title"]
        assert len(result.y_results) == len(case["y_results"])
        for got, want in zip(result.y_results, case["y_results"], strict=True):
            assert got.column_index == want["column_index"]
            assert got.title == want["title"]
            assert got.n_pairs == want["n_pairs"]
            assert got.missing_pairs == want["missing_pairs"]
            assert got.non_numeric_pairs == want["non_numeric_pairs"]
            assert got.x_title == want["x_title"]
            fit = got.fit
            want_fit = want["fit"]
            assert fit.available is want_fit["available"]
            assert fit.equation == want_fit["equation"]
            assert fit.equation_label == want_fit["equation_label"]
            assert fit.formula == want_fit["formula"]
            assert fit.n == want_fit["n"]
            assert fit.parameter_count == want_fit["parameter_count"]
            assert fit.residual_degrees_of_freedom == want_fit["residual_degrees_of_freedom"]
            assert fit.initial_values == want_fit["initial_values"]
            assert len(fit.parameters) == len(want_fit["parameters"])
            for got_param, want_param in zip(fit.parameters, want_fit["parameters"], strict=True):
                assert got_param.name == want_param["name"]
                for field in (
                    "estimate",
                    "standard_error",
                    "ci_lower",
                    "ci_upper",
                ):
                    _assert_close(
                        getattr(got_param, field),
                        want_param[field],
                        label=f"{got_param.name}.{field}",
                        atol=1e-5,
                    )
                for field in ("t", "p_value"):
                    _assert_close(
                        getattr(got_param, field),
                        want_param[field],
                        label=f"{got_param.name}.{field}",
                        atol=2e-4,
                        rtol=1e-3,
                    )
            _assert_close(fit.r_squared, want_fit["r_squared"], label="r_squared")
            _assert_close(
                fit.adjusted_r_squared,
                want_fit["adjusted_r_squared"],
                label="adjusted_r_squared",
            )
            _assert_close(
                fit.residual_standard_error,
                want_fit["residual_standard_error"],
                label="residual_standard_error",
            )
            assert len(fit.residuals) == len(want_fit["residuals"])
            for actual, expected_value in zip(fit.residuals, want_fit["residuals"], strict=True):
                _assert_close(actual, expected_value, label="residual", atol=1e-5)
            assert len(fit.curve) == len(want_fit["curve"])
            for actual_point, want_point in zip(fit.curve, want_fit["curve"], strict=True):
                _assert_close(actual_point.x, want_point["x"], label="curve.x")
                _assert_close(actual_point.y, want_point["y"], label="curve.y")
            diag = got.diagnostics
            want_diag = want["diagnostics"]
            _assert_close(
                diag.shapiro_wilk_statistic,
                want_diag["shapiro_wilk_statistic"],
                label="shapiro_stat",
            )
            _assert_close(
                diag.shapiro_wilk_p_value,
                want_diag["shapiro_wilk_p_value"],
                label="shapiro_p",
            )
            assert diag.runs == want_diag["runs"]
            _assert_close(
                diag.expected_runs,
                want_diag["expected_runs"],
                label="expected_runs",
            )
            _assert_close(diag.runs_z, want_diag["runs_z"], label="runs_z")
            _assert_close(diag.runs_p_value, want_diag["runs_p_value"], label="runs_p")
            assert len(diag.residuals) == len(want_diag["residuals"])
            for actual, expected_value in zip(diag.residuals, want_diag["residuals"], strict=True):
                _assert_close(actual, expected_value, label="diagnostic_residual", atol=1e-5)
