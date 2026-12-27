"""Pydantic models for Bland-Altman graphs."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.graphs.models import FigurePayload, GraphExportParams, GraphStyle
from app.stats.bland_altman_models import BlandAltmanParams

__all__ = [
    "BlandAltmanGraphExportRequest",
    "BlandAltmanGraphParams",
    "BlandAltmanGraphResult",
    "BlandAltmanGraphSettingsResult",
    "BlandAltmanGraphStyle",
]


class BlandAltmanGraphStyle(GraphStyle):
    """Explicit style options for Bland-Altman graphs."""

    x_axis_title: str = Field(default="Mean of measurements", max_length=200)
    y_axis_title: str = Field(default="Difference (Y - X)", max_length=200)
    line_width: float = Field(default=2.0, ge=0.5, le=10.0)


class BlandAltmanGraphParams(BaseModel):
    """Explicit options for a Bland-Altman graph built from the analysis."""

    analysis: BlandAltmanParams = Field(default_factory=BlandAltmanParams)
    show_bias_line: bool = True
    show_loa_lines: bool = True
    show_zero_line: bool = True
    show_annotations: bool = True
    show_proportional_bias_annotation: bool = False
    style: BlandAltmanGraphStyle = Field(default_factory=BlandAltmanGraphStyle)


class BlandAltmanGraphExportRequest(BaseModel):
    graph: BlandAltmanGraphParams = Field(default_factory=BlandAltmanGraphParams)
    export: GraphExportParams = Field(default_factory=GraphExportParams)


class BlandAltmanGraphSettingsResult(BaseModel):
    table_id: int
    params: BlandAltmanGraphParams
    saved: bool


class BlandAltmanGraphResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: BlandAltmanGraphParams
    figure: FigurePayload
    bias: float | None = None
    lower_loa: float | None = None
    upper_loa: float | None = None
    notes: list[str] = Field(default_factory=list)
