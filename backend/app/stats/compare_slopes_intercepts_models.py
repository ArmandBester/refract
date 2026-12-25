"""Pydantic models for comparing slopes and intercepts of two lines."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.stats.common import AssumptionCheck, ResidualDiagnostics


class CompareSlopesInterceptsInputError(ValueError):
    """Raised when a table cannot be used for the slope and intercept comparison."""


class CompareSlopesInterceptsParams(BaseModel):
    alpha: float = Field(default=0.05, gt=0.0, lt=1.0)


class CompareSlopesInterceptsColumn(BaseModel):
    title: str
    role: str = "value"


class CompareSlopesInterceptsInput(BaseModel):
    table_id: int
    table_name: str
    kind: str
    columns: list[CompareSlopesInterceptsColumn]
    rows: list[list[str | None]]


class CompareSlopesInterceptsLine(BaseModel):
    column_index: int
    title: str
    n_pairs: int
    missing_pairs: int
    non_numeric_pairs: int
    available: bool
    slope: float | None = None
    intercept: float | None = None
    residual_degrees_of_freedom: int | None = None
    note: str | None = None
    diagnostics: ResidualDiagnostics


class CompareSlopesInterceptsParallelLine(BaseModel):
    title: str
    intercept: float


class CompareSlopesInterceptsParallelFit(BaseModel):
    available: bool
    common_slope: float | None = None
    intercepts: list[CompareSlopesInterceptsParallelLine] = Field(default_factory=list)
    note: str | None = None


class RegressionComparisonTest(BaseModel):
    available: bool
    f_statistic: float | None = None
    df1: int | None = None
    df2: int | None = None
    p_value: float | None = None
    full_residual_sum_of_squares: float | None = None
    reduced_residual_sum_of_squares: float | None = None
    note: str | None = None


class CompareSlopesInterceptsResult(BaseModel):
    table_id: int
    table_name: str
    kind: str
    params: CompareSlopesInterceptsParams
    x_column_index: int
    x_column_title: str
    lines: list[CompareSlopesInterceptsLine]
    parallel_fit: CompareSlopesInterceptsParallelFit
    slope_test: RegressionComparisonTest
    intercept_test: RegressionComparisonTest
    checks: list[AssumptionCheck]
    summary: str


__all__ = [
    "CompareSlopesInterceptsColumn",
    "CompareSlopesInterceptsInput",
    "CompareSlopesInterceptsInputError",
    "CompareSlopesInterceptsLine",
    "CompareSlopesInterceptsParallelFit",
    "CompareSlopesInterceptsParallelLine",
    "CompareSlopesInterceptsParams",
    "CompareSlopesInterceptsResult",
    "RegressionComparisonTest",
]
