from __future__ import annotations

import numpy as np

from app.graphs.contingency import compute_contingency_graph
from app.graphs.contingency_models import (
    ContingencyGraphParams,
    ContingencyGraphResult,
    ContingencyGraphStyle,
)
from app.graphs.export import LOGICAL_DPI, render_graph_export
from app.graphs.models import GraphExportParams
from app.stats.contingency_models import ContingencyColumn, ContingencyInput
from tests.unit.rendered_layout import assert_bottom_layout as _assert_bottom_layout
from tests.unit.rendered_layout import assert_left_axis_labels as _assert_left_axis_labels
from tests.unit.rendered_layout import (
    assert_top_layout,
    render_figure,
)
from tests.unit.rendered_layout import axis_geometry as _axis_geometry
from tests.unit.rendered_layout import column_blocks as _column_blocks
from tests.unit.rendered_layout import dark_text_runs as _dark_text_runs
from tests.unit.rendered_layout import decode_png as _decode_png
from tests.unit.rendered_layout import neutral_mask as _neutral_mask
from tests.unit.rendered_layout import row_runs as _row_runs
from tests.unit.rendered_layout import scaled_px as _scaled_px

_RENDER_WIDTH = 900
_RENDER_HEIGHT = 800
_TALL_RENDER_HEIGHT = 1000
_EXPORT_WIDTH_INCHES = 10.0
_EXPORT_HEIGHT_INCHES = 9.0
_EXPORT_DPI = 144


def _input() -> ContingencyInput:
    columns = [
        ContingencyColumn(title="Row", role="label"),
        ContingencyColumn(title="Disease", role="value"),
        ContingencyColumn(title="No disease", role="value"),
    ]
    return ContingencyInput(
        table_id=79,
        table_name="Counts",
        kind="contingency",
        columns=columns,
        rows=[["Exposed", "20", "10"], ["Unexposed", "8", "22"]],
    )


def _long_row_label_input() -> ContingencyInput:
    columns = [
        ContingencyColumn(title="Row", role="label"),
        ContingencyColumn(title="Disease", role="value"),
        ContingencyColumn(title="No disease", role="value"),
    ]
    return ContingencyInput(
        table_id=79,
        table_name="Counts",
        kind="contingency",
        columns=columns,
        rows=[
            ["A very long treatment row label that wraps", "20", "10"],
            ["Unexposed", "8", "22"],
        ],
    )


def _wide_legend_input() -> ContingencyInput:
    columns = [ContingencyColumn(title="Row", role="label")]
    columns.extend(
        ContingencyColumn(title=f"Very long count column title {index}", role="value")
        for index in range(1, 9)
    )
    return ContingencyInput(
        table_id=79,
        table_name="Counts",
        kind="contingency",
        columns=columns,
        rows=[["Exposed", *["20"] * 8], ["Unexposed", *["8"] * 8]],
    )


def _render_image(result: ContingencyGraphResult, *, height: int) -> np.ndarray:
    return render_figure(
        result.figure,
        width=_RENDER_WIDTH,
        height=height,
        scale=1.0,
    )


def _assert_top_layout(
    result: ContingencyGraphResult,
    image: np.ndarray,
    *,
    pixel_scale: float = 1.0,
) -> int:
    layout = result.figure.layout
    title_lines = int(layout["title"]["text"].count("<br>")) + 1
    annotation_lines = sum(
        int(annotation["text"].count("<br>")) + 1 for annotation in layout["annotations"]
    )
    assert title_lines == 4
    assert annotation_lines == 4
    top_margin_px = round(int(layout["margin"]["t"]) * pixel_scale)
    assert_top_layout(
        image,
        expected_runs=title_lines + annotation_lines,
        top_margin_px=top_margin_px,
        pixel_scale=pixel_scale,
    )
    return top_margin_px


