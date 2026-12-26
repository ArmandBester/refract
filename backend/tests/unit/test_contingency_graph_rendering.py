from __future__ import annotations

import zlib

import numpy as np
import plotly.graph_objects as go
import plotly.io as pio

from app.graphs.contingency import compute_contingency_graph
from app.graphs.contingency_models import (
    ContingencyGraphParams,
    ContingencyGraphResult,
    ContingencyGraphStyle,
)
from app.graphs.export import LOGICAL_DPI, render_graph_export
from app.graphs.models import GraphExportParams
from app.stats.contingency_models import ContingencyColumn, ContingencyInput

_RENDER_WIDTH = 900
_RENDER_HEIGHT = 800
_TALL_RENDER_HEIGHT = 1000
_MIN_SIDE_BY_SIDE_GAP_PX = 24
_EXPORT_WIDTH_INCHES = 10.0
_EXPORT_HEIGHT_INCHES = 9.0
_EXPORT_DPI = 144


def _scaled_px(value: float, pixel_scale: float) -> int:
    return max(1, round(value * pixel_scale))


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


def _decode_png(png: bytes) -> np.ndarray:
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    position = 8
    compressed = bytearray()
    width = height = color_type = 0
    while position < len(png):
        length = int.from_bytes(png[position : position + 4], "big")
        kind = png[position + 4 : position + 8]
        chunk = png[position + 8 : position + 8 + length]
        position += 12 + length
        if kind == b"IHDR":
            width = int.from_bytes(chunk[0:4], "big")
            height = int.from_bytes(chunk[4:8], "big")
            assert chunk[8] == 8 and chunk[12] == 0
            color_type = chunk[9]
        elif kind == b"IDAT":
            compressed.extend(chunk)
        elif kind == b"IEND":
            break
    assert color_type in (2, 6)
    channels = 3 if color_type == 2 else 4
    raw = zlib.decompress(bytes(compressed))
    stride = width * channels
    rows: list[np.ndarray] = []
    previous = np.zeros(stride, dtype=np.int32)
    offset = 0
    for _ in range(height):
        filter_type = raw[offset]
        offset += 1
        line = bytearray(raw[offset : offset + stride])
        offset += stride
        if filter_type == 1:
            for index in range(channels, stride):
                line[index] = (line[index] + line[index - channels]) & 0xFF
        elif filter_type == 2:
            current = np.frombuffer(line, dtype=np.uint8).astype(np.int32)
            line = bytearray(((current + previous) & 0xFF).astype(np.uint8).tobytes())
        elif filter_type == 3:
            for index in range(stride):
                left = line[index - channels] if index >= channels else 0
                line[index] = (line[index] + (left + int(previous[index])) // 2) & 0xFF
        elif filter_type == 4:
            for index in range(stride):
                left = line[index - channels] if index >= channels else 0
                above = int(previous[index])
                upper_left = int(previous[index - channels]) if index >= channels else 0
                estimate = left + above - upper_left
                distance_left = abs(estimate - left)
                distance_above = abs(estimate - above)
                distance_upper_left = abs(estimate - upper_left)
                if distance_left <= distance_above and distance_left <= distance_upper_left:
                    predictor = left
                elif distance_above <= distance_upper_left:
                    predictor = above
                else:
                    predictor = upper_left
                line[index] = (line[index] + predictor) & 0xFF
        else:
            assert filter_type == 0
        row = np.frombuffer(line, dtype=np.uint8).astype(np.int32)
        rows.append(row)
        previous = row
    return np.stack(rows).astype(np.uint8).reshape(height, width, channels)


def _composite_rgb(image: np.ndarray) -> np.ndarray:
    pixels = image.astype(np.int32)
    if pixels.shape[2] == 4:
        alpha = pixels[:, :, 3:4]
        return (pixels[:, :, :3] * alpha + 255 * (255 - alpha)) // 255
    return pixels[:, :, :3]


def _row_runs(mask: np.ndarray) -> list[tuple[int, int]]:
    runs: list[tuple[int, int]] = []
    for row in np.flatnonzero(mask.any(axis=1)):
        y = int(row)
        if runs and y == runs[-1][1] + 1:
            runs[-1] = (runs[-1][0], y)
        else:
            runs.append((y, y))
    return runs


def _dark_text_runs(image: np.ndarray, *, top: int) -> tuple[list[tuple[int, int]], np.ndarray]:
    mask = _composite_rgb(image[:top]).mean(axis=2) < 128
    return _row_runs(mask), mask


def _neutral_mask(image: np.ndarray, *, max_brightness: int) -> np.ndarray:
    pixels = _composite_rgb(image)
    return (pixels.max(axis=2) - pixels.min(axis=2) < 20) & (pixels.mean(axis=2) < max_brightness)


def _column_blocks(columns: np.ndarray, *, max_gap: int) -> list[tuple[int, int]]:
    blocks: list[tuple[int, int]] = []
    for column in columns:
        x = int(column)
        if blocks and x <= blocks[-1][1] + max_gap + 1:
            blocks[-1] = (blocks[-1][0], x)
        else:
            blocks.append((x, x))
    return blocks


def _axis_geometry(image: np.ndarray) -> tuple[int, int, int]:
    axis_mask = _neutral_mask(image, max_brightness=200)
    axis_row = int(np.argmax(axis_mask.sum(axis=1)))
    plot_left, plot_right = max(
        _column_blocks(np.flatnonzero(axis_mask[axis_row]), max_gap=0),
        key=lambda block: block[1] - block[0],
    )
    return axis_row, plot_left, plot_right


def _render_image(result: ContingencyGraphResult, *, height: int) -> np.ndarray:
    figure = go.Figure(data=result.figure.data, layout=result.figure.layout)
    png = pio.to_image(
        figure,
        format="png",
        width=_RENDER_WIDTH,
        height=height,
        scale=1,
        validate=True,
    )
    image = _decode_png(bytes(png))
    assert image.shape[:2] == (height, _RENDER_WIDTH)
    return image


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
    _, plot_left, plot_right = _axis_geometry(image)
    dark_mask = _composite_rgb(image[:top_margin_px]).mean(axis=2) < 128
    runs = _row_runs(dark_mask[:, plot_left : plot_right + 1])
    assert len(runs) == title_lines + annotation_lines
    rows, columns = np.nonzero(dark_mask)
    edge = _scaled_px(4, pixel_scale)
    bottom_edge = _scaled_px(5, pixel_scale)
    assert int(rows.min()) >= edge
    assert int(columns.min()) >= edge
    assert int(columns.max()) <= image.shape[1] - bottom_edge
    assert runs[-1][1] <= top_margin_px - edge
    return top_margin_px


def _assert_bottom_layout(
    image: np.ndarray,
    *,
    expected_runs: int,
    pixel_scale: float = 1.0,
    check_legend_gaps: bool = True,
) -> None:
    edge = _scaled_px(4, pixel_scale)
    bottom_edge = _scaled_px(5, pixel_scale)
    letter_gap = _scaled_px(8, pixel_scale)
    min_label_gap = _scaled_px(_MIN_SIDE_BY_SIDE_GAP_PX, pixel_scale)
    axis_row, plot_left, plot_right = _axis_geometry(image)
    neutral_text = _neutral_mask(image, max_brightness=128)
    bottom_mask = neutral_text.copy()
    bottom_mask[: axis_row + 1, :] = False
    bottom_mask[:, :plot_left] = False
    bottom_mask[:, plot_right + 1 :] = False
    bottom_runs = _row_runs(bottom_mask)
    assert len(bottom_runs) == expected_runs
    assert bottom_runs[0][0] >= axis_row + edge
    assert bottom_runs[-1][1] <= image.shape[0] - bottom_edge
    bottom_band = neutral_text[bottom_runs[0][0] : bottom_runs[-1][1] + 1]
    bottom_columns = np.flatnonzero(bottom_band.any(axis=0))
    assert int(bottom_columns.min()) >= edge
    assert int(bottom_columns.max()) <= image.shape[1] - bottom_edge
    plot_columns = np.flatnonzero(bottom_mask.any(axis=0))
    assert int(plot_columns.min()) >= plot_left + edge
    assert int(plot_columns.max()) <= plot_right - edge
    side_by_side_runs = [bottom_runs[0]]
    if check_legend_gaps:
        side_by_side_runs.append(bottom_runs[-1])
    for y0, y1 in side_by_side_runs:
        columns = np.flatnonzero(bottom_mask[y0 : y1 + 1].any(axis=0))
        blocks = _column_blocks(columns, max_gap=letter_gap)
        assert len(blocks) >= 2
        gaps = [blocks[index + 1][0] - blocks[index][1] - 1 for index in range(len(blocks) - 1)]
        assert max(gaps) >= min_label_gap


def _assert_y_axis_and_bar_labels(
    image: np.ndarray,
    *,
    top_margin_px: int,
    pixel_scale: float = 1.0,
) -> None:
    edge = _scaled_px(4, pixel_scale)
    bottom_edge = _scaled_px(5, pixel_scale)
    letter_gap = _scaled_px(8, pixel_scale)
    axis_band = _scaled_px(3, pixel_scale)
    axis_row, plot_left, plot_right = _axis_geometry(image)
    neutral_text = _neutral_mask(image, max_brightness=128)

    left_mask = neutral_text.copy()
    left_mask[:, plot_left:] = False
    left_rows, left_columns = np.nonzero(left_mask)
    assert int(left_rows.min()) >= edge
    assert int(left_rows.max()) <= image.shape[0] - bottom_edge
    assert int(left_columns.min()) >= edge
    left_blocks = _column_blocks(np.flatnonzero(left_mask.any(axis=0)), max_gap=letter_gap)
    assert len(left_blocks) == 2
    assert left_blocks[1][0] - left_blocks[0][1] - 1 >= edge
    assert left_blocks[1][1] <= plot_left - edge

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
