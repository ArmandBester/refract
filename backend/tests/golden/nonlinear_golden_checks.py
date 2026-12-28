from __future__ import annotations

import csv
import math
from pathlib import Path
from typing import Any

from tests.golden.residual_plot_checks import (
    assert_order_trace,
    assert_qq_trace,
    assert_residual_plot_layout,
)


def load_rows(golden_dir: Path, name: str) -> list[list[str | None]]:
    with (golden_dir / name).open(newline="", encoding="utf-8") as handle:
        rows = list(csv.reader(handle))
    return [[cell if cell != "" else None for cell in row] for row in rows[1:]]


def assert_close(
    actual: float | None,
    expected: float | None,
    *,
    label: str,
    rtol: float = 1e-4,
    atol: float = 1e-6,
) -> None:
    if expected is None:
        assert actual is None, f"{label}: expected None, got {actual!r}"
        return
    assert actual is not None, f"{label}: expected {expected!r}, got None"
    assert math.isclose(actual, expected, rel_tol=rtol, abs_tol=atol), (
        f"{label}: expected {expected!r}, got {actual!r}"
    )


def assert_diagnostics(
    got: Any,
    want: Any,
    *,
    label: str,
    shapiro_atol: float = 1e-5,
    expected_runs_rtol: float = 1e-9,
    expected_runs_atol: float = 1e-9,
    runs_rtol: float = 2e-3,
    runs_atol: float = 5e-4,
) -> None:
    assert_close(
        got.shapiro_wilk_statistic,
        want["shapiro_wilk_statistic"],
        label=f"{label}.shapiro_stat",
        rtol=1e-4,
        atol=shapiro_atol,
    )
    assert_close(
        got.shapiro_wilk_p_value,
        want["shapiro_wilk_p_value"],
        label=f"{label}.shapiro_p",
        rtol=1e-4,
        atol=shapiro_atol,
    )
    assert got.runs == want["runs"], f"{label}: runs"
    assert_close(
        got.expected_runs,
        want["expected_runs"],
        label=f"{label}.expected_runs",
        rtol=expected_runs_rtol,
        atol=expected_runs_atol,
    )
    for field in ("runs_z", "runs_p_value"):
        assert_close(
            getattr(got, field),
            want[field],
            label=f"{label}.{field}",
            rtol=runs_rtol,
            atol=runs_atol,
        )
    assert len(got.residuals) == len(want["residuals"])
    for value, want_value in zip(got.residuals, want["residuals"], strict=True):
        assert_close(
            value,
            want_value,
            label=f"{label}.residual",
            rtol=1e-4,
            atol=1e-5,
        )


def assert_band(
    got_band: Any,
    want_band: Any,
    *,
    label: str,
    x_rtol: float = 1e-9,
    x_atol: float = 1e-10,
) -> None:
    assert len(got_band) == len(want_band)
    for got, want in zip(got_band, want_band, strict=True):
        assert_close(got.x, want["x"], label=f"{label}.x", rtol=x_rtol, atol=x_atol)
        assert_close(got.lower, want["lower"], label=f"{label}.lower", rtol=2e-4, atol=2e-4)
        assert_close(got.upper, want["upper"], label=f"{label}.upper", rtol=2e-4, atol=2e-4)


def assert_residual_points(
    got_points: Any,
    want_points: Any,
    *,
    label: str,
    x_rtol: float = 1e-9,
    x_atol: float = 1e-10,
    fitted_rtol: float = 1e-3,
    fitted_atol: float = 2e-4,
    residual_rtol: float = 1e-3,
    residual_atol: float = 2e-4,
    standardized_rtol: float = 2e-3,
    standardized_atol: float = 1e-3,
) -> None:
    assert len(got_points) == len(want_points)
    for got, want in zip(got_points, want_points, strict=True):
        assert_close(got.x, want["x"], label=f"{label}.x", rtol=x_rtol, atol=x_atol)
        assert_close(
            got.fitted,
            want["fitted"],
            label=f"{label}.fitted",
            rtol=fitted_rtol,
            atol=fitted_atol,
        )
        assert_close(
            got.residual,
            want["residual"],
            label=f"{label}.residual",
            rtol=residual_rtol,
            atol=residual_atol,
        )
        assert_close(
            got.standardized_residual,
            want["standardized_residual"],
            label=f"{label}.standardized",
            rtol=standardized_rtol,
            atol=standardized_atol,
        )


