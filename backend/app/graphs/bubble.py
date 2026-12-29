"""Pure graph computation for bubble plots on Multiple variables tables."""

from __future__ import annotations

import math
from typing import Any

import plotly.graph_objects as go

from app.graphs.bubble_models import (
    BubbleGraphInput,
    BubbleGraphParams,
    BubbleGraphResult,
)
from app.graphs.common import continuous_layout, escape_text, format_number, serialize_figure
from app.graphs.models import GraphInputError
from app.stats.column_data import cell_at, classify_cell

_BUBBLE_MIN_SIZE = 4.0
_BUBBLE_MAX_SIZE = 50.0
_BUBBLE_BASE_SIZE = 6.0
_BUBBLE_SIZE_RANGE = 34.0
_COLORSCALES = {
    "viridis": "Viridis",
    "plasma": "Plasma",
    "inferno": "Inferno",
    "magma": "Magma",
    "cividis": "Cividis",
    "blues": "Blues",
}
_TEXT_POSITIONS = {
    "above": "top center",
    "right": "middle right",
    "below": "bottom center",
    "left": "middle left",
}


def _marker_size(value: float, max_size: float) -> float:
    scaled = _BUBBLE_BASE_SIZE + _BUBBLE_SIZE_RANGE * math.sqrt(value / max_size)
    return max(_BUBBLE_MIN_SIZE, min(_BUBBLE_MAX_SIZE, scaled))


