"""Pydantic models for area-under-the-curve graphs."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.graphs.models import FigurePayload, GraphExportParams, GraphStyle
from app.stats.area_under_curve_models import AreaUnderCurveParams

__all__ = [
    "AucGraphExportRequest",
    "AucGraphParams",
    "AucGraphResult",
    "AucGraphSettingsResult",
    "AucGraphStyle",
]


class AucGraphStyle(GraphStyle):
    """Explicit style options for AUC graphs."""

    x_axis_title: str = Field(default="X", max_length=200)
    y_axis_title: str = Field(default="Y", max_length=200)
    line_width: float = Field(default=2.0, ge=0.5, le=10.0)
    fill_color: str = Field(default="rgba(31, 119, 180, 0.2)", max_length=50)


class AucGraphParams(BaseModel):
    """Explicit options for an AUC graph built from the AUC analysis."""

    analysis: AreaUnderCurveParams = Field(default_factory=AreaUnderCurveParams)
    show_baseline: bool = True
    show_range: bool = True
    show_auc_annotation: bool = False
    style: AucGraphStyle = Field(default_factory=AucGraphStyle)


class AucGraphExportRequest(BaseModel):
    graph: AucGraphParams = Field(default_factory=AucGraphParams)
    export: GraphExportParams = Field(default_factory=GraphExportParams)


class AucGraphSettingsResult(BaseModel):
    table_id: int
    params: AucGraphParams
    saved: bool


class AucGraphResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: AucGraphParams
    figure: FigurePayload
    auc: float | None = None
    auc_ci_lower: float | None = None
    auc_ci_upper: float | None = None
    notes: list[str] = Field(default_factory=list)