def assert_graph_band(
    lower_trace: dict[str, Any], upper_trace: dict[str, Any], want: Any, *, label: str, name: str
) -> None:
    assert upper_trace["name"] == name
    assert upper_trace["fill"] == "tonexty"
    assert len(lower_trace["y"]) == len(want)
    for lower_value, upper_value, want_point in zip(
        lower_trace["y"], upper_trace["y"], want, strict=True
    ):
        assert_close(lower_value, want_point["lower"], label=f"{label}.lower", rtol=2e-4, atol=2e-4)
        assert_close(upper_value, want_point["upper"], label=f"{label}.upper", rtol=2e-4, atol=2e-4)


def assert_residual_plot(
    plot: Any,
    x_title: str,
    panels: Any,
    *,
    x_rtol: float = 1e-9,
    x_atol: float = 1e-10,
    y_rtol: float = 2e-3,
    y_atol: float = 1e-3,
    fitted_rtol: float = 1e-3,
    fitted_atol: float = 2e-4,
) -> None:
    assert plot.layout["showlegend"] is True
    assert plot.layout["template"] == {}
    assert len(plot.data) == 4 * len(panels)
    assert len(plot.layout["annotations"]) == 4 * len(panels)
    for panel_index, want in enumerate(panels):
        want_points = want["residual_points"]
        by_x, by_fitted, by_order, by_qq = plot.data[panel_index * 4 : panel_index * 4 + 4]
        for trace in (by_x, by_fitted, by_order, by_qq):
            assert trace["name"] == "Residuals"
            assert trace["mode"] == "markers"
            assert trace["marker"]["color"] == "#2f6f9f"
        assert len(by_x["x"]) == len(want_points)
        for index, want_point in enumerate(want_points):
            assert_close(
                by_x["x"][index],
                want_point["x"],
                label="res.x",
                rtol=x_rtol,
                atol=x_atol,
            )
            assert_close(
                by_x["y"][index],
                want_point["standardized_residual"],
                label="res.y",
                rtol=y_rtol,
                atol=y_atol,
            )
            assert_close(
                by_fitted["x"][index],
                want_point["fitted"],
                label="res.fitted",
                rtol=fitted_rtol,
                atol=fitted_atol,
            )
            assert_close(
                by_fitted["y"][index],
                want_point["standardized_residual"],
                label="res.y",
                rtol=y_rtol,
                atol=y_atol,
            )
        assert_order_trace(by_order, want["residual_order"], atol=1e-3)
        assert_qq_trace(by_qq, want["normal_qq"], atol=1e-3)
    assert_residual_plot_layout(plot, x_title, len(panels))


def assert_rout(
    got: Any,
    want: Any,
    *,
    q_rtol: float = 1e-4,
    q_atol: float = 1e-6,
    rsdr_rtol: float = 1e-3,
    rsdr_atol: float = 2e-4,
    robust_rtol: float = 1e-3,
    robust_atol: float = 2e-4,
    x_rtol: float = 1e-4,
    x_atol: float = 1e-6,
    y_rtol: float = 1e-4,
    y_atol: float = 1e-6,
    robust_residual_rtol: float = 1e-3,
    robust_residual_atol: float = 2e-4,
    t_rtol: float = 2e-3,
    t_atol: float = 5e-4,
) -> None:
    if want is None:
        assert got is None
        return
    assert got is not None
    assert_close(got.q, want["q"], label="rout.q", rtol=q_rtol, atol=q_atol)
    assert got.df == want["df"]
    assert_close(got.rsdr, want["rsdr"], label="rout.rsdr", rtol=rsdr_rtol, atol=rsdr_atol)
    assert got.tested_count == want["tested_count"]
    assert got.outlier_count == want["outlier_count"]
    assert got.kept_n == want["kept_n"]
    assert len(got.robust_parameters) == len(want["robust_parameters"])
    for got_param, want_param in zip(got.robust_parameters, want["robust_parameters"], strict=True):
        assert got_param.name == want_param["name"]
        assert_close(
            got_param.estimate,
            want_param["estimate"],
            label=f"rout.{got_param.name}",
            rtol=robust_rtol,
            atol=robust_atol,
        )
    assert len(got.points) == len(want["points"])
    for got_point, want_point in zip(got.points, want["points"], strict=True):
        assert got_point.row_index == want_point["row_index"]
        assert_close(got_point.x, want_point["x"], label="rout.x", rtol=x_rtol, atol=x_atol)
        assert_close(got_point.y, want_point["y"], label="rout.y", rtol=y_rtol, atol=y_atol)
        assert_close(
            got_point.robust_residual,
            want_point["robust_residual"],
            label="rout.robust_residual",
            rtol=robust_residual_rtol,
            atol=robust_residual_atol,
        )
        assert got_point.tested is want_point["tested"]
        assert got_point.is_outlier is want_point["is_outlier"]
        for field in ("t_ratio", "p_value", "threshold"):
            assert_close(
                getattr(got_point, field),
                want_point[field],
                label=f"rout.{field}",
                rtol=t_rtol,
                atol=t_atol,
            )


