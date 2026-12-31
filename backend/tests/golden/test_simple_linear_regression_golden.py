from pathlib import Path

import pytest

from app.graphs.models import GraphColumnSpec, XyGraphInput, XyGraphParams
from app.graphs.residual_plots import build_simple_linear_residual_plot
from app.graphs.xy import compute_xy_graph
from app.stats.simple_linear_regression import compute_simple_linear_regression
from app.stats.simple_linear_regression_bands import compute_regression_bands
from app.stats.simple_linear_regression_models import SimpleLinearRegressionParams
from tests.golden.golden_checks import assert_close, assert_close_sequence, load_expected, load_rows
from tests.golden.residual_plot_checks import (
    assert_order_trace,
    assert_qq_trace,
    assert_residual_plot_layout,
)

GOLDEN_DIR = Path(__file__).resolve().parents[1] / "golden" / "simple_linear_regression"


def _assert_close(
    actual: float | None,
    expected: float | None,
    *,
    label: str,
    atol: float = 1e-9,
    rtol: float = 1e-7,
) -> None:
    assert_close(actual, expected, label=label, rtol=rtol, atol=atol)


def test_simple_linear_regression_golden() -> None:
    expected = load_expected(GOLDEN_DIR)
    rows = load_rows(GOLDEN_DIR)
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
            lof = got.lack_of_fit
            want_lof = want["lack_of_fit"]
            assert lof.available is want_lof["available"]
            assert lof.distinct_x == want_lof["distinct_x"]
            _assert_close(lof.pure_error_ss, want_lof["pure_error_ss"], label="lof_pe_ss")
            assert lof.pure_error_df == want_lof["pure_error_df"]
            _assert_close(
                lof.pure_error_mean_square,
                want_lof["pure_error_mean_square"],
                label="lof_pe_ms",
            )
            _assert_close(lof.lack_of_fit_ss, want_lof["lack_of_fit_ss"], label="lof_ss")
            assert lof.lack_of_fit_df == want_lof["lack_of_fit_df"]
            _assert_close(
                lof.lack_of_fit_mean_square,
                want_lof["lack_of_fit_mean_square"],
                label="lof_ms",
            )
            _assert_close(lof.f_statistic, want_lof["f_statistic"], label="lof_f")
            _assert_close(lof.p_value, want_lof["p_value"], label="lof_p")
            prediction = got.prediction
            assert prediction is not None
            want_prediction = want["prediction"]
            assert prediction.available is True
            _assert_close(prediction.x, want_prediction["x"], label="prediction_x")
            _assert_close(prediction.fitted, want_prediction["fitted"], label="prediction_fit")
            _assert_close(
                prediction.confidence_lower,
                want_prediction["confidence_lower"],
                label="prediction_ci_lo",
            )
            _assert_close(
                prediction.confidence_upper,
                want_prediction["confidence_upper"],
                label="prediction_ci_hi",
            )
            _assert_close(
                prediction.prediction_lower,
                want_prediction["prediction_lower"],
                label="prediction_pi_lo",
            )
            _assert_close(
                prediction.prediction_upper,
                want_prediction["prediction_upper"],
                label="prediction_pi_hi",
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
            influence = got.influence
            want_influence = want["influence"]
            assert influence.available is want_influence["available"]
            _assert_close(
                influence.standardized_residual_threshold,
                want_influence["standardized_residual_threshold"],
                label="standardized_residual_threshold",
            )
            _assert_close(
                influence.cooks_distance_threshold,
                want_influence["cooks_distance_threshold"],
                label="cooks_distance_threshold",
            )
            _assert_close(
                influence.leverage_threshold,
                want_influence["leverage_threshold"],
                label="leverage_threshold",
            )
            assert len(influence.points) == len(want_influence["points"])
            for point, want_point in zip(influence.points, want_influence["points"], strict=False):
                _assert_close(
                    point.standardized_residual,
                    want_point["standardized_residual"],
                    label="standardized_residual",
                )
                _assert_close(point.leverage, want_point["leverage"], label="leverage")
                _assert_close(
                    point.cooks_distance,
                    want_point["cooks_distance"],
                    label="cooks_distance",
                )
                assert (
                    point.standardized_residual_flagged
                    is want_point["standardized_residual_flagged"]
                ), "standardized_residual_flagged"
                assert point.cooks_distance_flagged is want_point["cooks_distance_flagged"], (
                    "cooks_distance_flagged"
                )
                assert point.leverage_flagged is want_point["leverage_flagged"], "leverage_flagged"
            want_residual_points = want["residual_points"]
            assert len(got.residual_points) == len(want_residual_points)
            for residual_point, want_residual in zip(
                got.residual_points, want_residual_points, strict=True
            ):
                _assert_close(residual_point.x, want_residual["x"], label="res.x")
                _assert_close(residual_point.fitted, want_residual["fitted"], label="res.fitted")
                _assert_close(
                    residual_point.residual, want_residual["residual"], label="res.residual"
                )
                _assert_close(
                    residual_point.standardized_residual,
                    want_residual["standardized_residual"],
                    label="res.standardized",
                )

        outlier_rows = [list(row) for row in rows]
        outlier_cell = outlier_rows[0][1]
        assert outlier_cell is not None
        outlier_rows[0][1] = str(float(outlier_cell) + 5.0)
        outlier_data = SimpleLinearRegressionInput(
            table_id=1,
            table_name="golden-outlier",
            kind="xy",
            columns=[
                SimpleLinearRegressionColumn(title="X", role="x"),
                SimpleLinearRegressionColumn(title="Y", role="y"),
            ],
            rows=outlier_rows,
        )
        outlier_influence = (
            compute_simple_linear_regression(outlier_data, params).y_results[0].influence
        )
        want_outlier = case["y_results"][0]["influence_outlier_example"]
        assert [
            point.standardized_residual_flagged for point in outlier_influence.points
        ] == want_outlier["standardized_residual_flagged"]
        assert [point.cooks_distance_flagged for point in outlier_influence.points] == want_outlier[
            "cooks_distance_flagged"
        ]
        assert [point.leverage_flagged for point in outlier_influence.points] == want_outlier[
            "leverage_flagged"
        ]


def test_simple_linear_regression_residual_plot_golden_against_r_lm() -> None:
    expected = load_expected(GOLDEN_DIR)
    case = expected["cases"][0]
    from app.stats.simple_linear_regression_models import (
        SimpleLinearRegressionColumn,
        SimpleLinearRegressionInput,
    )

    rows = load_rows(GOLDEN_DIR)
    result = compute_simple_linear_regression(
        SimpleLinearRegressionInput(
            table_id=1,
            table_name="golden",
            kind="xy",
            columns=[
                SimpleLinearRegressionColumn(title="X", role="x"),
                SimpleLinearRegressionColumn(title="Y", role="y"),
            ],
            rows=rows,
        ),
        SimpleLinearRegressionParams(**case["params"]),
    )
    plot = build_simple_linear_residual_plot(result)
    assert plot is not None
    assert plot.layout["title"]["text"] == "Residuals: simple linear regression"
    assert [annotation["text"] for annotation in plot.layout["annotations"]] == [
        "Y<br>residual vs X",
        "Y<br>residual vs fitted",
        "Y<br>residual vs order",
        "Y<br>normal Q-Q",
    ]
    assert len(plot.data) == 4
    by_x, by_fitted, by_order, by_qq = plot.data
    want_points = case["y_results"][0]["residual_points"]
    for trace in plot.data:
        assert trace["name"] == "Residuals"
        assert trace["mode"] == "markers"
        assert trace["marker"]["color"] == "#2f6f9f"
    assert len(by_x["x"]) == len(want_points)
    for index, want_point in enumerate(want_points):
        _assert_close(by_x["x"][index], want_point["x"], label="res.x")
        _assert_close(
            by_x["y"][index],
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
    assert_order_trace(by_order, case["y_results"][0]["residual_order"])
    assert_qq_trace(by_qq, case["y_results"][0]["normal_qq"])
    assert "Observation order" in by_order["hovertemplate"]
    assert "Theoretical normal quantile" in by_qq["hovertemplate"]
    assert_residual_plot_layout(plot, "X", 1)


def test_simple_linear_regression_bands_and_graph_golden() -> None:
    expected = load_expected(GOLDEN_DIR)
    case = expected["cases"][0]
    want = case["bands"]
    rows = load_rows(GOLDEN_DIR)
    pairs = [(float(row[0]), float(row[1])) for row in rows if row[0] and row[1]]
    bands = compute_regression_bands(pairs, want["confidence_level"], want["grid_size"])
    assert bands.available is True
    assert len(bands.points) == len(want["x"])
    assert_close_sequence(
        [point.x for point in bands.points],
        want["x"],
        label="bands.x",
        rtol=1e-9,
        atol=1e-12,
    )
    assert_close_sequence(
        [point.fitted for point in bands.points],
        want["fitted"],
        label="bands.fitted",
        rtol=1e-8,
        atol=1e-10,
    )
    assert_close_sequence(
        [point.confidence_lower for point in bands.points],
        want["confidence_lower"],
        label="bands.confidence_lower",
        rtol=1e-8,
        atol=1e-10,
    )
    assert_close_sequence(
        [point.confidence_upper for point in bands.points],
        want["confidence_upper"],
        label="bands.confidence_upper",
        rtol=1e-8,
        atol=1e-10,
    )
    assert_close_sequence(
        [point.prediction_lower for point in bands.points],
        want["prediction_lower"],
        label="bands.prediction_lower",
        rtol=1e-8,
        atol=1e-10,
    )
    assert_close_sequence(
        [point.prediction_upper for point in bands.points],
        want["prediction_upper"],
        label="bands.prediction_upper",
        rtol=1e-8,
        atol=1e-10,
    )

    result = compute_xy_graph(
        XyGraphInput(
            table_id=1,
            table_name="golden",
            kind="xy",
            columns=[
                GraphColumnSpec(title="X", role="x"),
                GraphColumnSpec(title="Y", role="y"),
            ],
            rows=rows,
        ),
        XyGraphParams(graph_type="regression", confidence_level=want["confidence_level"]),
    )
    assert result.series[0].available is True
    traces = result.figure.data
    assert_close_sequence(
        traces[0]["y"],
        want["prediction_lower"],
        label="trace.prediction_lower",
        rtol=1e-8,
        atol=1e-10,
    )
    assert_close_sequence(
        traces[1]["y"],
        want["prediction_upper"],
        label="trace.prediction_upper",
        rtol=1e-8,
        atol=1e-10,
    )
    assert traces[1]["name"] == "95% prediction band"
    assert_close_sequence(
        traces[2]["y"],
        want["confidence_lower"],
        label="trace.confidence_lower",
        rtol=1e-8,
        atol=1e-10,
    )
    assert_close_sequence(
        traces[3]["y"],
        want["confidence_upper"],
        label="trace.confidence_upper",
        rtol=1e-8,
        atol=1e-10,
    )
    assert traces[3]["name"] == "95% confidence band"
    assert traces[4]["name"] == "Fitted line"
    assert_close_sequence(traces[4]["x"], want["x"], label="trace.fitted.x", rtol=1e-9, atol=1e-12)
    assert_close_sequence(
        traces[4]["y"],
        want["fitted"],
        label="trace.fitted.y",
        rtol=1e-8,
        atol=1e-10,
    )
    assert traces[5]["name"] == "Y"
    assert_close_sequence(
        traces[5]["x"],
        [point[0] for point in pairs],
        label="trace.pairs.x",
        rtol=1e-12,
        atol=1e-12,
    )
    assert_close_sequence(
        traces[5]["y"],
        [point[1] for point in pairs],
        label="trace.pairs.y",
        rtol=1e-12,
        atol=1e-12,
    )
    want_influence = case["y_results"][0]["influence"]
    want_points = want_influence["points"]
    assert traces[6]["name"] == "Standardized residuals"
    assert_close_sequence(
        traces[6]["y"],
        [point["standardized_residual"] for point in want_points],
        label="trace.standardized_residuals",
        rtol=1e-8,
        atol=1e-10,
    )
    assert traces[7]["name"] == "Cook's distance"
    assert_close_sequence(
        traces[7]["y"],
        [point["cooks_distance"] for point in want_points],
        label="trace.cooks_distance",
        rtol=1e-8,
        atol=1e-10,
    )
    layout = result.figure.layout
    assert layout["yaxis2"]["title"]["text"] == "Standardized residual"
    assert layout["yaxis3"]["title"]["text"] == "Cook's distance"
    assert layout["xaxis3"]["title"]["text"] == "X"
    shapes = layout["shapes"]
    assert_close_sequence(
        sorted(shape["y0"] for shape in shapes if shape["yref"] == "y2"),
        [-2.0, 0.0, 2.0],
        label="shapes.y2",
        rtol=1e-6,
        atol=1e-12,
    )
    cooks_shapes = [shape for shape in shapes if shape["yref"] == "y3"]
    assert len(cooks_shapes) == 1
    assert_close(
        cooks_shapes[0]["y0"],
        want_influence["cooks_distance_threshold"],
        label="shapes.cooks_threshold",
        rtol=1e-9,
        atol=1e-12,
    )
    assert result.notes and "Influence diagnostics:" in result.notes[0]
    assert "No pairs are flagged" in result.notes[0]


GOLDEN_DIR_REFFIT = (
    Path(__file__).resolve().parents[1] / "golden" / "simple_linear_regression_refit"
)


def test_simple_linear_regression_refit_golden() -> None:
    rows = load_rows(GOLDEN_DIR_REFFIT)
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
    params = SimpleLinearRegressionParams(
        confidence_level=0.95,
        alpha=0.05,
        refit_omitting_flagged=True,
        refit_max_rounds=5,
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
