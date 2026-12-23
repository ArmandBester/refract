"""Pure graph computation for XY tables."""

from __future__ import annotations

import math

from app.graphs.models import (
    GraphColumnSpec,
    GraphInputError,
    XyGraphInput,
    XyGraphParams,
    XyGraphResult,
)
from app.graphs.scene import XySeriesScene
from app.graphs.xy_figures import build_xy_figure

__all__ = ["compute_xy_graph"]


def _cell(row: list[str | None], index: int) -> str | None:
    return row[index] if index < len(row) else None


def _classify(raw: str | None) -> tuple[str, float | None]:
    if raw is None or raw.strip() == "":
        return "missing", None
    try:
        value = float(raw.strip())
    except ValueError:
        return "non_numeric", None
    if not math.isfinite(value):
        return "non_numeric", None
    return "value", value


def _title(spec: GraphColumnSpec, index: int) -> str:
    return spec.title if spec.title.strip() else f"Column {index + 1}"


def _series_scene(
    data: XyGraphInput,
    x_index: int,
    y_index: int,
    y_title: str,
) -> XySeriesScene:
    rows: list[tuple[float, float] | None] = []
    missing = 0
    non_numeric = 0
    for row in data.rows:
        x_kind, x_value = _classify(_cell(row, x_index))
        y_kind, y_value = _classify(_cell(row, y_index))
        if x_kind == "value" and y_kind == "value" and x_value is not None and y_value is not None:
            rows.append((x_value, y_value))
            continue
        if x_kind == "non_numeric" or y_kind == "non_numeric":
            non_numeric += 1
        else:
            missing += 1
        rows.append(None)
    return XySeriesScene(
        column_index=y_index,
        title=y_title,
        rows=rows,
        missing=missing,
        non_numeric=non_numeric,
    )


def compute_xy_graph(data: XyGraphInput, params: XyGraphParams) -> XyGraphResult:
    """Build an XY scatter or line figure from a table snapshot in row order."""
    if data.kind != "xy":
        raise GraphInputError("XY graphs are supported for XY tables.")
    if not data.columns:
        raise GraphInputError("The table has no columns.")
    if any(column.role not in {"x", "y"} for column in data.columns):
        raise GraphInputError("XY tables only allow x and y columns.")

    x_indices = [index for index, column in enumerate(data.columns) if column.role == "x"]
    y_indices = [index for index, column in enumerate(data.columns) if column.role == "y"]
    if len(x_indices) != 1:
        raise GraphInputError(
            f"XY graphs require exactly one X column; this table has {len(x_indices)}."
        )
    if not y_indices:
        raise GraphInputError("XY graphs require at least one Y column.")
    if params.graph_type == "regression" and len(y_indices) != 1:
        raise GraphInputError(
            "Regression graphs require exactly one Y column; "
            f"this table has {len(y_indices)}."
        )

    x_index = x_indices[0]
    x_title = _title(data.columns[x_index], x_index)
    scenes = [
        _series_scene(data, x_index, y_index, _title(data.columns[y_index], y_index))
        for y_index in y_indices
    ]
    built = build_xy_figure(scenes, params)
    return XyGraphResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        x_column_index=x_index,
        x_column_title=x_title,
        figure=built.figure,
        series=built.series,
        notes=built.notes,
    )