def assert_parameters(
    got_parameters: Any,
    want_parameters: Any,
    *,
    profile: bool = False,
    label_prefix: str | None = None,
    estimate_rtol: float = 1e-4,
    estimate_atol: float = 1e-5,
    standard_error_rtol: float = 1e-4,
    standard_error_atol: float = 1e-5,
    ci_rtol: float | None = None,
    ci_atol: float | None = None,
    t_rtol: float = 1e-3,
    t_atol: float = 2e-4,
) -> None:
    assert len(got_parameters) == len(want_parameters)
    if ci_rtol is None:
        ci_rtol = 1e-3 if profile else 1e-4
    if ci_atol is None:
        ci_atol = 1e-4 if profile else 1e-5
    for got_param, want_param in zip(got_parameters, want_parameters, strict=True):
        base = got_param.name if label_prefix is None else f"{label_prefix}.{got_param.name}"
        assert got_param.name == want_param["name"]
        assert got_param.fixed is want_param["fixed"]
        assert_close(
            got_param.estimate,
            want_param["estimate"],
            label=f"{base}.estimate",
            rtol=estimate_rtol,
            atol=estimate_atol,
        )
        assert_close(
            got_param.standard_error,
            want_param["standard_error"],
            label=f"{base}.standard_error",
            rtol=standard_error_rtol,
            atol=standard_error_atol,
        )
        for field in ("ci_lower", "ci_upper"):
            assert_close(
                getattr(got_param, field),
                want_param[field],
                label=f"{base}.{field}",
                rtol=ci_rtol,
                atol=ci_atol,
            )
        for field in ("t", "p_value"):
            assert_close(
                getattr(got_param, field),
                want_param[field],
                label=f"{base}.{field}",
                rtol=t_rtol,
                atol=t_atol,
            )


def assert_curve(
    got_curve: Any,
    want_curve: Any,
    *,
    label_prefix: str = "curve",
    x_rtol: float = 1e-4,
    x_atol: float = 1e-6,
    y_rtol: float = 1e-4,
    y_atol: float = 1e-6,
) -> None:
    assert len(got_curve) == len(want_curve)
    for got_point, want_point in zip(got_curve, want_curve, strict=True):
        assert_close(
            got_point.x,
            want_point["x"],
            label=f"{label_prefix}.x",
            rtol=x_rtol,
            atol=x_atol,
        )
        assert_close(
            got_point.y,
            want_point["y"],
            label=f"{label_prefix}.y",
            rtol=y_rtol,
            atol=y_atol,
        )


def assert_trace_points(
    trace: Any,
    want_points: Any,
    *,
    label_prefix: str = "trace",
    x_rtol: float = 1e-4,
    x_atol: float = 1e-6,
    y_rtol: float = 1e-4,
    y_atol: float = 1e-6,
) -> None:
    assert len(trace["x"]) == len(want_points)
    for index, want_point in enumerate(want_points):
        assert_close(
            trace["x"][index],
            want_point["x"],
            label=f"{label_prefix}.x[{index}]",
            rtol=x_rtol,
            atol=x_atol,
        )
        assert_close(
            trace["y"][index],
            want_point["y"],
            label=f"{label_prefix}.y[{index}]",
            rtol=y_rtol,
            atol=y_atol,
        )


def assert_interpolations(
    got_points: Any,
    want_points: Any,
    *,
    label_prefix: str = "interpolation",
    target_y_rtol: float = 1e-4,
    target_y_atol: float = 1e-6,
    x_rtol: float = 1e-5,
    x_atol: float = 1e-6,
    ci_rtol: float = 2e-4,
    ci_atol: float = 2e-4,
) -> None:
    assert len(got_points) == len(want_points)
    for got_point, want_point in zip(got_points, want_points, strict=True):
        assert_close(
            got_point.target_y,
            want_point["target_y"],
            label=f"{label_prefix}.target_y",
            rtol=target_y_rtol,
            atol=target_y_atol,
        )
        assert_close(
            got_point.x,
            want_point["x"],
            label=f"{label_prefix}.x",
            rtol=x_rtol,
            atol=x_atol,
        )
        for field in ("ci_lower", "ci_upper"):
            assert_close(
                getattr(got_point, field),
                want_point[field],
                label=f"{label_prefix}.{field}",
                rtol=ci_rtol,
                atol=ci_atol,
            )
