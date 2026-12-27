from __future__ import annotations

from sqlalchemy.orm import Session

from app.graphs.export import RenderedGraphExport, render_graph_export
from app.graphs.models import GraphExportParams, GraphInputError
from app.graphs.pie import compute_pie_graph
from app.graphs.pie_models import (
    PieGraphParams,
    PieGraphResult,
    PieGraphSettingsResult,
)
from app.jobs.analysis_executor import AnalysisExecutor, validate_analysis_result
from app.models import DataTable
from app.services.graphs import (
    clear_graph_settings,
    store_graph_settings,
    stored_graph_settings,
)
from app.stats.parts_of_whole import PartsOfWholeParams
from app.stats.parts_of_whole_models import PartsOfWholeResult


def _require_parts_of_whole_table(table: DataTable) -> None:
    if table.kind != "parts_of_whole":
        raise GraphInputError("Pie graphs are supported for Parts-of-whole tables.")


def pie_graph_table(
    db: Session,
    executor: AnalysisExecutor,
    table: DataTable,
    params: PieGraphParams,
) -> PieGraphResult:
    """Build a pie or donut graph from the validated parts-of-whole analysis."""
    _require_parts_of_whole_table(table)
    execution = executor.run(db, table, "parts-of-whole", PartsOfWholeParams())
    analysis = validate_analysis_result(PartsOfWholeResult, execution.result)
    return compute_pie_graph(analysis, params)


def export_pie_graph_table(
    db: Session,
    executor: AnalysisExecutor,
    table: DataTable,
    params: PieGraphParams,
    export_params: GraphExportParams,
) -> RenderedGraphExport:
    result = pie_graph_table(db, executor, table, params)
    return render_graph_export(
        result.figure,
        export_params,
        filename_stem=f"{table.name}-pie",
    )


def get_pie_graph_settings(table: DataTable) -> PieGraphSettingsResult:
    _require_parts_of_whole_table(table)
    saved = stored_graph_settings(table, PieGraphParams)
    if saved is not None:
        return PieGraphSettingsResult(table_id=table.id, params=saved, saved=True)
    return PieGraphSettingsResult(
        table_id=table.id,
        params=PieGraphParams(),
        saved=False,
    )


def save_pie_graph_settings(
    db: Session, table: DataTable, params: PieGraphParams
) -> PieGraphSettingsResult:
    _require_parts_of_whole_table(table)
    store_graph_settings(db, table, params)
    return PieGraphSettingsResult(table_id=table.id, params=params, saved=True)


def clear_pie_graph_settings(db: Session, table: DataTable) -> PieGraphSettingsResult:
    _require_parts_of_whole_table(table)
    clear_graph_settings(db, table)
    return PieGraphSettingsResult(
        table_id=table.id,
        params=PieGraphParams(),
        saved=False,
    )


__all__ = [
    "clear_pie_graph_settings",
    "export_pie_graph_table",
    "get_pie_graph_settings",
    "pie_graph_table",
    "save_pie_graph_settings",
]
