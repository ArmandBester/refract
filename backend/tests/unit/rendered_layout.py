from __future__ import annotations

import zlib

import numpy as np
import plotly.graph_objects as go
import plotly.io as pio

from app.graphs.models import FigurePayload

MIN_SIDE_BY_SIDE_GAP_PX = 24


def scaled_px(value: float, pixel_scale: float) -> int:
    return max(1, round(value * pixel_scale))


def decode_png(png: bytes) -> np.ndarray:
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


def composite_rgb(image: np.ndarray) -> np.ndarray:
    pixels = image.astype(np.int32)
    if pixels.shape[2] == 4:
        alpha = pixels[:, :, 3:4]
        return (pixels[:, :, :3] * alpha + 255 * (255 - alpha)) // 255
    return pixels[:, :, :3]


def row_runs(mask: np.ndarray) -> list[tuple[int, int]]:
    runs: list[tuple[int, int]] = []
    for row in np.flatnonzero(mask.any(axis=1)):
        y = int(row)
        if runs and y == runs[-1][1] + 1:
            runs[-1] = (runs[-1][0], y)
        else:
            runs.append((y, y))
    return runs


def dark_text_runs(image: np.ndarray, *, top: int) -> tuple[list[tuple[int, int]], np.ndarray]:
    mask = composite_rgb(image[:top]).mean(axis=2) < 128
    return row_runs(mask), mask


def neutral_mask(image: np.ndarray, *, max_brightness: int) -> np.ndarray:
    pixels = composite_rgb(image)
    return (pixels.max(axis=2) - pixels.min(axis=2) < 20) & (pixels.mean(axis=2) < max_brightness)


def column_blocks(columns: np.ndarray, *, max_gap: int) -> list[tuple[int, int]]:
    blocks: list[tuple[int, int]] = []
    for column in columns:
        x = int(column)
        if blocks and x <= blocks[-1][1] + max_gap + 1:
            blocks[-1] = (blocks[-1][0], x)
        else:
            blocks.append((x, x))
    return blocks


def axis_geometry(image: np.ndarray) -> tuple[int, int, int]:
    for max_brightness in (200, 250):
        mask = neutral_mask(image, max_brightness=max_brightness)
        for row in range(image.shape[0] - 1, -1, -1):
            columns = np.flatnonzero(mask[row])
            if len(columns) == 0:
                continue
            blocks = column_blocks(columns, max_gap=0)
            block = max(blocks, key=lambda item: item[1] - item[0])
            if block[1] - block[0] >= image.shape[1] * 0.5:
                return row, block[0], block[1]
    return image.shape[0] - 1, 0, image.shape[1] - 1


def render_figure(
    figure: FigurePayload,
    *,
    width: int,
    height: int,
    scale: float = 1.0,
) -> np.ndarray:
    plotly_figure = go.Figure(data=figure.data, layout=figure.layout)
    png = pio.to_image(
        plotly_figure,
        format="png",
        width=width,
        height=height,
        scale=scale,
        validate=True,
    )
    image = decode_png(bytes(png))
    assert image.shape[:2] == (round(height * scale), round(width * scale))
    return image


def assert_top_layout(
    image: np.ndarray,
    *,
    expected_runs: int,
    top_margin_px: int,
    pixel_scale: float = 1.0,
    side_by_side_runs: tuple[int, ...] = (),
) -> None:
    edge = scaled_px(4, pixel_scale)
    bottom_edge = scaled_px(5, pixel_scale)
    letter_gap = scaled_px(8, pixel_scale)
    min_label_gap = scaled_px(MIN_SIDE_BY_SIDE_GAP_PX, pixel_scale)
    _, plot_left, plot_right = axis_geometry(image)
    text_mask = neutral_mask(image[:top_margin_px], max_brightness=128)
    runs = row_runs(text_mask[:, plot_left : plot_right + 1])
    assert len(runs) == expected_runs
    rows, columns = np.nonzero(text_mask)
    assert int(rows.min()) >= edge
    assert int(columns.min()) >= edge
    assert int(columns.max()) <= image.shape[1] - bottom_edge
    assert runs[-1][1] <= top_margin_px - edge
    for run_index in side_by_side_runs:
        y0, y1 = runs[run_index]
        columns = np.flatnonzero(text_mask[y0 : y1 + 1].any(axis=0))
        blocks = column_blocks(columns, max_gap=letter_gap)
        assert len(blocks) >= 2
        gaps = [blocks[index + 1][0] - blocks[index][1] - 1 for index in range(len(blocks) - 1)]
        assert max(gaps) >= min_label_gap


