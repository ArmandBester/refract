from __future__ import annotations

import zlib

import numpy as np
import plotly.graph_objects as go
import plotly.io as pio

from app.graphs.contingency import compute_contingency_graph
from app.graphs.contingency_models import ContingencyGraphParams, ContingencyGraphStyle
from app.stats.contingency_models import ContingencyColumn, ContingencyInput

_RENDER_WIDTH = 900
_RENDER_HEIGHT = 800
_WIDE_LEGEND_HEIGHT = 1000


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


def _assert_bottom_layout(image: np.ndarray, *, expected_runs: int) -> None:
    axis_mask = _neutral_mask(image, max_brightness=200)
    axis_row = int(np.argmax(axis_mask.sum(axis=1)))
    groups: list[tuple[int, int]] = []
    for column in np.flatnonzero(axis_mask[axis_row]):
        x = int(column)
        if groups and x == groups[-1][1] + 1:
            groups[-1] = (groups[-1][0], x)
        else:
            groups.append((x, x))
    plot_left, plot_right = max(groups, key=lambda group: group[1] - group[0])

    neutral_text = _neutral_mask(image, max_brightness=128)
    bottom_mask = neutral_text.copy()
    bottom_mask[: axis_row + 1, :] = False
    bottom_mask[:, :plot_left] = False
    bottom_mask[:, plot_right + 1 :] = False
    bottom_runs = _row_runs(bottom_mask)
    assert len(bottom_runs) == expected_runs
    assert bottom_runs[0][0] >= axis_row + 4
    assert bottom_runs[-1][1] <= image.shape[0] - 5
    bottom_band = neutral_text[bottom_runs[0][0] : bottom_runs[-1][1] + 1]
    bottom_columns = np.flatnonzero(bottom_band.any(axis=0))
    assert int(bottom_columns.min()) >= 4
    assert int(bottom_columns.max()) <= image.shape[1] - 5


def test_dark_text_runs_treat_transparent_rgba_as_background() -> None:
    image = np.zeros((1, 2, 4), dtype=np.uint8)
    image[0, 1] = [0, 0, 0, 255]

    runs, mask = _dark_text_runs(image, top=1)

    assert runs == [(0, 0)]
    assert not mask[0, 0]
    assert mask[0, 1]


def test_rendered_large_font_layout_does_not_clip_or_overlap() -> None:
    title = "A very long contingency figure title that stretches across the top of the graph"
    result = compute_contingency_graph(
        _input(),
        ContingencyGraphParams(
            show_chi_square=True,
            show_fisher_exact=True,
            style=ContingencyGraphStyle(title=title, font_size=36),
        ),
    )
    layout = result.figure.layout
    title_lines = int(layout["title"]["text"].count("<br>")) + 1
    annotation_lines = sum(
        int(annotation["text"].count("<br>")) + 1 for annotation in layout["annotations"]
    )
    assert title_lines == 4
    assert annotation_lines == 4
    top_margin = int(layout["margin"]["t"])

    figure = go.Figure(data=result.figure.data, layout=layout)
    png = pio.to_image(
        figure,
        format="png",
        width=_RENDER_WIDTH,
        height=_RENDER_HEIGHT,
        scale=1,
        validate=True,
    )
    image = _decode_png(bytes(png))
    assert image.shape[:2] == (_RENDER_HEIGHT, _RENDER_WIDTH)
    runs, mask = _dark_text_runs(image, top=top_margin)
    assert len(runs) == title_lines + annotation_lines
    rows, columns = np.nonzero(mask)
    assert int(rows.min()) >= 4
    assert int(columns.min()) >= 4
    assert int(columns.max()) <= _RENDER_WIDTH - 5
    assert runs[-1][1] <= top_margin - 4
    _assert_bottom_layout(image, expected_runs=3)


def test_rendered_wide_multi_row_legend_does_not_clip_or_overlap() -> None:
    result = compute_contingency_graph(
        _wide_legend_input(),
        ContingencyGraphParams(style=ContingencyGraphStyle(font_size=36)),
    )
    figure = go.Figure(data=result.figure.data, layout=result.figure.layout)
    png = pio.to_image(
        figure,
        format="png",
        width=_RENDER_WIDTH,
        height=_WIDE_LEGEND_HEIGHT,
        scale=1,
        validate=True,
    )
    image = _decode_png(bytes(png))
    assert image.shape[:2] == (_WIDE_LEGEND_HEIGHT, _RENDER_WIDTH)
    # Row labels, x-axis title, and one row for each of the 8 long legend labels.
    _assert_bottom_layout(image, expected_runs=10)
