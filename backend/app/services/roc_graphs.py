from __future__ import annotations

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.graphs.export import RenderedGraphExport, render_graph_export
from app.graphs.models import GraphExportParams, GraphInputError
from app.graphs.roc import compute_roc_graph
from app.graphs.roc_models import (
    RocGraphParams,
    RocGraphResult,
    RocGraphSettingsResult,
)
from app.jobs.analysis_executor import AnalysisExecutor, validate_analysis_result
from app.models import DataTable
from app.stats.roc_models import RocResult

_SETTINGS_FIELD = "roc_graph_settings"


def _require_roc_table(table: DataTable) -> None:
    if table.kind not in {"column", "grouped"}:
        raise GraphInputError("ROC graphs are supported for Column and Grouped tables.")


def roc_graph_table(
    db: Session,
    executor: AnalysisExecutor,
    table: DataTable,
    params: RocGraphParams,
) -> RocGraphResult:
    """Build a ROC curve graph from the validated ROC analysis."""
    _require_roc_table(table)
    execution = executor.run(db, table, "roc", params.analysis)
    analysis = validate_analysis_result(RocResult, execution.result)
    return compute_roc_graph(analysis, params)


def export_roc_graph_table(
    db: Session,
    executor: AnalysisExecutor,
    table: DataTable,
    params: RocGraphParams,
    export_params: GraphExportParams,
) -> RenderedGraphExport:
    result = roc_graph_table(db, executor, table, params)
    return render_graph_export(
        result.figure,
        export_params,
        filename_stem=f"{table.name}-roc",
    )


def _stored_roc_settings(table: DataTable) -> RocGraphParams | None:
    raw = getattr(table, _SETTINGS_FIELD)
    if raw is None:
        return None
    try:
        return RocGraphParams.model_validate(raw)
    except ValidationError:
        return None


def get_roc_graph_settings(table: DataTable) -> RocGraphSettingsResult:
    _require_roc_table(table)
    saved = _stored_roc_settings(table)
    if saved is not None:
        return RocGraphSettingsResult(table_id=table.id, params=saved, saved=True)
    return RocGraphSettingsResult(
        table_id=table.id,
        params=RocGraphParams(),
        saved=False,
    )


def save_roc_graph_settings(
    db: Session, table: DataTable, params: RocGraphParams
) -> RocGraphSettingsResult:
    _require_roc_table(table)
    setattr(table, _SETTINGS_FIELD, params.model_dump(mode="json"))
    db.commit()
    db.refresh(table)
    return RocGraphSettingsResult(table_id=table.id, params=params, saved=True)


def clear_roc_graph_settings(db: Session, table: DataTable) -> RocGraphSettingsResult:
    _require_roc_table(table)
    setattr(table, _SETTINGS_FIELD, None)
    db.commit()
    db.refresh(table)
    return RocGraphSettingsResult(
        table_id=table.id,
        params=RocGraphParams(),
        saved=False,
    )


__all__ = [
    "clear_roc_graph_settings",
    "export_roc_graph_table",
    "get_roc_graph_settings",
    "roc_graph_table",
    "save_roc_graph_settings",
]