def _size_legend_values(sizes: list[float]) -> list[float]:
    unique_sizes = sorted(set(sizes))
    if len(unique_sizes) <= 3:
        return unique_sizes
    return [unique_sizes[0], unique_sizes[len(unique_sizes) // 2], unique_sizes[-1]]


def _title(spec: Any, index: int) -> str:
    title = getattr(spec, "title", "")
    return title if str(title).strip() else f"Column {index + 1}"


def _parse_value(raw: Any) -> tuple[str, float | None]:
    kind, value = classify_cell(raw)
    if kind == "value" and value is not None and math.isfinite(value):
        return kind, value
    return kind, None


def compute_bubble_graph(data: BubbleGraphInput, params: BubbleGraphParams) -> BubbleGraphResult:
    """Build a bubble plot from selected columns of a Multiple variables table."""
    if data.kind != "multiple_variables":
        raise GraphInputError("Bubble plots are supported for Multiple variables tables.")
    if not data.columns:
        raise GraphInputError("The table has no columns.")
    n_cols = len(data.columns)
    for index, name in (
        (params.x_column, "X"),
        (params.y_column, "Y"),
    ):
        if index < 0 or index >= n_cols:
            raise GraphInputError(f"{name} column index {index} is out of range.")
    if params.size_column is not None and (params.size_column < 0 or params.size_column >= n_cols):
        raise GraphInputError(f"Size column index {params.size_column} is out of range.")
    if params.color_column is not None and (
        params.color_column < 0 or params.color_column >= n_cols
    ):
        raise GraphInputError(f"Color column index {params.color_column} is out of range.")
    if params.label_column is not None and (
        params.label_column < 0 or params.label_column >= n_cols
    ):
        raise GraphInputError(f"Label column index {params.label_column} is out of range.")

    x_index = params.x_column
    y_index = params.y_column
    x_title = _title(data.columns[x_index], x_index)
    y_title = _title(data.columns[y_index], y_index)

    xs: list[float] = []
    ys: list[float] = []
    sizes: list[float] = []
    colors_numeric: list[float] = []
    colors_categorical: list[str] = []
    color_is_numeric = False
    color_categories: list[str] = []
    labels_enabled = params.label_source != "none"
    labels: list[str] = []
    missing_labels = 0
    missing = 0
    non_numeric = 0
    invalid_size = 0

    # Determine whether color column is numeric by sampling
    if params.color_column is not None:
        numeric_count = 0
        sample_count = 0
        for row in data.rows:
            raw = cell_at(row, params.color_column)
            kind, value = _parse_value(raw)
            if kind == "missing":
                continue
            sample_count += 1
            if kind == "value" and value is not None:
                numeric_count += 1
        color_is_numeric = sample_count > 0 and numeric_count == sample_count

    for row_number, row in enumerate(data.rows, start=1):
        x_kind, x_value = _parse_value(cell_at(row, x_index))
        y_kind, y_value = _parse_value(cell_at(row, y_index))
        if x_value is None or y_value is None:
            if x_kind == "non_numeric" or y_kind == "non_numeric":
                non_numeric += 1
            else:
                missing += 1
            continue

        size_value = 1.0
        if params.size_column is not None:
            s_kind, s_value = _parse_value(cell_at(row, params.size_column))
            if s_value is None:
                if s_kind == "non_numeric":
                    non_numeric += 1
                else:
                    missing += 1
                continue
            if s_value < 0:
                invalid_size += 1
                continue
            size_value = s_value

        color_value_numeric: float | None = None
        color_value_categorical: str | None = None
        if params.color_column is not None:
            raw_color = cell_at(row, params.color_column)
            c_kind, c_value = _parse_value(raw_color)
            if c_kind == "missing":
                missing += 1
                continue
            if color_is_numeric:
                if c_value is None:
                    non_numeric += 1
                    continue
                color_value_numeric = c_value
            else:
                color_value_categorical = str(raw_color).strip()

        if labels_enabled:
            if params.label_source == "column":
                assert params.label_column is not None
                raw_label = cell_at(row, params.label_column)
                label_text = "" if raw_label is None else str(raw_label).strip()
                if not label_text:
                    missing_labels += 1
                labels.append(escape_text(label_text))
            elif params.label_source == "row":
                labels.append(str(row_number))
            else:
                labels.append(f"Case {row_number}")

        xs.append(x_value)
        ys.append(y_value)
        sizes.append(size_value)
        if color_value_numeric is not None:
            colors_numeric.append(color_value_numeric)
        if color_value_categorical is not None:
            colors_categorical.append(color_value_categorical)
            if color_value_categorical not in color_categories:
                color_categories.append(color_value_categorical)

    notes: list[str] = []
    if missing:
        notes.append(f"{missing} row(s) were skipped because of missing values.")
    if non_numeric:
        notes.append(
            f"{non_numeric} row(s) were skipped because of non-numeric or non-finite values."
        )
    if invalid_size:
        notes.append(f"{invalid_size} row(s) were skipped because of negative size values.")
    if missing_labels:
        notes.append(f"{missing_labels} bubble(s) have no label.")

    style = params.style
    figure = go.Figure()

    if not xs:
        notes.append("No rows could be plotted for this bubble plot.")
        layout = continuous_layout(style, showlegend=False)
        payload = serialize_figure(figure, layout)
        return BubbleGraphResult(
            table_id=data.table_id,
            table_name=data.table_name,
            kind=data.kind,
            params=params,
            x_column_index=x_index,
            x_column_title=x_title,
            y_column_index=y_index,
            y_column_title=y_title,
            figure=payload,
            notes=notes,
        )

    if params.size_column is None:
        marker_sizes = [float(style.point_size) for _ in xs]
        size_max = 1.0
    else:
        size_max = max(sizes) if sizes else 1.0
        if size_max <= 0:
            size_max = 1.0
        marker_sizes = [_marker_size(size, size_max) for size in sizes]

    # Build color
    categorical_colors: dict[str, str] | None = None
    colorbar_title: str | None = None
    marker_color: Any
    if params.color_column is None:
        marker_color = style.color
    elif color_is_numeric:
        marker_color = colors_numeric
        title_text = params.colorbar_title.strip() or _title(
            data.columns[params.color_column], params.color_column
        )
        colorbar_title = escape_text(title_text)
    else:
        palette = [
            "#2f6f9f",
            "#c0504d",
            "#7f9db9",
            "#e07b39",
            "#6a9f58",
            "#9b6bb3",
            "#b8a038",
            "#4c8c8c",
        ]
        categorical_colors = {
            cat: palette[i % len(palette)] for i, cat in enumerate(color_categories)
        }

    base_marker: dict[str, Any] = {
        "sizemode": "diameter",
        "opacity": 0.7,
        "symbol": style.point_shape,
        "line": {"width": 0.5, "color": "#ffffff"},
    }
    hover_details: list[tuple[str, list[Any], bool]] = []
    if params.size_column is not None:
        hover_details.append(
            (_title(data.columns[params.size_column], params.size_column), sizes, True)
        )
    if params.color_column is not None:
        hover_details.append(
            (
                _title(data.columns[params.color_column], params.color_column),
                colors_numeric
                if color_is_numeric
                else [escape_text(value) for value in colors_categorical],
                color_is_numeric,
            )
        )

    hover_lines = [
        f"{escape_text(x_title)}: %{{x}}",
        f"{escape_text(y_title)}: %{{y}}",
    ]
    customdata_values: list[list[Any]] = [[] for _ in xs]
    for detail_index, (detail_title, detail_values, is_numeric) in enumerate(hover_details):
        format_spec = ":.6g" if is_numeric else ""
        hover_lines.append(
            f"{escape_text(detail_title)}: %{{customdata[{detail_index}]{format_spec}}}"
        )
        for point_index, detail_value in enumerate(detail_values):
            customdata_values[point_index].append(detail_value)
    hovertemplate = "<br>".join(hover_lines) + "<extra></extra>"

    label_options: dict[str, Any] = {}
    if labels_enabled:
        label_options = {
            "mode": "markers+text",
            "text": labels,
            "textposition": _TEXT_POSITIONS[params.label_position],
            "textfont": {"size": style.font_size},
            "cliponaxis": False,
        }

    if categorical_colors is not None:
        for category, color in categorical_colors.items():
            indices = [i for i, value in enumerate(colors_categorical) if value == category]
            trace_args: dict[str, Any] = {
                "x": [xs[i] for i in indices],
                "y": [ys[i] for i in indices],
                "mode": "markers",
                "marker": {
                    **base_marker,
                    "size": [marker_sizes[i] for i in indices],
                    "color": color,
                },
                "name": category,
                "hovertemplate": hovertemplate,
            }
            if hover_details:
                trace_args["customdata"] = [customdata_values[i] for i in indices]
            if labels_enabled:
                trace_args["mode"] = label_options["mode"]
                trace_args["text"] = [labels[i] for i in indices]
                trace_args["textposition"] = label_options["textposition"]
                trace_args["textfont"] = label_options["textfont"]
                trace_args["cliponaxis"] = False
            figure.add_trace(go.Scatter(**trace_args))
    else:
        marker = {**base_marker, "size": marker_sizes, "color": marker_color}
        if colorbar_title is not None:
            marker["colorscale"] = _COLORSCALES[params.color_palette]
            marker["showscale"] = True
            marker["colorbar"] = {"title": {"text": colorbar_title}}
            if params.color_min is not None and params.color_max is not None:
                marker["cmin"] = params.color_min
                marker["cmax"] = params.color_max
        trace_args = {
            "x": xs,
            "y": ys,
            "mode": "markers",
            "marker": marker,
            "name": "",
            "showlegend": False,
            "hovertemplate": hovertemplate,
        }
        if hover_details:
            trace_args["customdata"] = customdata_values
        trace_args.update(label_options)
        figure.add_trace(go.Scatter(**trace_args))

    layout = continuous_layout(style, showlegend=categorical_colors is not None)
    if params.size_column is not None and params.show_size_legend:
        reference_values = _size_legend_values(sizes)
        reference_sizes = [_marker_size(value, size_max) for value in reference_values]
        legend_size_title = _title(data.columns[params.size_column], params.size_column)
        gap = max(14.0, style.font_size)
        cursor = 0.0
        centers: list[float] = []
        for reference_size in reference_sizes:
            centers.append(cursor + reference_size / 2.0)
            cursor += reference_size + gap
        figure.add_trace(
            go.Scatter(
                x=centers,
                y=[0.0] * len(centers),
                xaxis="x2",
                yaxis="y2",
                mode="markers+text",
                text=[format_number(value) for value in reference_values],
                textposition="bottom center",
                textfont={"size": style.font_size},
                marker={
                    "size": reference_sizes,
                    "sizemode": "diameter",
                    "opacity": 0.5,
                    "symbol": style.point_shape,
                    "color": style.color,
                    "line": {"width": 0.5, "color": "#ffffff"},
                },
                showlegend=False,
                hoverinfo="skip",
                cliponaxis=False,
            )
        )
        has_colorbar = categorical_colors is None and params.color_column is not None
        if has_colorbar:
            layout.setdefault("xaxis", {})["domain"] = [0.18, 1.0]
            layout["xaxis2"] = {
                "domain": [0.0, 0.16],
                "range": [0.0, max(cursor - gap, 1.0)],
                "visible": False,
                "fixedrange": True,
                "anchor": "y2",
            }
        else:
            layout.setdefault("xaxis", {})["domain"] = [0.0, 0.82]
            layout["xaxis2"] = {
                "domain": [0.84, 1.0],
                "range": [0.0, max(cursor - gap, 1.0)],
                "visible": False,
                "fixedrange": True,
                "anchor": "x2",
            }
        layout["yaxis2"] = {
            "domain": [0.62, 0.95],
            "range": [-1.0, 1.0],
            "visible": False,
            "fixedrange": True,
            "anchor": "x2",
        }
        layout.setdefault("annotations", []).append(
            {
                "text": escape_text(legend_size_title),
                "xref": "x2 domain",
                "yref": "y2 domain",
                "x": 0.5,
                "y": 1.15,
                "yanchor": "bottom",
                "showarrow": False,
                "font": {"size": style.font_size},
            }
        )
    payload = serialize_figure(figure, layout)
    return BubbleGraphResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        x_column_index=x_index,
        x_column_title=x_title,
        y_column_index=y_index,
        y_column_title=y_title,
        figure=payload,
        notes=notes,
    )
