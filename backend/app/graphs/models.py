"""Pydantic models for graph specifications and generated Plotly figures."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

ColumnGraphType = Literal["dot", "bar", "box", "violin"]
XyGraphType = Literal["scatter", "line"]
GroupedGraphType = Literal["bar"]
BarStatistic = Literal["mean", "median"]
ErrorBarType = Literal["none", "sd", "sem", "ci"]
PointShape = Literal["circle", "square", "diamond", "triangle-up", "cross"]

HexColor = r"^#[0-9a-fA-F]{6}$"


class GraphInputError(ValueError):
    """Raised when a table cannot be used for the requested graph."""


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


class XyGraphStyle(GraphStyle):
    """Explicit style options for XY graphs."""

    x_axis_title: str = Field(default="X", max_length=200)
    y_axis_title: str = Field(default="Y", max_length=200)
    line_width: float = Field(default=2.0, ge=0.5, le=10.0)


class GroupedGraphStyle(GraphStyle):
    """Explicit style options for Grouped table bar graphs."""

    x_axis_title: str = Field(default="Groups", max_length=200)


class ColumnGraphParams(BaseModel):
    """Explicit options for graph types that show Column table columns."""

    graph_type: ColumnGraphType = "dot"
    bar_statistic: BarStatistic = "mean"
    error_bar: ErrorBarType = "sd"
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)
    show_labels: bool = True
    style: GraphStyle = Field(default_factory=GraphStyle)

    @model_validator(mode="after")
    def _validate_error_bar(self) -> ColumnGraphParams:
        if self.error_bar != "none" and self.bar_statistic != "mean":
            raise ValueError("Error bars are only available when bar_statistic is 'mean'.")
        return self


class XyGraphParams(BaseModel):
    """Explicit options for XY scatter and line graphs."""

    graph_type: XyGraphType = "scatter"
    style: XyGraphStyle = Field(default_factory=XyGraphStyle)


class GroupedGraphParams(BaseModel):
    """Explicit options for Grouped table bar graphs."""

    graph_type: GroupedGraphType = "bar"
    bar_statistic: BarStatistic = "mean"
    error_bar: ErrorBarType = "sd"
    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)
    show_labels: bool = True
    style: GroupedGraphStyle = Field(default_factory=GroupedGraphStyle)

    @model_validator(mode="after")
    def _validate_error_bar(self) -> GroupedGraphParams:
        if self.error_bar != "none" and self.bar_statistic != "mean":
            raise ValueError("Error bars are only available when bar_statistic is 'mean'.")
        return self


class ColumnGraphInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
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
    notes: list[str] = Field(default_factory=list)


class XyGraphResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: XyGraphParams
    x_column_index: int
    x_column_title: str
    figure: FigurePayload
    series: list[GraphSeriesResult]
    notes: list[str] = Field(default_factory=list)


class GroupedGraphResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: GroupedGraphParams
    figure: FigurePayload
    groups: list[GraphGroupResult]
    notes: list[str] = Field(default_factory=list)


__all__ = [
    "BarStatistic",
    "ColumnGraphInput",
    "ColumnGraphParams",
    "ColumnGraphResult",
    "ColumnGraphType",
    "ErrorBarType",
    "FigurePayload",
    "GraphColumnResult",
    "GraphColumnSpec",
    "GraphGroupResult",
    "GraphInputError",
    "GraphSeriesResult",
    "GraphStyle",
    "GroupedGraphInput",
    "GroupedGraphParams",
    "GroupedGraphResult",
    "GroupedGraphStyle",
    "GroupedGraphType",
    "PointShape",
    "XyGraphInput",
    "XyGraphParams",
    "XyGraphResult",
    "XyGraphStyle",
    "XyGraphType",
]
