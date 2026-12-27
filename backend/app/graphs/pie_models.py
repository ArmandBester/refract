"""Pydantic models for pie and donut graphs of parts-of-whole tables."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.graphs.models import FigurePayload, GraphExportParams, GraphStyle, HexColor

__all__ = [
    "DEFAULT_PIE_COLORS",
    "MAX_PIE_SERIES_COLORS",
    "PieGraphExportRequest",
    "PieGraphParams",
    "PieGraphResult",
    "PieGraphSettingsResult",
    "PieGraphStyle",
    "PieGraphType",
]

MAX_PIE_SERIES_COLORS = 50
PieGraphType = Literal["pie", "donut"]

DEFAULT_PIE_COLORS = [
    "#2f6f9f",
    "#b23a48",
    "#3f8f5f",
    "#d18b2c",
    "#6f5f9f",
    "#2f9f9f",
    "#9f5f2f",
    "#5f7f3f",
    "#9f2f7f",
    "#7f7f3f",
]


class PieGraphStyle(GraphStyle):
    """Explicit style options for pie and donut graphs."""

    series_colors: list[Annotated[str, Field(pattern=HexColor)]] = Field(
        default_factory=lambda: list(DEFAULT_PIE_COLORS),
        min_length=1,
        max_length=MAX_PIE_SERIES_COLORS,
    )


class PieGraphParams(BaseModel):
    """Explicit options for a pie or donut graph of parts-of-whole slices."""

    graph_type: PieGraphType = "pie"
    hole: float = Field(default=0.5, gt=0.0, lt=1.0)
    show_labels: bool = True
    show_legend: bool = True
    style: PieGraphStyle = Field(default_factory=PieGraphStyle)


class PieGraphExportRequest(BaseModel):
    graph: PieGraphParams = Field(default_factory=PieGraphParams)
    export: GraphExportParams = Field(default_factory=GraphExportParams)


class PieGraphSettingsResult(BaseModel):
    table_id: int
    params: PieGraphParams
    saved: bool


class PieGraphResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: PieGraphParams
    figure: FigurePayload
    labels: list[str] = Field(default_factory=list)
    values: list[float] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
