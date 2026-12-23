import csv
import json
import math
from pathlib import Path

from app.stats.multiple_linear_regression import compute_multiple_linear_regression
from app.stats.multiple_linear_regression_models import (
    MultipleLinearRegressionColumn,
    MultipleLinearRegressionInput,
    MultipleLinearRegressionParams,
)

GOLDEN_DIR = Path(__file__).resolve().parents[1] / "golden" / "multiple_linear_regression"


def _load_input() -> list[list[str | None]]:
    with (GOLDEN_DIR / "input.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.reader(handle))
    return [[cell if cell != "" else None for cell in row] for row in rows[1:]]


def _assert_close(actual, expected, *, label: str, atol: float = 1e-9, rtol: float = 1e-7):
    if expected is None:
        assert actual is None, f"{label}: expected None, got {actual!r}"
        return
    assert actual is not None, f"{label}: expected {expected!r}, got None"
    assert math.isclose(actual, expected, rel_tol=rtol, abs_tol=atol), (
        f"{label}: expected {expected!r}, got {actual!r}"
    )


def test_multiple_linear_regression_golden() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    rows = _load_input()
    for case in expected["cases"]:
        params = MultipleLinearRegressionParams(**case["params"])
        data = MultipleLinearRegressionInput(
            table_id=1,
            table_name="golden",
            kind="xy",
            columns=[
                MultipleLinearRegressionColumn(title="X1", role="x"),
                MultipleLinearRegressionColumn(title="X2", role="x"),
                MultipleLinearRegressionColumn(title="Y1", role="y"),
                MultipleLinearRegressionColumn(title="Y2", role="y"),
            ],
            rows=rows,
        )
        result = compute_multiple_linear_regression(data, params)
        assert result.x_column_indices == case["x_column_indices"]
        assert result.x_column_titles == case["x_column_titles"]
        assert len(result.y_results) == len(case["y_results"])
        for got, want in zip(result.y_results, case["y_results"], strict=True):
            assert got.column_index == want["column_index"]
            assert got.title == want["title"]
            assert got.n_rows == want["n_rows"]
            assert got.missing_rows == want["missing_rows"]
            assert got.non_numeric_rows == want["non_numeric_rows"]
            reg = got.regression
            want_reg = want["regression"]
            assert reg.available is want_reg["available"]
            assert reg.n == want_reg["n"]
            assert reg.predictor_count == want_reg["predictor_count"]
            assert reg.residual_degrees_of_freedom == want_reg["residual_degrees_of_freedom"]
            _assert_close(reg.r_squared, want_reg["r_squared"], label="r2")
            _assert_close(
                reg.adjusted_r_squared,
                want_reg["adjusted_r_squared"],
                label="adj_r2",
            )
            _assert_close(
                reg.residual_standard_error,
                want_reg["residual_standard_error"],
                label="rse",
            )
            _assert_close(reg.f_statistic, want_reg["f_statistic"], label="f")
            _assert_close(reg.f_p_value, want_reg["f_p_value"], label="f_p")
            assert len(reg.coefficients) == len(want_reg["coefficients"])
            for got_coef, want_coef in zip(reg.coefficients, want_reg["coefficients"], strict=True):
                assert got_coef.term == want_coef["term"]
                for field in (
                    "estimate",
                    "standard_error",
                    "t",
                    "p_value",
                    "ci_lower",
                    "ci_upper",
                ):
                    _assert_close(
                        getattr(got_coef, field),
                        want_coef[field],
                        label=f"{got_coef.term}.{field}",
                    )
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
            _assert_close(
                diag.runs_p_value,
                want_diag["runs_p_value"],
                label="runs_p",
            )
            assert len(diag.residuals) == len(want_diag["residuals"])
            for actual, expected_value in zip(diag.residuals, want_diag["residuals"], strict=True):
                _assert_close(actual, expected_value, label="residual")
