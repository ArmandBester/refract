"""Pydantic models for the Kaplan-Meier survival graph."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, Field

from app.graphs.models import FigurePayload, GraphExportParams, GraphStyle, HexColor

__all__ = [
    "MAX_SURVIVAL_SERIES_COLORS",
    "SurvivalGraphExportRequest",
    "SurvivalGraphGroupResult",
    "SurvivalGraphParams",
    "SurvivalGraphResult",
    "SurvivalGraphSettingsResult",
    "SurvivalGraphStyle",
]

MAX_SURVIVAL_SERIES_COLORS = 50


class SurvivalGraphStyle(GraphStyle):
    """Explicit style options for Kaplan-Meier graphs."""

    x_axis_title: str = Field(default="Time", max_length=200)
    y_axis_title: str = Field(default="Survival probability", max_length=200)
    line_width: float = Field(default=2.0, ge=0.5, le=10.0)
    censor_tick_size: float = Field(default=0.02, gt=0.0, le=0.2)
    series_colors: list[Annotated[str, Field(pattern=HexColor)]] = Field(
        default_factory=list, max_length=MAX_SURVIVAL_SERIES_COLORS
    )


class SurvivalGraphParams(BaseModel):
    """Explicit options for a Kaplan-Meier graph built from survival curves."""

    confidence_level: float = Field(default=0.95, gt=0.0, lt=1.0)
    style: SurvivalGraphStyle = Field(default_factory=SurvivalGraphStyle)


class SurvivalGraphExportRequest(BaseModel):
    graph: SurvivalGraphParams = Field(default_factory=SurvivalGraphParams)
    export: GraphExportParams = Field(default_factory=GraphExportParams)


class SurvivalGraphSettingsResult(BaseModel):
    table_id: int
    params: SurvivalGraphParams
    saved: bool


class SurvivalGraphGroupResult(BaseModel):
    group: str
    subjects: int
    events: int
    censored: int


class SurvivalGraphResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: SurvivalGraphParams
    figure: FigurePayload
    groups: list[SurvivalGraphGroupResult] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
