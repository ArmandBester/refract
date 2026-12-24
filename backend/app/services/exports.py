"""Shared export models and CSV rendering for analysis figures and diagnostic tables."""

from __future__ import annotations

import csv
import io
import json
import math
from dataclasses import dataclass

from pydantic import BaseModel, Field, field_validator, model_validator

from app.graphs.export import safe_filename_part
from app.graphs.models import FigurePayload, GraphExportParams

__all__ = [
    "AnalysisFigureExportRequest",
    "AnalysisTableExportRequest",
    "MAX_TABLE_COLUMNS",
    "MAX_TABLE_ROWS",
    "RenderedTableExport",
    "TableExportValue",
    "export_file_headers",
    "render_table_export",
]

MAX_TABLE_COLUMNS = 100
MAX_TABLE_ROWS = 10_000
MAX_COLUMN_CHARS = 200
MAX_CELL_CHARS = 10_000

TableExportValue = str | int | float | bool | None


class AnalysisFigureExportRequest(BaseModel):
    figure: FigurePayload
    export: GraphExportParams = Field(default_factory=GraphExportParams)
    filename_stem: str = Field(min_length=1, max_length=120)


class AnalysisTableExportRequest(BaseModel):
    filename_stem: str = Field(min_length=1, max_length=120)
    columns: list[str] = Field(min_length=1, max_length=MAX_TABLE_COLUMNS)
    rows: list[list[TableExportValue]] = Field(max_length=MAX_TABLE_ROWS)

    @field_validator("columns")
    @classmethod
    def _validate_columns(cls, columns: list[str]) -> list[str]:
        for column in columns:
            if not column.strip():
                raise ValueError("Column headers must not be empty.")
            if len(column) > MAX_COLUMN_CHARS:
                raise ValueError(f"Column headers must not exceed {MAX_COLUMN_CHARS} characters.")
        return columns

    @model_validator(mode="after")
    def _validate_rows(self) -> AnalysisTableExportRequest:
        for row_index, row in enumerate(self.rows):
            if len(row) != len(self.columns):
                raise ValueError(
                    f"Row {row_index + 1} has {len(row)} cells; expected {len(self.columns)}."
                )
            for value in row:
                if isinstance(value, str) and len(value) > MAX_CELL_CHARS:
                    raise ValueError(f"Cells must not exceed {MAX_CELL_CHARS} characters.")
                if isinstance(value, float) and not math.isfinite(value):
                    raise ValueError("Numeric cells must be finite.")
        return self


@dataclass(frozen=True)
class RenderedTableExport:
    content: bytes
    media_type: str
    filename: str


def export_file_headers(
    filename: str, export_params: GraphExportParams | None = None
) -> dict[str, str]:
    headers = {
        "Content-Disposition": f'attachment; filename="{filename}"',
        "Cache-Control": "no-store",
    }
    if export_params is not None:
        headers["X-Refract-Export-Params"] = json.dumps(
            export_params.model_dump(mode="json"), separators=(",", ":")
        )
    return headers


def _format_cell(value: TableExportValue) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    if value.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")):
        return f"'{value}"
    return value


def render_table_export(request: AnalysisTableExportRequest) -> RenderedTableExport:
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\r\n")
    writer.writerow(request.columns)
    for row in request.rows:
        writer.writerow([_format_cell(value) for value in row])
    return RenderedTableExport(
        content=stream.getvalue().encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        filename=f"{safe_filename_part(request.filename_stem)}.csv",
    )
