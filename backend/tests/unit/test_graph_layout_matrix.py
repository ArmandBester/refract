from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import plotly
import pytest

from app.graphs.contingency import compute_contingency_graph
from app.graphs.contingency_models import (
    ContingencyGraphParams,
    ContingencyGraphResult,
    ContingencyGraphStyle,
)
from app.graphs.export import LOGICAL_DPI, render_graph_export
from app.graphs.models import (
    ColumnGraphInput,
    ColumnGraphParams,
    ColumnGraphResult,
    GraphColumnSpec,
    GraphExportParams,
    GraphStyle,
    GroupedGraphInput,
    GroupedGraphParams,
    GroupedGraphResult,
    GroupedGraphStyle,
    VolcanoGraphParams,
    VolcanoGraphResult,
    VolcanoGraphStyle,
    XyGraphInput,
    XyGraphParams,
    XyGraphResult,
    XyGraphStyle,
)
from app.graphs.volcano import compute_volcano_graph
from app.graphs.xy import compute_xy_graph
from app.stats.contingency_models import ContingencyColumn, ContingencyInput
from app.stats.multiple_t import (
    MultipleTColumn,
    MultipleTInput,
    MultipleTParams,
    MultipleTResult,
    compute_multiple_t,
)
from tests.unit.graph_analysis_support import build_column_graph, build_grouped_graph
from tests.unit.rendered_layout import (
    assert_bottom_layout,
    assert_left_axis_bounds,
    assert_text_within_edges,
    assert_top_layout,
    decode_png,
)

_RENDER_WIDTH = 900
_RENDER_HEIGHT = 800
_EXPORT_WIDTH_INCHES = 9.0
_EXPORT_HEIGHT_INCHES = 8.0
_EXPORT_DPI = 120.0
_FONT_SIZES = (15.0, 16.0, 48.0)
_FAMILIES = ("column", "xy", "grouped", "volcano", "contingency")
_GRAPH_RESULT = (
    ColumnGraphResult
    | XyGraphResult
    | GroupedGraphResult
    | VolcanoGraphResult
    | ContingencyGraphResult
)


def _column_result(font_size: float) -> ColumnGraphResult:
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


def _xy_result(font_size: float) -> XyGraphResult:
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
                font_size=font_size,
                x_axis_title="Dose response",
                y_axis_title="Response",
            ),
        ),
    )


def _grouped_result(font_size: float) -> GroupedGraphResult:
    rows = [[str(10 + index), str(14 + index), str(18 + index)] for index in range(8)]
    return build_grouped_graph(
        GroupedGraphInput(
            table_id=3,
            table_name="Grouped",
            kind="grouped",
            columns=[
                GraphColumnSpec(title="Control", role="value", group="Set A"),
                GraphColumnSpec(title="Treated", role="value", group="Set B"),
                GraphColumnSpec(title="Recovery", role="value", group="Set C"),
            ],
            rows=rows,
        ),
        GroupedGraphParams(
            graph_type="bar",
            show_labels=False,
            style=GroupedGraphStyle(
                title="Counts",
                font_size=font_size,
                x_axis_title="Groups",
                y_axis_title="Response",
            ),
        ),
    )


def _multiple_t_analysis() -> MultipleTResult:
    columns = [
        [10.0, 10.1, 9.9, 10.2, 9.8, 10.0],
        [12.0, 12.1, 11.9, 12.2, 11.8, 12.0],
        [8.0, 8.1, 7.9, 8.2, 7.8, 8.0],
        [10.0, 10.2, 9.8, 10.1, 9.9, 10.0],
    ]
    titles = ["Control", "High", "Low", "Similar"]
    rows = [[str(values[index]) for values in columns] for index in range(6)]
    return compute_multiple_t(
        MultipleTInput(
            table_id=4,
            table_name="Volcano data",
            kind="column",
            columns=[MultipleTColumn(title=title) for title in titles],
            rows=rows,
        ),
        MultipleTParams(comparison_mode="vs_control", control_group=0),
    )


def _volcano_result(font_size: float) -> VolcanoGraphResult:
    analysis = _multiple_t_analysis()
    return compute_volcano_graph(
        analysis,
        VolcanoGraphParams(
            analysis=analysis.params,
            show_labels=False,
            style=VolcanoGraphStyle(
                title="Volcano",
                font_size=font_size,
                x_axis_title="Effect estimate",
                y_axis_title="-log10(p-value)",
            ),
        ),
    )


def _contingency_result(font_size: float) -> ContingencyGraphResult:
    data = ContingencyInput(
        table_id=5,
        table_name="Counts",
        kind="contingency",
        columns=[
            ContingencyColumn(title="Row", role="label"),
            ContingencyColumn(title="Disease", role="value"),
            ContingencyColumn(title="No disease", role="value"),
        ],
        rows=[["Exposed", "20", "10"], ["Unexposed", "8", "22"]],
    )
    return compute_contingency_graph(
        data,
        ContingencyGraphParams(
            style=ContingencyGraphStyle(
                title="Counts",
                font_size=font_size,
                x_axis_title="Row groups",
                y_axis_title="Count",
            )
        ),
    )


