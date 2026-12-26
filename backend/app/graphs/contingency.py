"""Plotly figure builder for the contingency count graph."""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go

from app.graphs.common import (
    category_layout,
    escape_text,
    format_number,
    serialize_figure,
)
from app.graphs.contingency_models import (
    MAX_CONTINGENCY_SERIES_COLORS,
    ContingencyGraphParams,
    ContingencyGraphResult,
    ContingencyPercentBase,
)
from app.graphs.models import GraphInputError
from app.stats.contingency import (
    compute_contingency,
    expected_counts,
    format_p_value,
    format_statistic,
    parse_contingency_input,
    pearson_residuals,
)
from app.stats.contingency_models import (
    ChiSquareResult,
    ContingencyInput,
    ContingencyInputError,
    ContingencyParams,
)

__all__ = ["compute_contingency_graph"]


def _percentages(
    counts: list[list[int]],
    labels: list[str],
    base: ContingencyPercentBase,
    notes: list[str],
) -> list[list[float]]:
    if not counts:
        return []
    column_count = len(counts[0])
    if base == "row":
        totals = [sum(row) for row in counts]
        percentages = [
            [100.0 * count / total if total else 0.0 for count in row]
            for row, total in zip(counts, totals, strict=True)
        ]
    else:
        totals = [sum(row[column_index] for row in counts) for column_index in range(column_count)]
        percentages = [
            [
                100.0 * row[column_index] / totals[column_index] if totals[column_index] else 0.0
                for column_index in range(column_count)
            ]
            for row in counts
        ]
    zero_labels = [label for label, total in zip(labels, totals, strict=True) if total == 0]
    if zero_labels:
        noun = "Rows" if base == "row" else "Columns"
        notes.append(
            f"{noun} with a total of zero show zero percentages: " + ", ".join(zero_labels) + "."
        )
    return percentages


def _relative_luminance(hex_color: str) -> float:
    """WCAG 2 relative luminance for a six-digit hex color."""
    channels: list[float] = []
    for start in (1, 3, 5):
        value = int(hex_color[start : start + 2], 16) / 255.0
        channels.append(value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4)
    red, green, blue = channels
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def _readable_text_color(background: str) -> str:
    """Pick black or white text with the higher WCAG contrast ratio."""
    luminance = _relative_luminance(background)
    contrast_black = (luminance + 0.05) / 0.05
    contrast_white = 1.05 / (luminance + 0.05)
    return "#000000" if contrast_black >= contrast_white else "#ffffff"


def _chi_square_annotation(
    chi_square: ChiSquareResult,
    style: Any,
) -> dict[str, Any]:
    if (
        chi_square.available
        and chi_square.statistic is not None
        and chi_square.df is not None
        and chi_square.p_value is not None
    ):
        label = "Chi-square (Yates-corrected)" if chi_square.yates_correction else "Chi-square"
        text = (
            f"{label} = {format_statistic(chi_square.statistic)}, "
            f"df = {chi_square.df}, p = {format_p_value(chi_square.p_value)}"
        )
    else:
        text = "Chi-square test: not available"
    return {
        "text": escape_text(text),
        "xref": "paper",
        "yref": "paper",
        "x": 0.0,
        "y": 1.02,
        "xanchor": "left",
        "yanchor": "bottom",
        "showarrow": False,
        "font": {"size": style.font_size},
    }


def _hover_stats_text(
    expected: list[list[float]] | None,
    residuals: list[list[float]] | None,
    row_index: int,
    column_index: int,
) -> tuple[str, str]:
    if expected is None or residuals is None:
        return "not available", "not available"
    return (
        format_number(expected[row_index][column_index]),
        format_number(residuals[row_index][column_index]),
    )


