"""Pydantic models for N-way ANOVA model-adjusted mean graphs."""

from __future__ import annotations

from pydantic import BaseModel, Field, model_validator

from app.graphs.models import FigurePayload, GraphExportParams, GraphStyle, SignificanceBracket
from app.stats.n_way_anova_comparisons_models import NWayAnovaComparisonRequest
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
    bracket_by: list[int] = Field(default_factory=list)
    only_significant_brackets: bool = True
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)
    style: NWayAnovaMeansGraphStyle = Field(default_factory=NWayAnovaMeansGraphStyle)

    @model_validator(mode="after")
    def _validate_margin(self) -> NWayAnovaMeansGraphParams:
        if len(self.analysis.margins) != 1:
            raise ValueError("Adjusted-mean graphs require exactly one margin in analysis.margins.")
        if self.bracket_by:
            plotted = self.analysis.margins[0]
            if any(position not in plotted for position in self.bracket_by):
                raise ValueError("bracket_by factors must be in analysis.margins[0].")
            if any(
                self.bracket_by[index] >= self.bracket_by[index + 1]
                for index in range(len(self.bracket_by) - 1)
            ):
                raise ValueError(
                    "bracket_by factor indices must be in increasing order without repeats."
                )
            if len(self.bracket_by) >= len(plotted):
                raise ValueError("bracket_by must leave at least one margin factor to compare.")
        return self

    def comparison_request(self) -> NWayAnovaComparisonRequest:
        """Return the single comparisons request that backs the brackets."""
        plotted_margin = self.analysis.margins[0]
        return NWayAnovaComparisonRequest(
            margin=[position for position in plotted_margin if position not in self.bracket_by],
            by=list(self.bracket_by),
        )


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
