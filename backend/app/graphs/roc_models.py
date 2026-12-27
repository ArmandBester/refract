"""Pydantic models for ROC curve graphs."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.graphs.models import FigurePayload, GraphExportParams, GraphStyle
from app.stats.roc_models import RocGroup, RocParams

__all__ = [
    "RocGraphExportRequest",
    "RocGraphParams",
    "RocGraphResult",
    "RocGraphSettingsResult",
    "RocGraphStyle",
]


class RocGraphStyle(GraphStyle):
    """Explicit style options for ROC graphs."""

    x_axis_title: str = Field(default="1 - specificity", max_length=200)
    y_axis_title: str = Field(default="Sensitivity", max_length=200)
    line_width: float = Field(default=2.0, ge=0.5, le=10.0)


class RocGraphParams(BaseModel):
    """Explicit options for a ROC graph built from the ROC analysis."""

    analysis: RocParams = Field(default_factory=RocParams)
    show_diagonal: bool = True
    show_auc_annotation: bool = False
    style: RocGraphStyle = Field(default_factory=RocGraphStyle)


class RocGraphExportRequest(BaseModel):
    graph: RocGraphParams = Field(default_factory=RocGraphParams)
    export: GraphExportParams = Field(default_factory=GraphExportParams)


class RocGraphSettingsResult(BaseModel):
    table_id: int
    params: RocGraphParams
    saved: bool


class RocGraphResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: RocGraphParams
    figure: FigurePayload
    groups: list[RocGroup] = Field(default_factory=list)
    auc: float | None = None
    ci_lower: float | None = None
    ci_upper: float | None = None
    notes: list[str] = Field(default_factory=list)
