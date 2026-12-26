from __future__ import annotations

from sqlalchemy.orm import Session

from app.graphs.export import RenderedGraphExport, render_graph_export
from app.graphs.models import GraphExportParams, GraphInputError
from app.graphs.survival import compute_survival_graph
from app.graphs.survival_models import (
    SurvivalGraphParams,
    SurvivalGraphResult,
    SurvivalGraphSettingsResult,
)
from app.jobs.analysis_executor import AnalysisExecutor, validate_analysis_result
from app.models import DataTable
from app.services.graphs import (
    clear_graph_settings,
    store_graph_settings,
    stored_graph_settings,
)
from app.stats.survival import SurvivalParams
from app.stats.survival_models import SurvivalResult


def _require_survival_table(table: DataTable) -> None:
    if table.kind != "survival":
        raise GraphInputError("Survival graphs are supported for Survival tables.")


def survival_graph_table(
    db: Session,
    executor: AnalysisExecutor,
    table: DataTable,
    params: SurvivalGraphParams,
) -> SurvivalGraphResult:
    """Build the Kaplan-Meier graph from the validated survival analysis."""
    _require_survival_table(table)
    analysis_params = SurvivalParams(confidence_level=params.confidence_level)
    execution = executor.run(db, table, "survival", analysis_params)
    analysis = validate_analysis_result(SurvivalResult, execution.result)
    return compute_survival_graph(analysis, params)


def export_survival_graph_table(
    db: Session,
    executor: AnalysisExecutor,
    table: DataTable,
    params: SurvivalGraphParams,
    export_params: GraphExportParams,
) -> RenderedGraphExport:
    result = survival_graph_table(db, executor, table, params)
    return render_graph_export(
        result.figure,
        export_params,
        filename_stem=f"{table.name}-survival",
    )


def get_survival_graph_settings(table: DataTable) -> SurvivalGraphSettingsResult:
    _require_survival_table(table)
    saved = stored_graph_settings(table, SurvivalGraphParams)
    if saved is not None:
        return SurvivalGraphSettingsResult(table_id=table.id, params=saved, saved=True)
    return SurvivalGraphSettingsResult(
        table_id=table.id,
        params=SurvivalGraphParams(),
        saved=False,
    )


def save_survival_graph_settings(
    db: Session, table: DataTable, params: SurvivalGraphParams
) -> SurvivalGraphSettingsResult:
    _require_survival_table(table)
    store_graph_settings(db, table, params)
    return SurvivalGraphSettingsResult(table_id=table.id, params=params, saved=True)


def clear_survival_graph_settings(db: Session, table: DataTable) -> SurvivalGraphSettingsResult:
    _require_survival_table(table)
    clear_graph_settings(db, table)
    return SurvivalGraphSettingsResult(
        table_id=table.id,
        params=SurvivalGraphParams(),
        saved=False,
    )


__all__ = [
    "clear_survival_graph_settings",
    "export_survival_graph_table",
    "get_survival_graph_settings",
    "save_survival_graph_settings",
    "survival_graph_table",
]