def assert_bottom_layout(
    image: np.ndarray,
    *,
    expected_runs: int,
    pixel_scale: float = 1.0,
    check_legend_gaps: bool = True,
    require_inside_plot: bool = True,
) -> None:
    edge = scaled_px(4, pixel_scale)
    bottom_edge = scaled_px(5, pixel_scale)
    letter_gap = scaled_px(8, pixel_scale)
    min_label_gap = scaled_px(MIN_SIDE_BY_SIDE_GAP_PX, pixel_scale)
    axis_row, plot_left, plot_right = axis_geometry(image)
    neutral_text = neutral_mask(image, max_brightness=128)
    bottom_mask = neutral_text.copy()
    bottom_mask[: axis_row + 1, :] = False
    bottom_mask[:, :plot_left] = False
    bottom_mask[:, plot_right + 1 :] = False
    bottom_runs = row_runs(bottom_mask)
    assert len(bottom_runs) == expected_runs
    assert bottom_runs[0][0] >= axis_row + edge
    assert bottom_runs[-1][1] <= image.shape[0] - bottom_edge
    bottom_band = neutral_text[bottom_runs[0][0] : bottom_runs[-1][1] + 1]
    bottom_columns = np.flatnonzero(bottom_band.any(axis=0))
    assert int(bottom_columns.min()) >= edge
    assert int(bottom_columns.max()) <= image.shape[1] - bottom_edge
    if require_inside_plot:
        plot_columns = np.flatnonzero(bottom_mask.any(axis=0))
        assert int(plot_columns.min()) >= plot_left + edge
        assert int(plot_columns.max()) <= plot_right - edge
    side_by_side_runs = [bottom_runs[0]]
    if check_legend_gaps:
        side_by_side_runs.append(bottom_runs[-1])
    for y0, y1 in side_by_side_runs:
        columns = np.flatnonzero(bottom_mask[y0 : y1 + 1].any(axis=0))
        blocks = column_blocks(columns, max_gap=letter_gap)
        assert len(blocks) >= 2
        gaps = [blocks[index + 1][0] - blocks[index][1] - 1 for index in range(len(blocks) - 1)]
        assert max(gaps) >= min_label_gap


def assert_left_axis_labels(image: np.ndarray, *, pixel_scale: float = 1.0) -> None:
    edge = scaled_px(4, pixel_scale)
    bottom_edge = scaled_px(5, pixel_scale)
    letter_gap = scaled_px(8, pixel_scale)
    _, plot_left, _ = axis_geometry(image)
    neutral_text = neutral_mask(image, max_brightness=128)
    left_mask = neutral_text.copy()
    left_mask[:, plot_left:] = False
    left_rows, left_columns = np.nonzero(left_mask)
    assert int(left_rows.min()) >= edge
    assert int(left_rows.max()) <= image.shape[0] - bottom_edge
    assert int(left_columns.min()) >= edge
    left_blocks = column_blocks(np.flatnonzero(left_mask.any(axis=0)), max_gap=letter_gap)
    assert len(left_blocks) == 2
    assert left_blocks[1][0] - left_blocks[0][1] - 1 >= edge
    assert left_blocks[1][1] <= plot_left - edge


def assert_left_axis_bounds(image: np.ndarray, *, pixel_scale: float = 1.0) -> None:
    edge = scaled_px(4, pixel_scale)
    bottom_edge = scaled_px(5, pixel_scale)
    plot_gap = scaled_px(2, pixel_scale)
    _, plot_left, _ = axis_geometry(image)
    neutral_text = neutral_mask(image, max_brightness=128)
    left_mask = neutral_text.copy()
    left_mask[:, plot_left:] = False
    left_rows, left_columns = np.nonzero(left_mask)
    assert len(left_rows) > 0
    assert int(left_rows.min()) >= edge
    assert int(left_rows.max()) <= image.shape[0] - bottom_edge
    assert int(left_columns.min()) >= edge
    assert int(left_columns.max()) <= plot_left - plot_gap


def assert_text_within_edges(image: np.ndarray, *, pixel_scale: float = 1.0) -> None:
    edge = scaled_px(5, pixel_scale)
    text_mask = neutral_mask(image, max_brightness=128)
    rows, columns = np.nonzero(text_mask)
    assert len(rows) > 0
    assert int(rows.min()) >= edge
    assert int(rows.max()) <= image.shape[0] - 1 - edge
    assert int(columns.min()) >= edge
    assert int(columns.max()) <= image.shape[1] - 1 - edge
