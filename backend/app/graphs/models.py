"""Pydantic models for graph specifications and generated Plotly figures."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from app.graphs.bracket_models import PosthocBracketSource
from app.stats.multiple_t_models import MultipleTGroupOption, MultipleTParams
from app.stats.nonlinear_regression_custom import CustomEquation, validate_custom_options
from app.stats.nonlinear_regression_equations import NonlinearEquation
from app.stats.nonlinear_regression_models import (
    NonlinearParameterBounds,
    validate_initial_values,
    validate_interpolation_targets,
    validate_nonlinear_constraints,
    validate_shared_parameters,
)
from app.stats.nonlinear_regression_weights import WeightChoice

ColumnGraphType = Literal[
    "dot", "bar", "box", "violin", "qq", "histogram", "effect-size", "rank-interval"
]
XyGraphType = Literal["scatter", "line", "regression", "nonlinear"]
GroupedGraphType = Literal["bar", "effect-size", "rank-interval"]
VolcanoEffectMetric = Literal["mean_difference", "cohens_d"]
VolcanoPValueType = Literal["raw", "adjusted"]
VolcanoDirection = Literal["up", "down", "none"]
BarStatistic = Literal["mean", "median"]
ErrorBarType = Literal["none", "sd", "sem", "ci"]
PointShape = Literal["circle", "square", "diamond", "triangle-up", "cross"]
GraphExportFormat = Literal["png", "svg", "pdf"]

HexColor = r"^#[0-9a-fA-F]{6}$"
MAX_EXPORT_SIDE_PX = 16_000
MAX_EXPORT_PIXELS = 40_000_000


class GraphInputError(ValueError):
    """Raised when a table cannot be used for the requested graph."""


class SignificanceBracket(BaseModel):
    """One significance bracket drawn above graph categories."""

    group_a_index: int = Field(ge=0)
    group_b_index: int = Field(ge=0)
    label: str = Field(min_length=1, max_length=32)
    p_value: float | None = Field(default=None, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def _validate_distinct_groups(self) -> SignificanceBracket:
        if self.group_a_index == self.group_b_index:
            raise ValueError("Significance bracket must connect two different categories.")
        return self


class GraphStyle(BaseModel):
    """Explicit style options shared by graph families."""

    color: str = Field(default="#2f6f9f", pattern=HexColor)
    background_color: str = Field(default="#ffffff", pattern=HexColor)
    font_family: str = Field(
        default='system-ui, -apple-system, "Segoe UI", sans-serif',
        max_length=200,
    )
    font_size: float = Field(default=14.0, ge=6.0, le=72.0)
    title: str = Field(default="", max_length=200)
    x_axis_title: str = Field(default="Columns", max_length=200)
    y_axis_title: str = Field(default="Value", max_length=200)
    point_shape: PointShape = "circle"
    point_size: float = Field(default=9.0, ge=1.0, le=50.0)


class XySeriesStyle(BaseModel):
    """Explicit color and marker shape for one XY series."""

    color: str = Field(pattern=HexColor)
    point_shape: PointShape


class XyGraphStyle(GraphStyle):
    """Explicit style options for XY graphs."""

    x_axis_title: str = Field(default="X", max_length=200)
    y_axis_title: str = Field(default="Y", max_length=200)
    line_width: float = Field(default=2.0, ge=0.5, le=10.0)
    series_styles: list[XySeriesStyle] = Field(default_factory=list, max_length=50)


class GroupedGraphStyle(GraphStyle):
    """Explicit style options for Grouped table bar graphs."""

    x_axis_title: str = Field(default="Groups", max_length=200)


class VolcanoGraphStyle(GraphStyle):
    """Explicit style options for volcano plots."""

    color: str = Field(default="#b23a48", pattern=HexColor)
    x_axis_title: str = Field(default="Effect size", max_length=200)
    y_axis_title: str = Field(default="-log10(p-value)", max_length=200)
    down_color: str = Field(default="#2f6f9f", pattern=HexColor)
    non_significant_color: str = Field(default="#9aa5b1", pattern=HexColor)


class VolcanoGraphParams(BaseModel):
    """Explicit options for a volcano plot built from multiple t tests."""

    analysis: MultipleTParams = Field(default_factory=MultipleTParams)
    effect_metric: VolcanoEffectMetric = "mean_difference"
    p_value_type: VolcanoPValueType = "adjusted"
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    effect_threshold: float = Field(default=0.0, allow_inf_nan=False)
    show_labels: bool = True
    style: VolcanoGraphStyle = Field(default_factory=VolcanoGraphStyle)


class ColumnGraphParams(BaseModel):
    """Explicit options for graph types that show Column table columns."""

    graph_type: ColumnGraphType = "dot"
    bar_statistic: BarStatistic = "mean"
    error_bar: ErrorBarType = "sd"
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)
    frequency_bins: int = Field(default=10, ge=1, le=200)
    show_labels: bool = True
    significance_brackets: list[SignificanceBracket] = Field(default_factory=list, max_length=100)
    bracket_source: PosthocBracketSource | None = None
    style: GraphStyle = Field(default_factory=GraphStyle)

    @model_validator(mode="after")
    def _validate_options(self) -> ColumnGraphParams:
        if self.error_bar != "none" and self.bar_statistic != "mean":
            raise ValueError("Error bars are only available when bar_statistic is 'mean'.")
        if self.bracket_source is not None and self.significance_brackets:
            raise ValueError("Use either bracket_source or significance_brackets, not both.")
        return self


class XyGraphParams(BaseModel):
    """Explicit options for XY scatter, line, regression, and nonlinear graphs."""

    graph_type: XyGraphType = "scatter"
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)
    equation: NonlinearEquation | None = None
    custom_equation: CustomEquation | None = None
    initial_values: dict[str, float] | None = None
    fixed_values: dict[str, float] | None = None
    bounds: dict[str, NonlinearParameterBounds] | None = None
    shared_parameters: list[str] | None = None
    interpolation_y: list[float] | None = None
    weight_by: WeightChoice = "none"
    refit_omitted_indices: list[int] = Field(default_factory=list)
    style: XyGraphStyle = Field(default_factory=XyGraphStyle)

    @model_validator(mode="after")
    def _validate_equation(self) -> XyGraphParams:
        validate_interpolation_targets(self.interpolation_y)
        if self.graph_type == "nonlinear" and self.equation is None:
            raise ValueError("Nonlinear graphs require an equation.")
        if self.graph_type != "nonlinear":
            if self.equation == "custom" or self.custom_equation is not None:
                raise ValueError("Custom equations are only available for nonlinear graphs.")
            if (
                self.initial_values is not None
                or self.fixed_values is not None
                or self.bounds is not None
                or self.shared_parameters is not None
                or self.interpolation_y is not None
                or self.weight_by != "none"
            ):
                raise ValueError(
                    "Initial values, fixed values, bounds, shared parameters, "
                    "interpolation targets, and weighting are only available for "
                    "nonlinear graphs."
                )
            if self.refit_omitted_indices and self.graph_type != "regression":
                raise ValueError(
                    "Refit omitting selected points is only available for regression graphs."
                )
            return self
        if self.equation is not None:
            parameters = validate_custom_options(
                self.equation,
                self.custom_equation,
                self.initial_values,
                self.fixed_values,
            )
            validate_nonlinear_constraints(
                self.equation, self.fixed_values, self.bounds, parameters
            )
            validate_shared_parameters(
                self.equation, self.shared_parameters, self.fixed_values, parameters
            )
            validate_initial_values(
                self.equation,
                self.initial_values,
                self.fixed_values,
                self.bounds,
                parameters,
            )
        return self


class GroupedGraphParams(BaseModel):
    """Explicit options for Grouped table bar graphs."""

    graph_type: GroupedGraphType = "bar"
    bar_statistic: BarStatistic = "mean"
    error_bar: ErrorBarType = "sd"
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)
    show_labels: bool = True
    significance_brackets: list[SignificanceBracket] = Field(default_factory=list, max_length=100)
    bracket_source: PosthocBracketSource | None = None
    style: GroupedGraphStyle = Field(default_factory=GroupedGraphStyle)

    @model_validator(mode="after")
    def _validate_options(self) -> GroupedGraphParams:
        if self.error_bar != "none" and self.bar_statistic != "mean":
            raise ValueError("Error bars are only available when bar_statistic is 'mean'.")
        if self.bracket_source is not None and self.significance_brackets:
            raise ValueError("Use either bracket_source or significance_brackets, not both.")
        return self


class GraphExportParams(BaseModel):
    """Explicit static-export options shared by all graph families."""

    format: GraphExportFormat = "png"
    width_inches: float = Field(default=8.0, ge=1.0, le=50.0)
    height_inches: float = Field(default=5.0, ge=1.0, le=50.0)
    dpi: int = Field(default=300, ge=72, le=600)

    @model_validator(mode="after")
    def _validate_output_size(self) -> GraphExportParams:
        width_px = self.width_inches * self.dpi
        height_px = self.height_inches * self.dpi
        if width_px > MAX_EXPORT_SIDE_PX or height_px > MAX_EXPORT_SIDE_PX:
            raise ValueError(
                f"Export dimensions must not exceed {MAX_EXPORT_SIDE_PX} pixels per side."
            )
        if width_px * height_px > MAX_EXPORT_PIXELS:
            raise ValueError(f"Export pixel count must not exceed {MAX_EXPORT_PIXELS:,} pixels.")
        return self


class ColumnGraphExportRequest(BaseModel):
    graph: ColumnGraphParams = Field(default_factory=ColumnGraphParams)
    export: GraphExportParams = Field(default_factory=GraphExportParams)


class XyGraphExportRequest(BaseModel):
    graph: XyGraphParams = Field(default_factory=XyGraphParams)
    export: GraphExportParams = Field(default_factory=GraphExportParams)


class GroupedGraphExportRequest(BaseModel):
    graph: GroupedGraphParams = Field(default_factory=GroupedGraphParams)
    export: GraphExportParams = Field(default_factory=GraphExportParams)


class VolcanoGraphExportRequest(BaseModel):
    graph: VolcanoGraphParams = Field(default_factory=VolcanoGraphParams)
    export: GraphExportParams = Field(default_factory=GraphExportParams)


class GraphExportDefaultsResult(BaseModel):
    table_id: int
    params: GraphExportParams
    saved: bool


class ColumnGraphSettingsResult(BaseModel):
    table_id: int
    params: ColumnGraphParams
    saved: bool


class XyGraphSettingsResult(BaseModel):
    table_id: int
    params: XyGraphParams
    saved: bool


class GroupedGraphSettingsResult(BaseModel):
    table_id: int
    params: GroupedGraphParams
    saved: bool


class VolcanoGraphSettingsResult(BaseModel):
    table_id: int
    params: VolcanoGraphParams
    saved: bool


class ColumnGraphInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    entry_mode: str = "raw"
    summary_sd_kind: str | None = None
    column_titles: list[str]
    rows: list[list[str | None]]


class GraphColumnSpec(BaseModel):
    title: str
    role: str = "value"
    group: str | None = None


class XyGraphInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[GraphColumnSpec]
    rows: list[list[str | None]]


class GroupedGraphInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[GraphColumnSpec]
    rows: list[list[str | None]]


class FigurePayload(BaseModel):
    """A Plotly figure split into the ``data`` and ``layout`` JSON members."""

    data: list[dict[str, Any]]
    layout: dict[str, Any]


class GraphColumnResult(BaseModel):
    column_index: int
    title: str
    n: int
    missing: int
    non_numeric: int
    available: bool
    note: str | None = None
    notes: list[str] = Field(default_factory=list)


class GraphSeriesResult(BaseModel):
    column_index: int
    title: str
    n: int
    missing: int
    non_numeric: int
    available: bool
    note: str | None = None
    notes: list[str] = Field(default_factory=list)


class GraphGroupResult(BaseModel):
    group_index: int
    title: str
    column_indices: list[int]
    n: int
    missing: int
    non_numeric: int
    available: bool
    note: str | None = None
    notes: list[str] = Field(default_factory=list)


class ColumnGraphResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: ColumnGraphParams
    figure: FigurePayload
    columns: list[GraphColumnResult]
    brackets: list[SignificanceBracket] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class XyRefitStats(BaseModel):
    """Fitted statistics for one side of an XY refit comparison."""

    slope: float | None = None
    intercept: float | None = None
    r_squared: float | None = None
    point_count: int = 0


class XyRefitComparison(BaseModel):
    """Side-by-side comparison of an original and refit XY regression."""

    omitted_indices: list[int] = Field(default_factory=list)
    original: XyRefitStats
    refit: XyRefitStats


class XyGraphResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: XyGraphParams
    x_column_index: int
    x_column_title: str
    figure: FigurePayload
    series: list[GraphSeriesResult]
    refit_flagged_indices: list[int] = Field(default_factory=list)
    refit_comparisons: list[XyRefitComparison] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class GroupedGraphResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: GroupedGraphParams
    figure: FigurePayload
    groups: list[GraphGroupResult]
    brackets: list[SignificanceBracket] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class VolcanoPointResult(BaseModel):
    comparison_index: int
    group_a_index: int
    group_b_index: int
    group_a_title: str
    group_b_title: str
    available: bool
    effect: float | None = None
    p_value: float | None = None
    neg_log10_p: float | None = None
    significant: bool | None = None
    direction: VolcanoDirection | None = None
    note: str | None = None


class VolcanoGraphResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: VolcanoGraphParams
    groups: list[MultipleTGroupOption]
    figure: FigurePayload
    points: list[VolcanoPointResult]
    notes: list[str] = Field(default_factory=list)


__all__ = [
    "BarStatistic",
    "PosthocBracketSource",
    "ColumnGraphExportRequest",
    "ColumnGraphInput",
    "ColumnGraphParams",
    "ColumnGraphResult",
    "ColumnGraphSettingsResult",
    "ColumnGraphType",
    "ErrorBarType",
    "FigurePayload",
    "GraphColumnResult",
    "GraphColumnSpec",
    "GraphExportDefaultsResult",
    "GraphExportFormat",
    "GraphExportParams",
    "GraphGroupResult",
    "GraphInputError",
    "GraphSeriesResult",
    "GraphStyle",
    "GroupedGraphExportRequest",
    "GroupedGraphInput",
    "GroupedGraphParams",
    "GroupedGraphResult",
    "GroupedGraphSettingsResult",
    "GroupedGraphStyle",
    "GroupedGraphType",
    "MAX_EXPORT_PIXELS",
    "MAX_EXPORT_SIDE_PX",
    "PointShape",
    "SignificanceBracket",
    "VolcanoDirection",
    "VolcanoEffectMetric",
    "VolcanoGraphExportRequest",
    "VolcanoGraphParams",
    "VolcanoGraphResult",
    "VolcanoGraphSettingsResult",
    "VolcanoGraphStyle",
    "VolcanoPValueType",
    "VolcanoPointResult",
    "XyGraphExportRequest",
    "XyGraphInput",
    "XyGraphParams",
    "XyGraphResult",
    "XyGraphSettingsResult",
    "XyGraphStyle",
    "XyGraphType",
    "XyRefitComparison",
    "XyRefitStats",
    "XySeriesStyle",
]
