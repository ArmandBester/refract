from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_serializer


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    created_at: datetime


class AuthMeResponse(BaseModel):
    mode: str
    user: UserOut


class RegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=150, pattern=r"^[A-Za-z0-9_.-]+$")
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=150)
    password: str = Field(min_length=1, max_length=128)


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=5000)


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)


class ProjectBundleImportRequest(BaseModel):
    content_base64: str = Field(min_length=1, max_length=70_000_000)
    dry_run: bool = False


class ProjectBundleValidationResult(BaseModel):
    valid: bool
    project_name: str
    table_count: int
    equation_count: int
    analysis_count: int
    layout_count: int


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str
    created_at: datetime
    updated_at: datetime


class HealthResponse(BaseModel):
    status: str
    auth_mode: str
    database: str


TableKind = Literal[
    "column", "xy", "grouped", "contingency", "survival", "parts_of_whole", "multiple_variables"
]
TableEntryMode = Literal["raw", "summary"]
SummarySdKind = Literal["sd", "sem"]
ColumnRole = Literal["x", "y", "value", "label", "time", "event", "group", "covariate"]
DelimiterChoice = Literal["auto", ",", "\t", ";"]
CellValue = Annotated[str, StringConstraints(max_length=5000)] | None


class ColumnSpec(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    role: ColumnRole
    group: str | None = Field(default=None, max_length=200)
    formula: str | None = Field(default=None, max_length=1000)

    @model_serializer(mode="plain")
    def _serialize(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "title": self.title,
            "role": self.role,
            "group": self.group,
        }
        if self.formula is not None:
            data["formula"] = self.formula
        return data


class TableCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    kind: TableKind
    entry_mode: TableEntryMode = "raw"
    summary_sd_kind: SummarySdKind | None = None
    row_count: int | None = Field(default=None, ge=0, le=10_000)
    columns: list[ColumnSpec] | None = Field(default=None, min_length=1, max_length=500)


TableSubsetOperator = Literal[
    "equals",
    "not_equals",
    "less_than",
    "less_than_or_equal",
    "greater_than",
    "greater_than_or_equal",
    "contains",
]


class TableRowSelection(BaseModel):
    mode: Literal["all", "range", "indices"]
    row_start: int | None = Field(default=None, ge=0)
    row_end: int | None = Field(default=None, ge=0)
    row_indices: list[int] | None = Field(default=None, max_length=10_000)


class TableSubsetCondition(BaseModel):
    column_index: int = Field(ge=0)
    operator: TableSubsetOperator
    value: str = Field(min_length=1, max_length=5000)


class TableSubsetRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    column_indices: list[int] = Field(min_length=1, max_length=500)
    row_selection: TableRowSelection
    conditions: list[TableSubsetCondition] = Field(max_length=500)


class TableReshapeColumn(BaseModel):
    source_column_index: int = Field(ge=0)
    title: str = Field(min_length=1, max_length=200)
    role: ColumnRole
    group: str | None = Field(default=None, max_length=200)


class TableReshapeRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    target_kind: TableKind
    columns: list[TableReshapeColumn] = Field(min_length=1, max_length=500)


class WideToLongValueColumn(BaseModel):
    source_column_index: int = Field(ge=0)
    label: str = Field(min_length=1, max_length=200)


class TableWideToLongRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    key_column_indices: list[int] = Field(max_length=500)
    value_columns: list[WideToLongValueColumn] = Field(min_length=1, max_length=500)
    name_column_title: str = Field(min_length=1, max_length=200)
    value_column_title: str = Field(min_length=1, max_length=200)


class TableLongToWideRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    key_column_indices: list[int] = Field(max_length=500)
    name_column_index: int = Field(ge=0)
    value_column_index: int = Field(ge=0)


class TableUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    entry_mode: TableEntryMode | None = None
    summary_sd_kind: SummarySdKind | None = None
    columns: list[ColumnSpec] | None = Field(default=None, min_length=1, max_length=500)
    rows: list[list[CellValue]] | None = Field(default=None, max_length=10_000)


class CellUpdate(BaseModel):
    row: int = Field(ge=0)
    col: int = Field(ge=0)
    value: CellValue


class CellsUpdateRequest(BaseModel):
    updates: list[CellUpdate] = Field(min_length=1, max_length=50_000)


class CellBatchResult(BaseModel):
    applied: int
    updated_at: datetime


class TableImportRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    kind: TableKind
    entry_mode: TableEntryMode = "raw"
    summary_sd_kind: SummarySdKind | None = None
    csv_text: str = Field(min_length=1, max_length=5_000_000)
    has_header: bool = True
    delimiter: DelimiterChoice = "auto"
    columns: list[ColumnSpec] | None = Field(default=None, min_length=1, max_length=500)
    column_overrides: list[ColumnSpec] | None = Field(default=None, min_length=1, max_length=500)
    overrides: list[ColumnSpec] | None = Field(default=None, min_length=1, max_length=500)
    column_roles: list[ColumnRole] | None = Field(default=None, min_length=1, max_length=500)
    column_titles: list[str] | None = Field(default=None, min_length=1, max_length=500)

class TableImportPreviewRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    content_base64: str = Field(min_length=1, max_length=7_000_000)
    has_header: bool = True
    delimiter: DelimiterChoice = "auto"


class ColumnInferenceOut(BaseModel):
    index: int
    title: str
    is_numeric: bool
    non_null_count: int
    distinct_count: int


class TableImportPreviewResponse(BaseModel):
    filename: str
    titles: list[str]
    rows: list[list[str | None]]
    inferred: list[ColumnInferenceOut]


class TableImportFileRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    kind: TableKind
    entry_mode: TableEntryMode = "raw"
    summary_sd_kind: SummarySdKind | None = None
    filename: str = Field(min_length=1, max_length=255)
    content_base64: str = Field(min_length=1, max_length=7_000_000)
    has_header: bool = True
    delimiter: DelimiterChoice = "auto"
    columns: list[ColumnSpec] | None = Field(default=None, min_length=1, max_length=500)
    column_overrides: list[ColumnSpec] | None = Field(default=None, min_length=1, max_length=500)
    overrides: list[ColumnSpec] | None = Field(default=None, min_length=1, max_length=500)
    column_roles: list[ColumnRole] | None = Field(default=None, min_length=1, max_length=500)
    column_titles: list[str] | None = Field(default=None, min_length=1, max_length=500)


class TableSummaryOut(BaseModel):
    id: int
    project_id: int
    name: str
    kind: str
    entry_mode: str
    summary_sd_kind: str | None = None
    column_count: int
    row_count: int
    created_at: datetime
    updated_at: datetime


class TableOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    name: str
    kind: str
    entry_mode: str
    summary_sd_kind: str | None = None
    columns: list[ColumnSpec]
    rows: list[list[CellValue]]
    created_at: datetime
    updated_at: datetime


class SavedCustomEquationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    expression: str
    parameters: list[str] = Field(min_length=1, max_length=8)


class SavedCustomEquationUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    expression: str | None = None
    parameters: list[str] | None = Field(default=None, min_length=1, max_length=8)


class SavedCustomEquationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    name: str
    expression: str
    parameters: list[str]
    created_at: datetime
    updated_at: datetime


class SavedAnalysisCreate(BaseModel):
    analysis_key: str = Field(min_length=1, max_length=64)
    title: str | None = Field(default=None, min_length=1, max_length=200)
    params: dict[str, Any]
    pinned: bool = False


class SavedAnalysisUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    pinned: bool | None = None


class SavedAnalysisSummaryOut(BaseModel):
    id: int
    table_id: int
    analysis_key: str
    analysis_label: str
    title: str
    summary: str
    pinned: bool
    stale: bool
    pinned_at: datetime | None
    created_at: datetime
    updated_at: datetime


class SavedAnalysisDetailOut(SavedAnalysisSummaryOut):
    params: dict[str, Any]
    result: dict[str, Any]


class SavedAnalysisRecomputeItemOut(BaseModel):
    id: int
    title: str
    analysis_key: str
    analysis_label: str
    status: Literal["recomputed", "failed", "skipped"]
    stale: bool
    changed: bool
    changed_sections: list[str]
    previous_summary: str
    summary: str
    error: str | None
    skip_reason: Literal["changed", "deleted"] | None = None


class SavedAnalysisRecomputeJobOut(BaseModel):
    table_id: int
    status: Literal["running", "completed", "failed", "cancelled"]
    total_stale: int
    processed: int
    recomputed: int
    failed: int
    skipped: int
    changed: int
    undo_available: bool
    cancel_requested: bool
    items: list[SavedAnalysisRecomputeItemOut]
    error: str | None


class SavedAnalysisRecomputeUndoOut(BaseModel):
    table_id: int
    restored: int
    skipped: int


class LayoutPanel(BaseModel):
    row: int = Field(ge=0)
    col: int = Field(ge=0)
    rowspan: int = Field(default=1, ge=1, le=6)
    colspan: int = Field(default=1, ge=1, le=6)
    table_id: int = Field(ge=1)
    graph_family: str = Field(min_length=1, max_length=64)


class LayoutSpec(BaseModel):
    rows: int = Field(ge=1, le=6)
    columns: int = Field(ge=1, le=6)
    panels: list[LayoutPanel] = Field(default_factory=list, max_length=36)


class LayoutCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    spec: LayoutSpec


class LayoutUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    spec: LayoutSpec | None = None


class LayoutOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    name: str
    spec: LayoutSpec
    created_at: datetime
    updated_at: datetime
