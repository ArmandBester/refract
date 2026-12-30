"""Small helper functions for bubble plot computation."""

from __future__ import annotations

import math
from typing import Any

from app.graphs.bubble_models import BubbleGraphInput, BubbleGraphParams, BubbleGraphStyle
from app.graphs.common import escape_text
from app.graphs.models import GraphInputError
from app.stats.column_data import classify_cell

_CATEGORY_LEGEND_CLEARANCE = 0.15
_TEXT_POSITION_ORDER = ("above", "right", "below", "left")
_TEXT_POSITIONS = {
    "above": "top center",
    "right": "middle right",
    "below": "bottom center",
    "left": "middle left",
}


def validate_bubble_inputs(data: BubbleGraphInput, params: BubbleGraphParams) -> None:
    """Validate selected column indices for a bubble plot."""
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


def build_bubble_color(
    params: BubbleGraphParams,
    data: BubbleGraphInput,
    colors_numeric: list[float],
    colors_categorical: list[str],
    color_is_numeric: bool,
    style: BubbleGraphStyle,
) -> tuple[Any, dict[str, str] | None, str | None]:
    """Build marker color, categorical colors, and colorbar title."""
    if params.color_column is None:
        return style.color, None, None
    if color_is_numeric:
        title_text = params.colorbar_title.strip() or _title(
            data.columns[params.color_column], params.color_column
        )
        return colors_numeric, None, escape_text(title_text)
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
    for category in [*params.category_order, *colors_categorical]:
        if category in colors_categorical and category not in ordered_categories:
            ordered_categories.append(category)
    categorical_colors = {
        category: params.category_colors.get(category, palette[i % len(palette)])
        for i, category in enumerate(ordered_categories)
    }
    return None, categorical_colors, None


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
