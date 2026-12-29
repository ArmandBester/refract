"""Pydantic models for bubble plot graphs on Multiple variables tables."""

from __future__ import annotations

from pydantic import BaseModel, Field, model_validator

from app.graphs.models import FigurePayload, GraphColumnSpec, GraphExportParams, GraphStyle


class BubbleGraphStyle(GraphStyle):
    """Explicit style options for bubble plots."""

    x_axis_title: str = Field(default="X", max_length=200)
    y_axis_title: str = Field(default="Y", max_length=200)


class BubbleGraphParams(BaseModel):
    """Explicit options for a bubble plot built from table columns."""

    x_column: int = Field(default=0, ge=0)
    y_column: int = Field(default=1, ge=0)
    size_column: int | None = Field(default=None, ge=0)
    color_column: int | None = Field(default=None, ge=0)
    show_size_legend: bool = True
    style: BubbleGraphStyle = Field(default_factory=BubbleGraphStyle)

    @model_validator(mode="after")
    def _validate_distinct_columns(self) -> BubbleGraphParams:
        indices = [self.x_column, self.y_column]
        if self.size_column is not None:
            indices.append(self.size_column)
        if self.color_column is not None:
            indices.append(self.color_column)
        if len(set(indices)) != len(indices):
            raise ValueError("Bubble plot columns must be distinct.")
        return self


class BubbleGraphExportRequest(BaseModel):
    graph: BubbleGraphParams = Field(default_factory=BubbleGraphParams)
    export: GraphExportParams = Field(default_factory=GraphExportParams)


class BubbleGraphSettingsResult(BaseModel):
    table_id: int
    params: BubbleGraphParams
    saved: bool


class BubbleGraphInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[GraphColumnSpec]
    rows: list[list[str | None]]


class BubbleGraphResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: BubbleGraphParams
    x_column_index: int
    x_column_title: str
    y_column_index: int
    y_column_title: str
    figure: FigurePayload
    notes: list[str] = Field(default_factory=list)
