"""Pydantic models for bubble plot graphs on Multiple variables tables."""

from __future__ import annotations

import math
from typing import Annotated, Literal

from pydantic import BaseModel, Field, model_validator

from app.graphs.models import (
    FigurePayload,
    GraphColumnSpec,
    GraphExportParams,
    GraphStyle,
    HexColor,
)

CategoryColor = Annotated[str, Field(pattern=HexColor)]


class BubbleGraphStyle(GraphStyle):
    """Explicit style options for bubble plots."""

    x_axis_title: str = Field(default="X", max_length=200)
    y_axis_title: str = Field(default="Y", max_length=200)


class BubbleGraphParams(BaseModel):
    """Explicit options for a bubble plot built from table columns."""

    x_column: int = Field(default=0, ge=0)
    y_column: int = Field(default=1, ge=0)
    size_column: int | None = Field(default=None, ge=0)
    color_column: int | None = Field(default=None, ge=0)
    x_error_column: int | None = Field(default=None, ge=0)
    x_error_lower_column: int | None = Field(default=None, ge=0)
    x_error_upper_column: int | None = Field(default=None, ge=0)
    y_error_column: int | None = Field(default=None, ge=0)
    y_error_lower_column: int | None = Field(default=None, ge=0)
    y_error_upper_column: int | None = Field(default=None, ge=0)
    color_column_type: Literal["auto", "numeric", "categorical"] = "auto"
    show_size_legend: bool = True
    size_legend_position: Literal[
        "auto", "top_left", "top_right", "bottom_left", "bottom_right"
    ] = "auto"
    x_axis_scale: Literal["linear", "log"] = "linear"
    y_axis_scale: Literal["linear", "log"] = "linear"
    x_reference_lines: list[float] = Field(default_factory=list, max_length=10)
    y_reference_lines: list[float] = Field(default_factory=list, max_length=10)
    x_axis_min: float | None = None
    x_axis_max: float | None = None
    y_axis_min: float | None = None
    y_axis_max: float | None = None
    bubble_min_size: float = Field(default=4.0, ge=0.0, le=200.0)
    bubble_max_size: float = Field(default=50.0, ge=0.0, le=200.0)
    bubble_opacity: float = Field(default=0.7, ge=0.0, le=1.0)
    bubble_outline_color: str = Field(default="#ffffff", pattern=HexColor)
    bubble_outline_width: float = Field(default=0.5, ge=0.0, le=10.0)
    size_range_min: float | None = None
    size_range_max: float | None = None
    color_palette: Literal[
        "viridis",
        "plasma",
        "inferno",
        "magma",
        "cividis",
        "blues",
        "rdbu",
        "rdylgn",
        "spectral",
        "bluered",
    ] = "viridis"
    color_midpoint: float | None = None
    category_order: list[str] = Field(default_factory=list)
    category_colors: dict[str, CategoryColor] = Field(default_factory=dict)
    color_min: float | None = None
    color_max: float | None = None
    colorbar_title: str = Field(default="", max_length=200)
    label_source: Literal["none", "column", "row", "case"] = "none"
    label_column: int | None = Field(default=None, ge=0)
    label_position: Literal["above", "right", "below", "left"] = "above"
    label_overlap_mode: Literal["show", "stagger", "hide"] = "show"
    trend_line: Literal["none", "linear", "linear_by_category"] = "none"
    trend_line_confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)
    trend_line_standardized_residual_threshold: float = Field(default=2.0, gt=0.0)
    trend_line_refit_omitting_flagged: bool = False
    trend_line_refit_max_rounds: int = Field(default=5, ge=1, le=10)
    trend_line_weighted_by_size: bool = False
    style: BubbleGraphStyle = Field(default_factory=BubbleGraphStyle)

    @model_validator(mode="after")
    def _validate_distinct_columns(self) -> BubbleGraphParams:
        indices = [self.x_column, self.y_column]
        if self.size_column is not None:
            indices.append(self.size_column)
        if self.color_column is not None:
            indices.append(self.color_column)
        if self.label_column is not None:
            indices.append(self.label_column)
        if self.x_error_column is not None:
            indices.append(self.x_error_column)
        if self.x_error_lower_column is not None:
            indices.append(self.x_error_lower_column)
        if self.x_error_upper_column is not None:
            indices.append(self.x_error_upper_column)
        if self.y_error_column is not None:
            indices.append(self.y_error_column)
        if self.y_error_lower_column is not None:
            indices.append(self.y_error_lower_column)
        if self.y_error_upper_column is not None:
            indices.append(self.y_error_upper_column)
        if len(set(indices)) != len(indices):
            raise ValueError("Bubble plot columns must be distinct.")
        return self

    @model_validator(mode="after")
    def _validate_error_modes(self) -> BubbleGraphParams:
        if self.x_error_column is not None and (
            self.x_error_lower_column is not None or self.x_error_upper_column is not None
        ):
            raise ValueError("Choose either symmetric or asymmetric X error columns, not both.")
        if (self.x_error_lower_column is None) != (self.x_error_upper_column is None):
            raise ValueError("Set both X error lower and upper columns, or leave both empty.")
        if self.y_error_column is not None and (
            self.y_error_lower_column is not None or self.y_error_upper_column is not None
        ):
            raise ValueError("Choose either symmetric or asymmetric Y error columns, not both.")
        if (self.y_error_lower_column is None) != (self.y_error_upper_column is None):
            raise ValueError("Set both Y error lower and upper columns, or leave both empty.")
        return self

    @model_validator(mode="after")
    def _validate_label_column(self) -> BubbleGraphParams:
        if self.label_source == "column":
            if self.label_column is None:
                raise ValueError("Column labels require label_column.")
        elif self.label_column is not None:
            raise ValueError("label_column is only used when label_source is 'column'.")
        return self

    @model_validator(mode="after")
    def _validate_axes(self) -> BubbleGraphParams:
        for name, lines, scale in (
            ("X", self.x_reference_lines, self.x_axis_scale),
            ("Y", self.y_reference_lines, self.y_axis_scale),
        ):
            if any(not math.isfinite(value) for value in lines):
                raise ValueError(f"{name} reference line values must be finite numbers.")
            if len(set(lines)) != len(lines):
                raise ValueError(f"{name} reference line values must be unique.")
            if scale == "log" and any(value <= 0 for value in lines):
                raise ValueError(f"{name} reference line values must be positive on a log scale.")
        return self

    @model_validator(mode="after")
    def _validate_axis_ranges(self) -> BubbleGraphParams:
        for name, low, high, scale in (
            ("X", self.x_axis_min, self.x_axis_max, self.x_axis_scale),
            ("Y", self.y_axis_min, self.y_axis_max, self.y_axis_scale),
        ):
            if (low is None) != (high is None):
                raise ValueError(f"Set both {name} axis range values, or leave both empty.")
            if low is None or high is None:
                continue
            if not math.isfinite(low) or not math.isfinite(high):
                raise ValueError(f"{name} axis range values must be finite numbers.")
            if low >= high:
                raise ValueError(f"{name} axis minimum must be less than maximum.")
            if scale == "log" and low <= 0:
                raise ValueError(f"{name} axis range values must be positive on a log scale.")
        return self

    @model_validator(mode="after")
    def _validate_size_scale(self) -> BubbleGraphParams:
        if self.bubble_min_size >= self.bubble_max_size:
            raise ValueError("Minimum bubble size must be less than maximum bubble size.")
        if self.size_range_min is None and self.size_range_max is None:
            return self
        if self.size_range_min is None or self.size_range_max is None:
            raise ValueError("Set both size_range_min and size_range_max, or leave both empty.")
        if not math.isfinite(self.size_range_min) or not math.isfinite(self.size_range_max):
            raise ValueError("Size range values must be finite numbers.")
        if self.size_range_min < 0:
            raise ValueError("Size range values must be zero or greater.")
        if self.size_range_min >= self.size_range_max:
            raise ValueError("Size range minimum must be less than maximum.")
        return self

    @model_validator(mode="after")
    def _validate_categories(self) -> BubbleGraphParams:
        if any(not value.strip() for value in self.category_order):
            raise ValueError("Category order entries must not be blank.")
        if len(set(self.category_order)) != len(self.category_order):
            raise ValueError("Category order entries must be unique.")
        if any(not key.strip() for key in self.category_colors):
            raise ValueError("Category color names must not be blank.")
        return self

    @model_validator(mode="after")
    def _validate_color_range(self) -> BubbleGraphParams:
        if self.color_min is None and self.color_max is None:
            return self
        if self.color_min is None or self.color_max is None:
            raise ValueError("Set both color_min and color_max, or leave both empty.")
        if not math.isfinite(self.color_min) or not math.isfinite(self.color_max):
            raise ValueError("Color range values must be finite numbers.")
        if self.color_min >= self.color_max:
            raise ValueError("Color range minimum must be less than maximum.")
        return self

    @model_validator(mode="after")
    def _validate_color_midpoint(self) -> BubbleGraphParams:
        if self.color_midpoint is None:
            return self
        if not math.isfinite(self.color_midpoint):
            raise ValueError("Color midpoint must be a finite number.")
        if self.color_min is not None and self.color_max is not None:
            if not (self.color_min < self.color_midpoint < self.color_max):
                raise ValueError("Color midpoint must be between color_min and color_max.")
        return self


