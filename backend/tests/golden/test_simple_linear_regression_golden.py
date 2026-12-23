import csv
import json
import math
from pathlib import Path

from app.stats.simple_linear_regression import compute_simple_linear_regression
from app.stats.simple_linear_regression_models import SimpleLinearRegressionParams

GOLDEN_DIR = Path(__file__).resolve().parents[1] / "golden" / "simple_linear_regression"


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


def test_simple_linear_regression_golden() -> None:
    expected = json.loads((GOLDEN_DIR / "expected.json").read_text(encoding="utf-8"))
    rows = _load_input()
    for case in expected["cases"]:
        params = SimpleLinearRegressionParams(**case["params"])
        from app.stats.simple_linear_regression_models import (
            SimpleLinearRegressionColumn,
            SimpleLinearRegressionInput,
        )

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
        result = compute_simple_linear_regression(data, params)
        assert result.x_column_index == case["x_column_index"]
        assert result.x_column_title == case["x_column_title"]
        for got, want in zip(result.y_results, case["y_results"], strict=False):
            assert got.column_index == want["column_index"]
            assert got.title == want["title"]
            assert got.n_pairs == want["n_pairs"]
            assert got.missing_pairs == want["missing_pairs"]
            assert got.non_numeric_pairs == want["non_numeric_pairs"]
            _assert_close(got.correlation.n, want["correlation"]["n"], label="n")
            _assert_close(
                got.correlation.pearson_r, want["correlation"]["pearson_r"], label="pearson_r"
            )
            _assert_close(
                got.correlation.pearson_p_value,
                want["correlation"]["pearson_p_value"],
                label="pearson_p",
            )
            _assert_close(
                got.correlation.pearson_ci_lower,
                want["correlation"]["pearson_ci_lower"],
                label="pearson_lo",
            )
            _assert_close(
                got.correlation.pearson_ci_upper,
                want["correlation"]["pearson_ci_upper"],
                label="pearson_hi",
            )
            _assert_close(
                got.correlation.spearman_rho,
                want["correlation"]["spearman_rho"],
                label="spearman_rho",
            )
            _assert_close(
                got.correlation.spearman_p_value,
                want["correlation"]["spearman_p_value"],
                label="spearman_p",
            )
            reg = got.regression
            _assert_close(reg.slope, want["regression"]["slope"], label="slope")
            _assert_close(reg.intercept, want["regression"]["intercept"], label="intercept")
            _assert_close(
                reg.slope_standard_error,
                want["regression"]["slope_standard_error"],
                label="slope_se",
            )
            _assert_close(
                reg.intercept_standard_error,
                want["regression"]["intercept_standard_error"],
                label="intercept_se",
            )
            _assert_close(reg.slope_t, want["regression"]["slope_t"], label="slope_t")
            _assert_close(reg.slope_p_value, want["regression"]["slope_p_value"], label="slope_p")
            _assert_close(reg.intercept_t, want["regression"]["intercept_t"], label="intercept_t")
            _assert_close(
                reg.intercept_p_value, want["regression"]["intercept_p_value"], label="intercept_p"
            )
            _assert_close(
                reg.slope_ci_lower, want["regression"]["slope_ci_lower"], label="slope_lo"
            )
            _assert_close(
                reg.slope_ci_upper, want["regression"]["slope_ci_upper"], label="slope_hi"
            )
            _assert_close(
                reg.intercept_ci_lower,
                want["regression"]["intercept_ci_lower"],
                label="intercept_lo",
            )
            _assert_close(
                reg.intercept_ci_upper,
                want["regression"]["intercept_ci_upper"],
                label="intercept_hi",
            )
            _assert_close(reg.r_squared, want["regression"]["r_squared"], label="r2")
            _assert_close(
                reg.adjusted_r_squared, want["regression"]["adjusted_r_squared"], label="adj_r2"
            )
            _assert_close(
                reg.residual_standard_error,
                want["regression"]["residual_standard_error"],
                label="rse",
            )
            _assert_close(reg.f_statistic, want["regression"]["f_statistic"], label="f")
            _assert_close(reg.f_p_value, want["regression"]["f_p_value"], label="f_p")
            assert (
                reg.residual_degrees_of_freedom == want["regression"]["residual_degrees_of_freedom"]
            )
            diag = got.diagnostics
            _assert_close(
                diag.shapiro_wilk_statistic,
                want["diagnostics"]["shapiro_wilk_statistic"],
                label="shapiro_stat",
            )
            _assert_close(
                diag.shapiro_wilk_p_value,
                want["diagnostics"]["shapiro_wilk_p_value"],
                label="shapiro_p",
            )
            assert diag.runs == want["diagnostics"]["runs"]
            _assert_close(
                diag.expected_runs,
                want["diagnostics"]["expected_runs"],
                label="expected_runs",
            )
            _assert_close(diag.runs_z, want["diagnostics"]["runs_z"], label="runs_z")
            _assert_close(
                diag.runs_p_value,
                want["diagnostics"]["runs_p_value"],
                label="runs_p",
            )
            assert len(diag.residuals) == len(want["diagnostics"]["residuals"])
            for a, e in zip(diag.residuals, want["diagnostics"]["residuals"], strict=False):
                _assert_close(a, e, label="residual")
