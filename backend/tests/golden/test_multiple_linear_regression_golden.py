from pathlib import Path

import pytest

from app.graphs.residual_plots import build_multiple_linear_residual_plot
from app.stats.multiple_linear_regression import compute_multiple_linear_regression
from app.stats.multiple_linear_regression_models import (
    MultipleLinearRegressionColumn,
    MultipleLinearRegressionInput,
    MultipleLinearRegressionParams,
)
from tests.golden.golden_checks import assert_close, load_expected, load_rows
from tests.golden.residual_plot_checks import (
    assert_order_trace,
    assert_qq_trace,
    assert_residual_plot_layout,
)

GOLDEN_DIR = Path(__file__).resolve().parents[1] / "golden" / "multiple_linear_regression"


def _assert_close(
    actual: float | None,
    expected: float | None,
    *,
    label: str,
    atol: float = 1e-9,
    rtol: float = 1e-7,
) -> None:
    assert_close(actual, expected, label=label, rtol=rtol, atol=atol)


def test_multiple_linear_regression_golden() -> None:
    expected = load_expected(GOLDEN_DIR)
    rows = load_rows(GOLDEN_DIR)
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
        for y_index, (got, want) in enumerate(
            zip(result.y_results, case["y_results"], strict=True)
        ):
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
            assert reg.vif_threshold == want_reg["vif_threshold"]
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
                    "vif",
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
            assert len(got.residual_points) == len(want["residual_points"])
            for got_point, want_point in zip(
                got.residual_points, want["residual_points"], strict=True
            ):
                _assert_close(got_point.fitted, want_point["fitted"], label="point.fitted")
                _assert_close(got_point.leverage, want_point["leverage"], label="point.leverage")
                _assert_close(got_point.residual, want_point["residual"], label="point.residual")
                _assert_close(
                    got_point.standardized_residual,
                    want_point["standardized_residual"],
                    label="point.standardized_residual",
                )
                _assert_close(
                    got_point.cooks_distance,
                    want_point["cooks_distance"],
                    label="point.cooks_distance",
                )
                assert (
                    got_point.standardized_residual_flagged
                    is want_point["standardized_residual_flagged"]
                )
                assert got_point.cooks_distance_flagged is want_point["cooks_distance_flagged"]
                assert got_point.leverage_flagged is want_point["leverage_flagged"]
            assert got.influence.available is True
            _assert_close(
                got.influence.standardized_residual_threshold,
                want["influence"]["standardized_residual_threshold"],
                label="influence.std_threshold",
            )
            _assert_close(
                got.influence.cooks_distance_threshold,
                want["influence"]["cooks_distance_threshold"],
                label="influence.cooks_threshold",
            )
            _assert_close(
                got.influence.leverage_threshold,
                want["influence"]["leverage_threshold"],
                label="influence.leverage_threshold",
            )
            assert got.influence.note is not None

            outlier_rows = [list(row) for row in rows]
            outlier_column = want["column_index"]
            outlier_rows[0][outlier_column] = str(float(rows[0][outlier_column]) + 5.0)
            outlier_result = compute_multiple_linear_regression(
                data.model_copy(update={"rows": outlier_rows}), params
            )
            outlier_yr = outlier_result.y_results[y_index]
            want_outlier = want["influence_outlier_example"]
            assert [
                point.standardized_residual_flagged for point in outlier_yr.residual_points
            ] == want_outlier["standardized_residual_flagged"]
            assert [
                point.cooks_distance_flagged for point in outlier_yr.residual_points
            ] == want_outlier["cooks_distance_flagged"]
            assert [
                point.leverage_flagged for point in outlier_yr.residual_points
            ] == want_outlier["leverage_flagged"]
        checks = {check.name: check for check in result.checks}
        y1_check = checks["Y1: predictor collinearity"]
        assert y1_check.status == "warning"
        assert "exceeds 5" in y1_check.detail


def test_multiple_linear_regression_residual_plot_golden_against_r_lm() -> None:
    expected = load_expected(GOLDEN_DIR)
    case = expected["cases"][0]
    rows = load_rows(GOLDEN_DIR)
    result = compute_multiple_linear_regression(
        MultipleLinearRegressionInput(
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
        ),
        MultipleLinearRegressionParams(**case["params"]),
    )
    plot = build_multiple_linear_residual_plot(result)
    assert plot is not None
    assert plot.layout["title"]["text"] == "Residuals: multiple linear regression"
    annotations = [annotation["text"] for annotation in plot.layout["annotations"]]
    assert annotations[:4] == [
        "Y1<br>residual vs leverage",
        "Y1<br>residual vs fitted",
        "Y1<br>residual vs order",
        "Y1<br>normal Q-Q",
    ]
    assert annotations[4:] == [
        "Y2<br>residual vs leverage",
        "Y2<br>residual vs fitted",
        "Y2<br>residual vs order",
        "Y2<br>normal Q-Q",
    ]
    assert len(plot.data) == 8
    for panel_index, want_y in enumerate(case["y_results"]):
        by_leverage, by_fitted, by_order, by_qq = plot.data[panel_index * 4 : panel_index * 4 + 4]
        want_points = want_y["residual_points"]
        for trace in (by_leverage, by_fitted, by_order, by_qq):
            assert trace["name"] == "Residuals"
            assert trace["mode"] == "markers"
            assert trace["marker"]["color"] == "#2f6f9f"
        assert len(by_leverage["x"]) == len(want_points)
        for index, want_point in enumerate(want_points):
            _assert_close(
                by_leverage["x"][index],
                want_point["leverage"],
                label="res.leverage",
            )
            _assert_close(
                by_leverage["y"][index],
                want_point["standardized_residual"],
                label="res.y",
                atol=1e-3,
            )
            _assert_close(by_fitted["x"][index], want_point["fitted"], label="res.fitted")
            _assert_close(
                by_fitted["y"][index],
                want_point["standardized_residual"],
                label="res.y",
                atol=1e-3,
            )
        assert_order_trace(by_order, want_y["residual_order"])
        assert_qq_trace(by_qq, want_y["normal_qq"])
        assert "Leverage: %{x}" in by_leverage["hovertemplate"]
        assert "Observation order" in by_order["hovertemplate"]
        assert "Theoretical normal quantile" in by_qq["hovertemplate"]
    assert_residual_plot_layout(plot, "Leverage", 2)


GOLDEN_DIR_REFFIT = (
    Path(__file__).resolve().parents[1] / "golden" / "multiple_linear_regression_refit"
)


def test_multiple_linear_regression_refit_golden() -> None:
    rows = load_rows(GOLDEN_DIR_REFFIT)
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
            refit_omitting_flagged=True,
            refit_max_rounds=5,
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