class BubbleGraphExportRequest(BaseModel):
    graph: BubbleGraphParams = Field(default_factory=BubbleGraphParams)
    export: GraphExportParams = Field(default_factory=GraphExportParams)
    figure: Literal["bubble", "influence_plot"] = "bubble"


class BubbleGraphSettingsResult(BaseModel):
    table_id: int
    params: BubbleGraphParams
    saved: bool


class BubbleGraphInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[GraphColumnSpec]
    rows: list[list[str | None]]


class BubbleTrendInfluencePoint(BaseModel):
    """One point's outlier and influence diagnostics for a bubble trend line."""

    standardized_residual: float | None = None
    leverage: float
    cooks_distance: float | None = None
    standardized_residual_flagged: bool = False
    cooks_distance_flagged: bool = False
    leverage_flagged: bool = False


class BubbleTrendInfluenceDiagnostics(BaseModel):
    """Outlier and influence diagnostics for a bubble trend line."""

    available: bool
    points: list[BubbleTrendInfluencePoint] = Field(default_factory=list)
    standardized_residual_threshold: float | None = None
    cooks_distance_threshold: float | None = None
    leverage_threshold: float | None = None
    note: str | None = None


class BubbleTrendLineResult(BaseModel):
    """Fitted trend line statistics for a bubble plot."""

    label: str
    slope: float
    intercept: float
    r_squared: float | None = None
    p_value: float | None = None
    slope_stderr: float | None = None
    intercept_stderr: float | None = None
    slope_ci_lower: float | None = None
    slope_ci_upper: float | None = None
    intercept_ci_lower: float | None = None
    intercept_ci_upper: float | None = None
    point_count: int
    residual_sum_of_squares: float | None = None
    residual_standard_error: float | None = None
    residual_degrees_of_freedom: int | None = None
    influence: BubbleTrendInfluenceDiagnostics
    confidence_level: float = 0.95


class BubbleTrendRefitStats(BaseModel):
    """Fitted statistics for one side of a refit comparison."""

    slope: float | None = None
    intercept: float | None = None
    r_squared: float | None = None
    point_count: int = 0


class BubbleTrendRefitComparison(BaseModel):
    """Side-by-side comparison of an original and refit trend line."""

    label: str
    omitted_indices: list[int] = Field(default_factory=list)
    original: BubbleTrendRefitStats
    refit: BubbleTrendRefitStats


class BubbleGraphResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: BubbleGraphParams
    x_column_index: int
    x_column_title: str
    y_column_index: int
    y_column_title: str
    figure: FigurePayload
    notes: list[str] = Field(default_factory=list)
    trend_line_results: list[BubbleTrendLineResult] = Field(default_factory=list)
    trend_line_refit_comparisons: list[BubbleTrendRefitComparison] = Field(default_factory=list)
    influence_plot: FigurePayload | None = None
