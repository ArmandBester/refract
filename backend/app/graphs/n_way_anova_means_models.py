"""Pydantic models for N-way ANOVA model-adjusted mean graphs."""

from __future__ import annotations

from pydantic import BaseModel, Field, model_validator

from app.graphs.models import FigurePayload, GraphExportParams, GraphStyle, SignificanceBracket
from app.stats.n_way_anova_means_models import (
    NWayAnovaMeansFactor,
    NWayAnovaMeansParams,
)

__all__ = [
    "NWayAnovaMeansGraphExportRequest",
    "NWayAnovaMeansGraphParams",
    "NWayAnovaMeansGraphResult",
    "NWayAnovaMeansGraphSettingsResult",
    "NWayAnovaMeansGraphStyle",
]


def _default_analysis() -> NWayAnovaMeansParams:
    return NWayAnovaMeansParams(
        response_column=0,
        factor_columns=[1, 2],
        margins=[[0]],
        confidence_level=0.95,
        weights="proportional",
    )


class NWayAnovaMeansGraphStyle(GraphStyle):
    """Explicit style options for N-way ANOVA adjusted-mean graphs."""

    x_axis_title: str = Field(default="Levels", max_length=200)
    y_axis_title: str = Field(default="Adjusted mean", max_length=200)


class NWayAnovaMeansGraphParams(BaseModel):
    """Explicit options for an adjusted-mean graph built from N-way ANOVA means."""

    analysis: NWayAnovaMeansParams = Field(default_factory=_default_analysis)
    show_comparison_brackets: bool = False
    only_significant_brackets: bool = True
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    style: NWayAnovaMeansGraphStyle = Field(default_factory=NWayAnovaMeansGraphStyle)

    @model_validator(mode="after")
    def _validate_margin(self) -> NWayAnovaMeansGraphParams:
        if len(self.analysis.margins) != 1:
            raise ValueError("Adjusted-mean graphs require exactly one margin in analysis.margins.")
        return self


class NWayAnovaMeansGraphExportRequest(BaseModel):
    graph: NWayAnovaMeansGraphParams = Field(default_factory=NWayAnovaMeansGraphParams)
    export: GraphExportParams = Field(default_factory=GraphExportParams)


class NWayAnovaMeansGraphSettingsResult(BaseModel):
    table_id: int
    params: NWayAnovaMeansGraphParams
    saved: bool


class NWayAnovaMeansGraphResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: NWayAnovaMeansGraphParams
    response_title: str
    factors: list[NWayAnovaMeansFactor]
    margin_source: str
    categories: list[str]
    figure: FigurePayload
    brackets: list[SignificanceBracket] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
