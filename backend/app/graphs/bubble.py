"""Pure graph computation for bubble plots on Multiple variables tables."""

from __future__ import annotations

import math
from typing import Any

import plotly.graph_objects as go

from app.graphs.bubble_models import (
    BubbleGraphInput,
    BubbleGraphParams,
    BubbleGraphResult,
    BubbleGraphStyle,
)
from app.graphs.bubble_trend import linear_trend_line
from app.graphs.common import continuous_layout, escape_text, format_number, serialize_figure
from app.graphs.models import GraphInputError
from app.stats.column_data import cell_at, classify_cell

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
_TEXT_POSITION_ORDER = ("above", "right", "below", "left")
_CATEGORY_LEGEND_CLEARANCE = 0.15


def _marker_size(
    value: float,
    range_min: float,
    range_max: float,
    min_size: float,
    max_size: float,
) -> float:
    low_root = math.sqrt(range_min)
    high_root = math.sqrt(range_max)
    normalized = (math.sqrt(value) - low_root) / (high_root - low_root)
    normalized = max(0.0, min(1.0, normalized))
    return min_size + (max_size - min_size) * normalized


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


def _label_positions(params: BubbleGraphParams, count: int) -> list[str]:
    order = _TEXT_POSITION_ORDER
    start = order.index(params.label_position)
    step = 1 if params.label_overlap_mode == "stagger" else 0
    return [_TEXT_POSITIONS[order[(start + step * index) % len(order)]] for index in range(count)]


def _label_trace_options(
    labels: list[str], positions: list[str], font_size: float
) -> dict[str, Any]:
    textposition: str | list[str] = positions[0] if len(set(positions)) == 1 else positions
    return {
        "mode": "markers+text",
        "text": labels,
        "textposition": textposition,
        "textfont": {"size": font_size},
        "cliponaxis": False,
    }


