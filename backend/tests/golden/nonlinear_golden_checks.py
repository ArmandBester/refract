from __future__ import annotations

import csv
import math
from pathlib import Path

from tests.golden.residual_plot_checks import (
    assert_order_trace,
    assert_qq_trace,
    assert_residual_plot_layout,
)


def load_rows(golden_dir: Path, name: str) -> list[list[str | None]]:
    with (golden_dir / name).open(newline="", encoding="utf-8") as handle:
        rows = list(csv.reader(handle))
    return [[cell if cell != "" else None for cell in row] for row in rows[1:]]


def assert_close(actual, expected, *, label: str, rtol: float, atol: float) -> None:
    if expected is None:
        assert actual is None, f"{label}: expected None, got {actual!r}"
        return
    assert actual is not None, f"{label}: expected {expected!r}, got None"
    assert math.isclose(actual, expected, rel_tol=rtol, abs_tol=atol), (
        f"{label}: expected {expected!r}, got {actual!r}"
    )


def assert_diagnostics(got, want, *, label: str) -> None:
    assert_close(
        got.shapiro_wilk_statistic,
        want["shapiro_wilk_statistic"],
        label=f"{label}.shapiro_stat",
        rtol=1e-4,
        atol=1e-5,
    )
    assert_close(
        got.shapiro_wilk_p_value,
        want["shapiro_wilk_p_value"],
        label=f"{label}.shapiro_p",
        rtol=1e-4,
        atol=1e-5,
    )
    assert got.runs == want["runs"], f"{label}: runs"
    assert_close(
        got.expected_runs,
        want["expected_runs"],
        label=f"{label}.expected_runs",
        rtol=1e-9,
        atol=1e-9,
    )
    for field in ("runs_z", "runs_p_value"):
        assert_close(
            getattr(got, field),
            want[field],
            label=f"{label}.{field}",
            rtol=2e-3,
            atol=5e-4,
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


def assert_band(got_band, want_band, *, label: str) -> None:
    assert len(got_band) == len(want_band)
    for got, want in zip(got_band, want_band, strict=True):
        assert_close(got.x, want["x"], label=f"{label}.x", rtol=1e-9, atol=1e-10)
        assert_close(got.lower, want["lower"], label=f"{label}.lower", rtol=2e-4, atol=2e-4)
        assert_close(got.upper, want["upper"], label=f"{label}.upper", rtol=2e-4, atol=2e-4)


def assert_residual_points(got_points, want_points, *, label: str) -> None:
    assert len(got_points) == len(want_points)
    for got, want in zip(got_points, want_points, strict=True):
        assert_close(got.x, want["x"], label=f"{label}.x", rtol=1e-9, atol=1e-10)
        assert_close(got.fitted, want["fitted"], label=f"{label}.fitted", rtol=1e-3, atol=2e-4)
        assert_close(
            got.residual, want["residual"], label=f"{label}.residual", rtol=1e-3, atol=2e-4
        )
        assert_close(
            got.standardized_residual,
            want["standardized_residual"],
            label=f"{label}.standardized",
            rtol=2e-3,
            atol=1e-3,
        )


def assert_graph_band(lower_trace: dict, upper_trace: dict, want, *, label: str, name: str) -> None:
    assert upper_trace["name"] == name
    assert upper_trace["fill"] == "tonexty"
    assert len(lower_trace["y"]) == len(want)
    for lower_value, upper_value, want_point in zip(
        lower_trace["y"], upper_trace["y"], want, strict=True
    ):
        assert_close(lower_value, want_point["lower"], label=f"{label}.lower", rtol=2e-4, atol=2e-4)
        assert_close(upper_value, want_point["upper"], label=f"{label}.upper", rtol=2e-4, atol=2e-4)


def assert_residual_plot(plot, x_title: str, panels) -> None:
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
            assert_close(by_x["x"][index], want_point["x"], label="res.x", rtol=1e-9, atol=1e-10)
            assert_close(
                by_x["y"][index],
                want_point["standardized_residual"],
                label="res.y",
                rtol=2e-3,
                atol=1e-3,
            )
            assert_close(
                by_fitted["x"][index],
                want_point["fitted"],
                label="res.fitted",
                rtol=1e-3,
                atol=2e-4,
            )
            assert_close(
                by_fitted["y"][index],
                want_point["standardized_residual"],
                label="res.y",
                rtol=2e-3,
                atol=1e-3,
            )
        assert_order_trace(by_order, want["residual_order"], atol=1e-3)
        assert_qq_trace(by_qq, want["normal_qq"], atol=1e-3)
    assert_residual_plot_layout(plot, x_title, len(panels))
