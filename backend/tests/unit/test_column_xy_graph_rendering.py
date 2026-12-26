from __future__ import annotations

import numpy as np
import pytest

from app.graphs.models import (
    ColumnGraphInput,
    ColumnGraphParams,
    ColumnGraphResult,
    GraphColumnSpec,
    GraphStyle,
    XyGraphInput,
    XyGraphParams,
    XyGraphResult,
    XyGraphStyle,
)
from app.graphs.xy import compute_xy_graph
from tests.unit.graph_analysis_support import build_column_graph
from tests.unit.rendered_layout import (
    assert_bottom_layout,
    assert_left_axis_labels,
    assert_top_layout,
    render_figure,
)

_RENDER_WIDTH = 900
_RENDER_HEIGHT = 700
_LARGE_FONT = 36.0


def _column_result(font_size: float = _LARGE_FONT) -> ColumnGraphResult:
    rows = [[str(10 + index), str(12 + index)] for index in range(12)]
    return build_column_graph(
        ColumnGraphInput(
            table_id=1,
            table_name="Column",
            kind="column",
            column_titles=["Control", "Treated"],
            rows=rows,
        ),
        ColumnGraphParams(
            graph_type="bar",
            show_labels=False,
            style=GraphStyle(
                title="Counts",
                font_size=font_size,
                x_axis_title="Groups",
                y_axis_title="Response",
            ),
        ),
    )


def _column_histogram_result() -> ColumnGraphResult:
    rows = [[str(10 + index), str(14 + index)] for index in range(12)]
    return build_column_graph(
        ColumnGraphInput(
            table_id=3,
            table_name="Column histogram",
            kind="column",
            column_titles=["Control", "Treated"],
            rows=rows,
        ),
        ColumnGraphParams(
            graph_type="histogram",
            frequency_bins=4,
            style=GraphStyle(
                title="Counts",
                font_size=_LARGE_FONT,
                x_axis_title="Value",
                y_axis_title="Count",
            ),
        ),
    )


def _xy_result() -> XyGraphResult:
    rows = [[str(index), str(index * 2 + 1), str(20 - index * 1.5)] for index in range(1, 9)]
    return compute_xy_graph(
        XyGraphInput(
            table_id=2,
            table_name="XY",
            kind="xy",
            columns=[
                GraphColumnSpec(title="Dose", role="x"),
                GraphColumnSpec(title="Series A", role="y"),
                GraphColumnSpec(title="Series B", role="y"),
            ],
            rows=rows,
        ),
        XyGraphParams(
            graph_type="scatter",
            style=XyGraphStyle(
                title="Response",
                font_size=_LARGE_FONT,
                x_axis_title="Dose",
                y_axis_title="Response",
            ),
        ),
    )


def _assert_top_band(
    result: ColumnGraphResult | XyGraphResult,
    image: np.ndarray,
    *,
    expected_runs: int,
    side_by_side_runs: tuple[int, ...] = (),
) -> None:
    top_margin_px = round(int(result.figure.layout["margin"]["t"]))
    assert_top_layout(
        image,
        expected_runs=expected_runs,
        top_margin_px=top_margin_px,
        side_by_side_runs=side_by_side_runs,
    )


def test_rendered_column_graph_large_font_layout_does_not_clip_or_overlap() -> None:
    result = _column_result()
    image = render_figure(result.figure, width=_RENDER_WIDTH, height=_RENDER_HEIGHT)
    _assert_top_band(result, image, expected_runs=1)
    assert_bottom_layout(image, expected_runs=2, check_legend_gaps=False)
    assert_left_axis_labels(image)


@pytest.mark.parametrize("font_size", [15.0, 16.0, 48.0])
def test_rendered_column_graph_bottom_margin_does_not_clip_at_font_sizes(font_size: float) -> None:
    result = _column_result(font_size)
    image = render_figure(result.figure, width=_RENDER_WIDTH, height=_RENDER_HEIGHT)
    assert_bottom_layout(image, expected_runs=2, check_legend_gaps=False)


def test_rendered_column_histogram_large_font_layout_does_not_clip_or_overlap() -> None:
    result = _column_histogram_result()
    image = render_figure(result.figure, width=_RENDER_WIDTH, height=_RENDER_HEIGHT)
    _assert_top_band(result, image, expected_runs=2, side_by_side_runs=(-1,))
    assert_bottom_layout(
        image,
        expected_runs=2,
        check_legend_gaps=False,
        require_inside_plot=False,
    )
    assert_left_axis_labels(image)


def test_rendered_xy_graph_large_font_layout_does_not_clip_or_overlap() -> None:
    result = _xy_result()
    image = render_figure(result.figure, width=_RENDER_WIDTH, height=_RENDER_HEIGHT)
    _assert_top_band(result, image, expected_runs=2, side_by_side_runs=(-1,))
    assert_bottom_layout(image, expected_runs=2, check_legend_gaps=False)
    assert_left_axis_labels(image)
