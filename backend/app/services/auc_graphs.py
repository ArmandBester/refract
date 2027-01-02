from __future__ import annotations

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.graphs.auc import compute_auc_graph
from app.graphs.auc_models import (
    AucGraphParams,
    AucGraphResult,
    AucGraphSettingsResult,
)
from app.graphs.export import RenderedGraphExport, render_graph_export
from app.graphs.models import GraphExportParams, GraphInputError
from app.jobs.analysis_executor import AnalysisExecutor, validate_analysis_result
from app.models import DataTable
from app.stats.area_under_curve_models import AreaUnderCurveResult

__all__ = [
    "auc_graph_table",
    "export_auc_graph_table",
    "get_auc_graph_settings",
    "save_auc_graph_settings",
    "clear_auc_graph_settings",
]


def _require_auc_table(table: DataTable) -> None:
    if table.kind != "xy":
        raise GraphInputError("AUC graphs are supported for XY tables.")


def auc_graph_table(
    db: Session,
    executor: AnalysisExecutor,
    table: DataTable,
    params: AucGraphParams,
) -> AucGraphResult:
    _require_auc_table(table)
    execution = executor.run(db, table, "area-under-curve", params.analysis)
    analysis = validate_analysis_result(AreaUnderCurveResult, execution.result)
    return compute_auc_graph(analysis, params)


def export_auc_graph_table(
    db: Session,
    executor: AnalysisExecutor,
    table: DataTable,
    params: AucGraphParams,
    export_params: GraphExportParams,
) -> RenderedGraphExport:
    result = auc_graph_table(db, executor, table, params)
    return render_graph_export(
        result.figure,
        export_params,
        filename_stem=f"{table.name}-auc",
    )


def _stored_auc_settings(table: DataTable) -> AucGraphParams | None:
    if getattr(table, "auc_graph_settings", None) is None:
        return None
    try:
        return AucGraphParams.model_validate(table.auc_graph_settings)
    except ValidationError:
        return None


def get_auc_graph_settings(table: DataTable) -> AucGraphSettingsResult:
    _require_auc_table(table)
    saved = _stored_auc_settings(table)
    if saved is not None:
        return AucGraphSettingsResult(table_id=table.id, params=saved, saved=True)
    return AucGraphSettingsResult(
        table_id=table.id, params=AucGraphParams(), saved=False
    )


def save_auc_graph_settings(
    db: Session, table: DataTable, params: AucGraphParams
) -> AucGraphSettingsResult:
    _require_auc_table(table)
    table.auc_graph_settings = params.model_dump(mode="json")
    db.commit()
    db.refresh(table)
    return AucGraphSettingsResult(table_id=table.id, params=params, saved=True)


def clear_auc_graph_settings(db: Session, table: DataTable) -> AucGraphSettingsResult:
    _require_auc_table(table)
    table.auc_graph_settings = None
    db.commit()
    db.refresh(table)
    return AucGraphSettingsResult(
        table_id=table.id, params=AucGraphParams(), saved=False
    )