def _graph_result(family: str, font_size: float) -> _GRAPH_RESULT:
    builders = {
        "column": _column_result,
        "xy": _xy_result,
        "grouped": _grouped_result,
        "volcano": _volcano_result,
        "contingency": _contingency_result,
    }
    return builders[family](font_size)


def _layout_expectations(family: str) -> tuple[int, tuple[int, ...], int]:
    if family in ("column", "grouped", "contingency"):
        top_runs = 1
        top_side_by_side: tuple[int, ...] = ()
    else:
        top_runs = 2
        top_side_by_side = (-1,)
    bottom_runs = 3 if family == "contingency" else 2
    return top_runs, top_side_by_side, bottom_runs


def _assert_graph_layout(
    family: str,
    result: _GRAPH_RESULT,
    image: np.ndarray,
    *,
    pixel_scale: float = 1.0,
) -> None:
    assert_text_within_edges(image, pixel_scale=pixel_scale)
    if family == "volcano":
        return
    top_runs, top_side_by_side, bottom_runs = _layout_expectations(family)
    top_margin_px = round(int(result.figure.layout["margin"]["t"]) * pixel_scale)
    assert_top_layout(
        image,
        expected_runs=top_runs,
        top_margin_px=top_margin_px,
        pixel_scale=pixel_scale,
        side_by_side_runs=top_side_by_side,
    )
    assert_bottom_layout(
        image,
        expected_runs=bottom_runs,
        pixel_scale=pixel_scale,
        check_legend_gaps=False,
    )
    assert_left_axis_bounds(image, pixel_scale=pixel_scale)


def _browser_screenshot(font_size: float, family: str, root: Path) -> np.ndarray:
    figure = _graph_result(family, font_size).figure
    case = {"figure": figure.model_dump(), "width": _RENDER_WIDTH, "height": _RENDER_HEIGHT}
    page = f"""<!doctype html>
<html><head><style>html,body {{ margin: 0; padding: 0; overflow: hidden }}
#graph {{ width: {_RENDER_WIDTH}px; height: {_RENDER_HEIGHT}px }}</style></head>
<body><div id="graph"></div><script src="plotly.min.js"></script>
<script>const item = {json.dumps(case, allow_nan=False).replace("</", "<\\/")};
(async () => {{
  const layout = Object.assign({{}}, item.figure.layout, {{
    width: item.width, height: item.height, autosize: false
  }});
  await Plotly.newPlot(document.getElementById("graph"), item.figure.data, layout, {{
    displayModeBar: false
  }});
}})();</script></body></html>
"""
    (root / "index.html").write_text(page, encoding="utf-8")
    screenshot = root / "graph.png"
    chrome = shutil.which("google-chrome") or shutil.which("chromium")
    assert chrome is not None, "Chrome is required for browser graph layout checks."
    command = [
        chrome,
        "--headless=new",
        "--no-sandbox",
        "--disable-gpu",
        "--allow-file-access-from-files",
        "--virtual-time-budget=30000",
        f"--user-data-dir={root / 'profile'}",
        f"--window-size={_RENDER_WIDTH},{_RENDER_HEIGHT}",
        "--hide-scrollbars",
        f"--screenshot={screenshot}",
        (root / "index.html").as_uri(),
    ]
    completed = subprocess.run(command, capture_output=True, text=True, timeout=180)
    assert completed.returncode == 0, completed.stderr
    return decode_png(screenshot.read_bytes())


@pytest.mark.parametrize("family", _FAMILIES)
@pytest.mark.parametrize("font_size", _FONT_SIZES)
def test_browser_graph_layout_does_not_clip_or_overlap(
    family: str, font_size: float, tmp_path: Path
) -> None:
    bundle = Path(plotly.__file__).resolve().parent / "package_data" / "plotly.min.js"
    assert bundle.is_file()
    shutil.copyfile(bundle, tmp_path / "plotly.min.js")
    image = _browser_screenshot(font_size, family, tmp_path)
    assert image.shape[:2] == (_RENDER_HEIGHT, _RENDER_WIDTH)
    result = _graph_result(family, font_size)
    _assert_graph_layout(family, result, image)


@pytest.mark.parametrize("family", _FAMILIES)
@pytest.mark.parametrize("font_size", _FONT_SIZES)
def test_exported_graph_layout_does_not_clip_or_overlap(family: str, font_size: float) -> None:
    result = _graph_result(family, font_size)
    rendered = render_graph_export(
        result.figure,
        GraphExportParams(
            format="png",
            width_inches=_EXPORT_WIDTH_INCHES,
            height_inches=_EXPORT_HEIGHT_INCHES,
            dpi=_EXPORT_DPI,
        ),
        filename_stem=family,
    )
    assert rendered.media_type == "image/png"
    assert rendered.filename == f"{family}.png"
    image = decode_png(rendered.content)
    assert image.shape[:2] == (
        round(_EXPORT_HEIGHT_INCHES * _EXPORT_DPI),
        round(_EXPORT_WIDTH_INCHES * _EXPORT_DPI),
    )
    _assert_graph_layout(family, result, image, pixel_scale=_EXPORT_DPI / LOGICAL_DPI)