def _assert_y_axis_and_bar_labels(
    image: np.ndarray,
    *,
    top_margin_px: int,
    pixel_scale: float = 1.0,
) -> None:
    edge = _scaled_px(4, pixel_scale)
    letter_gap = _scaled_px(8, pixel_scale)
    axis_band = _scaled_px(3, pixel_scale)
    axis_row, plot_left, plot_right = _axis_geometry(image)
    neutral_text = _neutral_mask(image, max_brightness=128)
    _assert_left_axis_labels(image, pixel_scale=pixel_scale)

    plot_mask = neutral_text.copy()
    plot_mask[:top_margin_px, :] = False
    plot_mask[axis_row - axis_band :, :] = False
    plot_mask[:, :plot_left] = False
    plot_mask[:, plot_right + 1 :] = False
    label_runs = _row_runs(plot_mask)
    assert len(label_runs) == 2
    assert label_runs[0][0] >= top_margin_px + edge
    assert label_runs[-1][1] <= axis_row - edge
    label_columns = np.flatnonzero(plot_mask.any(axis=0))
    assert int(label_columns.min()) >= plot_left + edge
    assert int(label_columns.max()) <= plot_right - edge
    total_labels = 0
    for y0, y1 in label_runs:
        columns = np.flatnonzero(plot_mask[y0 : y1 + 1].any(axis=0))
        total_labels += len(_column_blocks(columns, max_gap=letter_gap))
    assert total_labels == 4


def test_dark_text_runs_treat_transparent_rgba_as_background() -> None:
    image = np.zeros((1, 2, 4), dtype=np.uint8)
    image[0, 1] = [0, 0, 0, 255]

    runs, mask = _dark_text_runs(image, top=1)

    assert runs == [(0, 0)]
    assert not mask[0, 0]
    assert mask[0, 1]


def _large_font_result() -> ContingencyGraphResult:
    title = "A very long contingency figure title that stretches across the top of the graph"
    return compute_contingency_graph(
        _input(),
        ContingencyGraphParams(
            show_chi_square=True,
            show_fisher_exact=True,
            style=ContingencyGraphStyle(title=title, font_size=36),
        ),
    )


def test_rendered_large_font_layout_does_not_clip_or_overlap() -> None:
    result = _large_font_result()
    image = _render_image(result, height=_RENDER_HEIGHT)
    top_margin_px = _assert_top_layout(result, image)
    _assert_bottom_layout(image, expected_runs=3)
    _assert_y_axis_and_bar_labels(image, top_margin_px=top_margin_px)


def test_rendered_wide_multi_row_legend_does_not_clip_or_overlap() -> None:
    result = compute_contingency_graph(
        _wide_legend_input(),
        ContingencyGraphParams(style=ContingencyGraphStyle(font_size=36)),
    )
    image = _render_image(result, height=_TALL_RENDER_HEIGHT)
    # Row labels, x-axis title, and one row for each of the 8 long legend labels.
    _assert_bottom_layout(image, expected_runs=10, check_legend_gaps=False)


def test_rendered_export_png_layout_does_not_clip_or_overlap() -> None:
    result = _large_font_result()
    export_params = GraphExportParams(
        format="png",
        width_inches=_EXPORT_WIDTH_INCHES,
        height_inches=_EXPORT_HEIGHT_INCHES,
        dpi=_EXPORT_DPI,
    )
    rendered = render_graph_export(result.figure, export_params, filename_stem="Contingency")
    assert rendered.media_type == "image/png"
    assert rendered.filename == "Contingency.png"
    assert rendered.params == export_params
    image = _decode_png(rendered.content)
    assert image.shape[:2] == (
        round(_EXPORT_HEIGHT_INCHES * _EXPORT_DPI),
        round(_EXPORT_WIDTH_INCHES * _EXPORT_DPI),
    )
    pixel_scale = _EXPORT_DPI / LOGICAL_DPI
    top_margin_px = _assert_top_layout(result, image, pixel_scale=pixel_scale)
    _assert_bottom_layout(image, expected_runs=3, pixel_scale=pixel_scale)
    _assert_y_axis_and_bar_labels(
        image,
        top_margin_px=top_margin_px,
        pixel_scale=pixel_scale,
    )


def test_rendered_long_wrapped_row_label_does_not_touch_or_clip() -> None:
    result = compute_contingency_graph(
        _long_row_label_input(),
        ContingencyGraphParams(style=ContingencyGraphStyle(font_size=36)),
    )
    ticktext = result.figure.layout["xaxis"]["ticktext"]
    assert ticktext == ["A very long<br>treatment row label<br>that wraps", "Unexposed"]
    image = _render_image(result, height=_TALL_RENDER_HEIGHT)
    # 3 wrapped row-label lines, x-axis title, and one legend row.
    _assert_bottom_layout(image, expected_runs=5)