def compute_contingency_graph(
    data: ContingencyInput, params: ContingencyGraphParams
) -> ContingencyGraphResult:
    """Build a grouped, stacked, or 100% stacked count bar figure."""
    try:
        row_labels, column_labels, counts = parse_contingency_input(data)
    except ContingencyInputError as exc:
        raise GraphInputError(str(exc)) from exc
    notes: list[str] = []
    if not row_labels:
        notes.append("The table has no rows to plot.")

    expected: list[list[float]] | None = None
    residuals: list[list[float]] | None = None
    if params.show_expected_residuals and row_labels:
        expected = expected_counts(counts)
        if expected is None:
            notes.append(
                "Expected counts and Pearson residuals are not available because "
                "a row or column total is zero."
            )
        else:
            residuals = pearson_residuals(counts, expected)

    is_percent = params.graph_type == "percent"
    if is_percent:
        base_labels = row_labels if params.percent_base == "row" else column_labels
        percent_rows = _percentages(counts, base_labels, params.percent_base, notes)
    else:
        percent_rows = []
    style = params.style
    chi_square: ChiSquareResult | None = None
    annotations: list[dict[str, Any]] = []
    if params.show_chi_square and row_labels:
        chi_square = compute_contingency(
            data,
            ContingencyParams(yates_correction=params.chi_square_yates_correction),
        ).chi_square
        if not chi_square.available:
            notes.append(f"Chi-square test is not available: {chi_square.note}")
        annotations.append(_chi_square_annotation(chi_square, style))
    if len(column_labels) > MAX_CONTINGENCY_SERIES_COLORS:
        if style.series_colors:
            notes.append(
                f"This table has {len(column_labels)} count columns. The graph shows all of "
                f"them, but the color list covers only the first {MAX_CONTINGENCY_SERIES_COLORS} "
                "count columns, so later columns repeat colors."
            )
        else:
            notes.append(
                f"This table has {len(column_labels)} count columns. The graph shows all of "
                f"them in one bar color. Only the first {MAX_CONTINGENCY_SERIES_COLORS} count "
                "columns can have their own series color."
            )
    colors = style.series_colors or [style.color]
    is_horizontal = params.orientation == "horizontal"
    figure = go.Figure()
    if row_labels:
        positions = [float(index) for index in range(len(row_labels))]
        escaped_rows = [escape_text(label) for label in row_labels]
        for column_index, column_label in enumerate(column_labels):
            escaped_column = escape_text(column_label)
            column_counts = [row[column_index] for row in counts]
            bar_color = colors[column_index % len(colors)]
            trace_args: dict[str, Any] = {
                "orientation": "h" if is_horizontal else "v",
                "name": escaped_column,
                "marker": {"color": bar_color},
                "hovertemplate": f"%{{customdata}}<br>{escaped_column}: %{{y}}<extra></extra>",
            }
            if is_horizontal:
                trace_args["y"] = positions
                trace_args["x"] = column_counts
                trace_args["hovertemplate"] = (
                    f"%{{customdata}}<br>{escaped_column}: %{{x}}<extra></extra>"
                )
            else:
                trace_args["x"] = positions
                trace_args["y"] = column_counts
            trace_args["customdata"] = escaped_rows
            percent_texts: list[str] = []
            if is_percent:
                percentages = [row[column_index] for row in percent_rows]
                percent_texts = [format_number(value) for value in percentages]
                trace_args["x" if is_horizontal else "y"] = percentages
                trace_args["customdata"] = [
                    [escaped_row, count, text]
                    for escaped_row, count, text in zip(
                        escaped_rows, column_counts, percent_texts, strict=True
                    )
                ]
                trace_args["hovertemplate"] = (
                    f"%{{customdata[0]}}<br>{escaped_column}: "
                    "%{customdata[2]}% (%{customdata[1]})<extra></extra>"
                )
                trace_labels = [f"{text}%" for text in percent_texts]
            else:
                trace_labels = [str(count) for count in column_counts]
            if params.show_expected_residuals:
                hover_stats = [
                    _hover_stats_text(expected, residuals, row_index, column_index)
                    for row_index in range(len(row_labels))
                ]
                hover_value = "%{x}" if is_horizontal else "%{y}"
                if is_percent:
                    trace_args["customdata"] = [
                        [escaped_row, count, text, expected_text, residual_text]
                        for escaped_row, count, text, (expected_text, residual_text) in zip(
                            escaped_rows, column_counts, percent_texts, hover_stats, strict=True
                        )
                    ]
                    trace_args["hovertemplate"] = (
                        f"%{{customdata[0]}}<br>{escaped_column}: "
                        "%{customdata[2]}% (%{customdata[1]})"
                        "<br>Expected: %{customdata[3]}"
                        "<br>Pearson residual: %{customdata[4]}<extra></extra>"
                    )
                else:
                    trace_args["customdata"] = [
                        [escaped_row, expected_text, residual_text]
                        for escaped_row, (expected_text, residual_text) in zip(
                            escaped_rows, hover_stats, strict=True
                        )
                    ]
                    trace_args["hovertemplate"] = (
                        f"%{{customdata[0]}}<br>{escaped_column}: {hover_value}"
                        "<br>Expected: %{customdata[1]}"
                        "<br>Pearson residual: %{customdata[2]}<extra></extra>"
                    )
            if params.show_labels:
                trace_args["text"] = trace_labels
                if params.graph_type == "grouped":
                    trace_args["textposition"] = "outside"
                    trace_args["cliponaxis"] = False
                    trace_args["outsidetextfont"] = {
                        "color": _readable_text_color(style.background_color)
                    }
                else:
                    trace_args["textposition"] = "auto"
                    trace_args["insidetextfont"] = {"color": _readable_text_color(bar_color)}
                    trace_args["outsidetextfont"] = {
                        "color": _readable_text_color(style.background_color)
                    }
            figure.add_trace(go.Bar(**trace_args))
    layout = category_layout(style, row_labels, annotations=annotations)
    value_axis = "xaxis" if is_horizontal else "yaxis"
    if is_horizontal:
        x_axis, y_axis = layout["yaxis"], layout["xaxis"]
        layout["xaxis"] = x_axis
        layout["yaxis"] = y_axis
    if is_percent:
        layout[value_axis]["range"] = [0, 100]
        layout[value_axis]["tickmode"] = "array"
        layout[value_axis]["tickvals"] = [0, 20, 40, 60, 80, 100]
        layout[value_axis]["ticktext"] = ["0%", "20%", "40%", "60%", "80%", "100%"]
        if is_horizontal:
            if style.x_axis_title == "Rows":
                default_x_title = (
                    "Percent of row" if params.percent_base == "row" else "Percent of column"
                )
                layout["xaxis"]["title"]["text"] = escape_text(default_x_title)
        elif style.y_axis_title == "Count":
            default_y_title = (
                "Percent of row" if params.percent_base == "row" else "Percent of column"
            )
            layout["yaxis"]["title"]["text"] = escape_text(default_y_title)
    layout["barmode"] = "group" if params.graph_type == "grouped" else "stack"
    layout["showlegend"] = True
    layout["legend"] = {
        "orientation": "h",
        "traceorder": "normal",
        "yanchor": "bottom",
        "y": 1.02,
        "xanchor": "right",
        "x": 1,
    }
    payload = serialize_figure(figure, layout)
    return ContingencyGraphResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        figure=payload,
        row_labels=row_labels,
        column_labels=column_labels,
        counts=counts,
        chi_square=chi_square,
        notes=notes,
    )
