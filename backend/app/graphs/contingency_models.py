"""Pydantic models for the contingency count graph."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.graphs.models import FigurePayload, GraphExportParams, GraphStyle, HexColor
from app.stats.contingency_models import ChiSquareResult, FisherExactResult

__all__ = [
    "ContingencyGraphExportRequest",
    "ContingencyGraphParams",
    "ContingencyGraphOrientation",
    "ContingencyGraphResult",
    "ContingencyGraphSettingsResult",
    "ContingencyGraphStyle",
    "ContingencyGraphType",
    "ContingencyPercentBase",
    "MAX_CONTINGENCY_SERIES_COLORS",
]

MAX_CONTINGENCY_SERIES_COLORS = 50
ContingencyGraphType = Literal["grouped", "stacked", "percent"]
ContingencyPercentBase = Literal["row", "column"]
ContingencyGraphOrientation = Literal["vertical", "horizontal"]


class ContingencyGraphStyle(GraphStyle):
    """Explicit style options for contingency count graphs."""

    x_axis_title: str = Field(default="Rows", max_length=200)
    y_axis_title: str = Field(default="Count", max_length=200)
    series_colors: list[Annotated[str, Field(pattern=HexColor)]] = Field(
        default_factory=list, max_length=MAX_CONTINGENCY_SERIES_COLORS
    )


class ContingencyGraphParams(BaseModel):
    """Explicit options for the contingency count graph."""

    graph_type: ContingencyGraphType = "grouped"
    orientation: ContingencyGraphOrientation = "vertical"
    percent_base: ContingencyPercentBase = "row"
    show_labels: bool = True
    show_expected_residuals: bool = False
    show_chi_square: bool = False
    chi_square_yates_correction: bool = False
    show_fisher_exact: bool = False
    style: ContingencyGraphStyle = Field(default_factory=ContingencyGraphStyle)


class ContingencyGraphExportRequest(BaseModel):
    graph: ContingencyGraphParams = Field(default_factory=ContingencyGraphParams)
    export: GraphExportParams = Field(default_factory=GraphExportParams)


class ContingencyGraphSettingsResult(BaseModel):
    table_id: int
    params: ContingencyGraphParams
    saved: bool


class ContingencyGraphResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: ContingencyGraphParams
    figure: FigurePayload
    row_labels: list[str]
    column_labels: list[str]
    counts: list[list[int]]
    chi_square: ChiSquareResult | None = None
    fisher_exact: FisherExactResult | None = None
    notes: list[str] = Field(default_factory=list)