def _apply_axis_controls(
    layout: dict[str, Any], params: BubbleGraphParams, style: BubbleGraphStyle
) -> None:
    for axis, scale, low, high in (
        ("xaxis", params.x_axis_scale, params.x_axis_min, params.x_axis_max),
        ("yaxis", params.y_axis_scale, params.y_axis_min, params.y_axis_max),
    ):
        layout[axis]["type"] = scale
        if low is not None and high is not None:
            layout[axis]["range"] = [low, high]
    shapes: list[dict[str, Any]] = []
    annotations: list[dict[str, Any]] = []
    line_style = {"color": "#777777", "width": 1.0, "dash": "dash"}
    label_font = {"size": max(style.font_size - 2.0, 6.0), "color": "#555555"}
    for value in params.x_reference_lines:
        shapes.append(
            {
                "type": "line",
                "xref": "x",
                "yref": "paper",
                "x0": value,
                "x1": value,
                "y0": 0.0,
                "y1": 1.0,
                "line": line_style,
            }
        )
        annotations.append(
            {
                "text": format_number(value),
                "xref": "x",
                "yref": "paper",
                "x": value,
                "y": 0.98,
                "xanchor": "center",
                "yanchor": "top",
                "showarrow": False,
                "font": label_font,
            }
        )
    for value in params.y_reference_lines:
        shapes.append(
            {
                "type": "line",
                "xref": "paper",
                "yref": "y",
                "x0": 0.0,
                "x1": 1.0,
                "y0": value,
                "y1": value,
                "line": line_style,
            }
        )
        annotations.append(
            {
                "text": format_number(value),
                "xref": "paper",
                "yref": "y",
                "x": 0.98,
                "y": value,
                "xanchor": "right",
                "yanchor": "middle",
                "showarrow": False,
                "font": label_font,
            }
        )
    if shapes:
        layout.setdefault("shapes", []).extend(shapes)
        layout.setdefault("annotations", []).extend(annotations)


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
    if params.x_error_column is not None and (
        params.x_error_column < 0 or params.x_error_column >= n_cols
    ):
        raise GraphInputError(f"X error column index {params.x_error_column} is out of range.")
    if params.x_error_lower_column is not None and (
        params.x_error_lower_column < 0 or params.x_error_lower_column >= n_cols
    ):
        raise GraphInputError(
            f"X error lower column index {params.x_error_lower_column} is out of range."
        )
    if params.x_error_upper_column is not None and (
        params.x_error_upper_column < 0 or params.x_error_upper_column >= n_cols
    ):
        raise GraphInputError(
            f"X error upper column index {params.x_error_upper_column} is out of range."
        )
    if params.y_error_column is not None and (
        params.y_error_column < 0 or params.y_error_column >= n_cols
    ):
        raise GraphInputError(f"Y error column index {params.y_error_column} is out of range.")
    if params.y_error_lower_column is not None and (
        params.y_error_lower_column < 0 or params.y_error_lower_column >= n_cols
    ):
        raise GraphInputError(
            f"Y error lower column index {params.y_error_lower_column} is out of range."
        )
    if params.y_error_upper_column is not None and (
        params.y_error_upper_column < 0 or params.y_error_upper_column >= n_cols
    ):
        raise GraphInputError(
            f"Y error upper column index {params.y_error_upper_column} is out of range."
        )

    x_index = params.x_column
    y_index = params.y_column
    x_title = _title(data.columns[x_index], x_index)
    y_title = _title(data.columns[y_index], y_index)

    xs: list[float] = []
    ys: list[float] = []
    sizes: list[float] = []
    colors_numeric: list[float] = []
    colors_categorical: list[str] = []
    x_errors: list[float] = []
    x_error_lowers: list[float] = []
    x_error_uppers: list[float] = []
    y_errors: list[float] = []
    y_error_lowers: list[float] = []
    y_error_uppers: list[float] = []
    color_is_numeric = False
    color_categories: list[str] = []
    labels_enabled = params.label_source != "none" and params.label_overlap_mode != "hide"
    labels: list[str] = []
    missing_labels = 0
    missing = 0
    non_numeric = 0
    invalid_size = 0
    zero_size = 0
    invalid_x_error = 0
    invalid_y_error = 0
    clipped_x_error = 0
    clipped_y_error = 0
    nonpositive_log = 0
    x_is_log = params.x_axis_scale == "log"
    y_is_log = params.y_axis_scale == "log"

    if params.color_column is not None:
        if params.color_column_type == "auto":
            numeric_count = 0
            sample_count = 0
            for row in data.rows:
                kind, value = _parse_value(cell_at(row, params.color_column))
                if kind == "missing":
                    continue
                sample_count += 1
                if value is not None:
                    numeric_count += 1
            color_is_numeric = sample_count > 0 and numeric_count == sample_count
        else:
            color_is_numeric = params.color_column_type == "numeric"

    for row_number, row in enumerate(data.rows, start=1):
        x_kind, x_value = _parse_value(cell_at(row, x_index))
        y_kind, y_value = _parse_value(cell_at(row, y_index))
        if x_value is None or y_value is None:
            if x_kind == "non_numeric" or y_kind == "non_numeric":
                non_numeric += 1
            else:
                missing += 1
            continue
        if (x_is_log and x_value <= 0) or (y_is_log and y_value <= 0):
            nonpositive_log += 1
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
            if s_value == 0:
                zero_size += 1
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

        x_error_value = 0.0
        x_error_lower_value = 0.0
        x_error_upper_value = 0.0
        if params.x_error_column is not None or params.x_error_lower_column is not None:
            if params.x_error_column is not None:
                e_kind, e_value = _parse_value(cell_at(row, params.x_error_column))
                if e_value is None:
                    if e_kind == "non_numeric":
                        non_numeric += 1
                    else:
                        missing += 1
                    continue
                if e_value < 0:
                    invalid_x_error += 1
                    continue
                x_error_value = e_value
                x_error_lower_value = e_value
                x_error_upper_value = e_value
                if x_is_log and x_value - e_value <= 0:
                    clipped_x_error += 1
            else:
                assert params.x_error_lower_column is not None
                assert params.x_error_upper_column is not None
                lower_kind, lower_value = _parse_value(cell_at(row, params.x_error_lower_column))
                upper_kind, upper_value = _parse_value(cell_at(row, params.x_error_upper_column))
                if lower_value is None or upper_value is None:
                    if lower_kind == "non_numeric" or upper_kind == "non_numeric":
                        non_numeric += 1
                    else:
                        missing += 1
                    continue
                if lower_value < 0 or upper_value < 0:
                    invalid_x_error += 1
                    continue
                x_error_lower_value = lower_value
                x_error_upper_value = upper_value
                if x_is_log and x_value - lower_value <= 0:
                    clipped_x_error += 1
        y_error_value = 0.0
        y_error_lower_value = 0.0
        y_error_upper_value = 0.0
        if params.y_error_column is not None or params.y_error_lower_column is not None:
            if params.y_error_column is not None:
                e_kind, e_value = _parse_value(cell_at(row, params.y_error_column))
                if e_value is None:
                    if e_kind == "non_numeric":
                        non_numeric += 1
                    else:
                        missing += 1
                    continue
                if e_value < 0:
                    invalid_y_error += 1
                    continue
                y_error_value = e_value
                y_error_lower_value = e_value
                y_error_upper_value = e_value
                if y_is_log and y_value - e_value <= 0:
                    clipped_y_error += 1
            else:
                assert params.y_error_lower_column is not None
                assert params.y_error_upper_column is not None
                lower_kind, lower_value = _parse_value(cell_at(row, params.y_error_lower_column))
                upper_kind, upper_value = _parse_value(cell_at(row, params.y_error_upper_column))
                if lower_value is None or upper_value is None:
                    if lower_kind == "non_numeric" or upper_kind == "non_numeric":
                        non_numeric += 1
                    else:
                        missing += 1
                    continue
                if lower_value < 0 or upper_value < 0:
                    invalid_y_error += 1
                    continue
                y_error_lower_value = lower_value
                y_error_upper_value = upper_value
                if y_is_log and y_value - lower_value <= 0:
                    clipped_y_error += 1

        if labels_enabled:
            if params.label_source == "column":
                assert params.label_column is not None
                raw_label = cell_at(row, params.label_column)
                label_text = "" if raw_label is None else str(raw_label).strip()
                if not label_text:
                    missing_labels += 1
                labels.append(escape_text(label_text))
            else:
                prefix = "" if params.label_source == "row" else "Case "
                labels.append(f"{prefix}{row_number}")

        xs.append(x_value)
        ys.append(y_value)
        sizes.append(size_value)
        if params.x_error_column is not None or params.x_error_lower_column is not None:
            if params.x_error_column is not None:
                x_errors.append(x_error_value)
            x_error_lowers.append(x_error_lower_value)
            x_error_uppers.append(x_error_upper_value)
        if params.y_error_column is not None or params.y_error_lower_column is not None:
            if params.y_error_column is not None:
                y_errors.append(y_error_value)
            y_error_lowers.append(y_error_lower_value)
            y_error_uppers.append(y_error_upper_value)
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
    if zero_size:
        notes.append(f"{zero_size} row(s) were skipped because of zero size values.")
    if nonpositive_log:
        notes.append(
            f"{nonpositive_log} row(s) were skipped because log axes require positive values."
        )
    if missing_labels:
        notes.append(f"{missing_labels} bubble(s) have no label.")
    for axis, count in (("X", invalid_x_error), ("Y", invalid_y_error)):
        if count:
            notes.append(f"{count} row(s) were skipped because of negative {axis} error values.")
    if clipped_x_error:
        notes.append(
            f"{clipped_x_error} row(s) have X error bars on the log X axis "
            "that reach zero or below and are clipped."
        )
    if clipped_y_error:
        notes.append(
            f"{clipped_y_error} row(s) have Y error bars on the log Y axis "
            "that reach zero or below and are clipped."
        )

    style = params.style
    figure = go.Figure()

    if not xs:
        notes.append("No rows could be plotted for this bubble plot.")
        layout = continuous_layout(style, showlegend=False)
        _apply_axis_controls(layout, params, style)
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

    label_positions = _label_positions(params, len(xs)) if labels_enabled else []
    size_range_min = 0.0
    size_range_max = 1.0
    if params.size_column is None:
        marker_sizes = [float(style.point_size) for _ in xs]
    else:
        size_range_min = params.size_range_min if params.size_range_min is not None else 0.0
        size_range_max = params.size_range_max if params.size_range_max is not None else max(sizes)
        marker_sizes = [
            _marker_size(
                size,
                size_range_min,
                size_range_max,
                params.bubble_min_size,
                params.bubble_max_size,
            )
            for size in sizes
        ]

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
        ordered_categories: list[str] = []
        for category in [*params.category_order, *color_categories]:
            if category in color_categories and category not in ordered_categories:
                ordered_categories.append(category)
        categorical_colors = {
            category: params.category_colors.get(category, palette[i % len(palette)])
            for i, category in enumerate(ordered_categories)
        }

    trend_annotations: list[dict[str, Any]] = []
    if params.trend_line == "linear":
        trend_trace, annotation, trend_notes = linear_trend_line(
            xs, ys, x_log=x_is_log, y_log=y_is_log, font_size=style.font_size
        )
        notes.extend(trend_notes)
        if trend_trace is not None:
            figure.add_trace(go.Scatter(**trend_trace))
        if annotation is not None:
            trend_annotations.append(annotation)
    elif params.trend_line == "linear_by_category":
        if categorical_colors is None:
            notes.append("Per-category trend lines require a categorical color column.")
        else:
            for index, (category, color) in enumerate(categorical_colors.items()):
                indices = [i for i, value in enumerate(colors_categorical) if value == category]
                category_xs = [xs[i] for i in indices]
                category_ys = [ys[i] for i in indices]
                trend_trace, annotation, trend_notes = linear_trend_line(
                    category_xs,
                    category_ys,
                    x_log=x_is_log,
                    y_log=y_is_log,
                    font_size=style.font_size,
                )
                for trend_note in trend_notes:
                    notes.append(f"{category}: {trend_note}")
                if trend_trace is not None:
                    trend_trace.setdefault("line", {})["color"] = color
                    trend_trace["name"] = f"{category} trend line"
                    figure.add_trace(go.Scatter(**trend_trace))
                if annotation is not None:
                    annotation.setdefault("font", {})["color"] = color
                    annotation["y"] = 0.98 - 0.06 * index
                    trend_annotations.append(annotation)

    base_marker: dict[str, Any] = {
        "sizemode": "diameter",
        "opacity": params.bubble_opacity,
        "symbol": style.point_shape,
        "line": {
            "width": params.bubble_outline_width,
            "color": params.bubble_outline_color,
        },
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
            if params.x_error_column is not None:
                trace_args["error_x"] = {
                    "type": "data",
                    "array": [x_errors[i] for i in indices],
                    "visible": True,
                    "color": color,
                }
            elif params.x_error_lower_column is not None:
                trace_args["error_x"] = {
                    "type": "data",
                    "symmetric": False,
                    "array": [x_error_uppers[i] for i in indices],
                    "arrayminus": [x_error_lowers[i] for i in indices],
                    "visible": True,
                    "color": color,
                }
            if params.y_error_column is not None:
                trace_args["error_y"] = {
                    "type": "data",
                    "array": [y_errors[i] for i in indices],
                    "visible": True,
                    "color": color,
                }
            elif params.y_error_lower_column is not None:
                trace_args["error_y"] = {
                    "type": "data",
                    "symmetric": False,
                    "array": [y_error_uppers[i] for i in indices],
                    "arrayminus": [y_error_lowers[i] for i in indices],
                    "visible": True,
                    "color": color,
                }
            if hover_details:
                trace_args["customdata"] = [customdata_values[i] for i in indices]
            if labels_enabled:
                trace_args.update(
                    _label_trace_options(
                        [labels[i] for i in indices],
                        [label_positions[i] for i in indices],
                        style.font_size,
                    )
                )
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
        if params.x_error_column is not None:
            trace_args["error_x"] = {
                "type": "data",
                "array": x_errors,
                "visible": True,
                "color": style.color,
            }
        elif params.x_error_lower_column is not None:
            trace_args["error_x"] = {
                "type": "data",
                "symmetric": False,
                "array": x_error_uppers,
                "arrayminus": x_error_lowers,
                "visible": True,
                "color": style.color,
            }
        if params.y_error_column is not None:
            trace_args["error_y"] = {
                "type": "data",
                "array": y_errors,
                "visible": True,
                "color": style.color,
            }
        elif params.y_error_lower_column is not None:
            trace_args["error_y"] = {
                "type": "data",
                "symmetric": False,
                "array": y_error_uppers,
                "arrayminus": y_error_lowers,
                "visible": True,
                "color": style.color,
            }
        if hover_details:
            trace_args["customdata"] = customdata_values
        if labels_enabled:
            trace_args.update(_label_trace_options(labels, label_positions, style.font_size))
        figure.add_trace(go.Scatter(**trace_args))

    layout = continuous_layout(style, showlegend=categorical_colors is not None)
    _apply_axis_controls(layout, params, style)
    for annotation in trend_annotations:
        layout.setdefault("annotations", []).append(annotation)
    if params.size_column is not None and params.show_size_legend:
        reference_values = _size_legend_values(sizes)
        reference_sizes = [
            _marker_size(
                value,
                size_range_min,
                size_range_max,
                params.bubble_min_size,
                params.bubble_max_size,
            )
            for value in reference_values
        ]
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
                    **base_marker,
                    "color": style.color,
                },
                showlegend=False,
                hoverinfo="skip",
                cliponaxis=False,
            )
        )
        has_colorbar = categorical_colors is None and params.color_column is not None
        corner: str = params.size_legend_position
        if corner == "auto":
            corner = "top_left" if has_colorbar else "top_right"
        elif has_colorbar and corner.endswith("_right"):
            corner = corner.removesuffix("_right") + "_left"
            notes.append(
                "Size legend moved to the left margin because the colorbar uses the right margin."
            )
        if corner.endswith("_left"):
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
        y_bottom = 0.05
        if corner.startswith("top_"):
            y_bottom = 0.62
            if categorical_colors is not None:
                y_bottom -= _CATEGORY_LEGEND_CLEARANCE
        layout["yaxis2"] = {
            "domain": [y_bottom, y_bottom + 0.33],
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
