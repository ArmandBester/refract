from __future__ import annotations

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.graphs.bland_altman import compute_bland_altman_graph
from app.graphs.bland_altman_models import (
    BlandAltmanGraphParams,
    BlandAltmanGraphResult,
    BlandAltmanGraphSettingsResult,
)
from app.graphs.export import RenderedGraphExport, render_graph_export
from app.graphs.models import GraphExportParams, GraphInputError
from app.jobs.analysis_executor import AnalysisExecutor, validate_analysis_result
from app.models import DataTable
from app.stats.bland_altman_models import BlandAltmanResult


def _require_bland_altman_table(table: DataTable) -> None:
    if table.kind != "xy":
        raise GraphInputError("Bland-Altman graphs are supported for XY tables.")


def bland_altman_graph_table(
    db: Session,
    executor: AnalysisExecutor,
    table: DataTable,
    params: BlandAltmanGraphParams,
) -> BlandAltmanGraphResult:
    """Build a Bland-Altman graph from the validated agreement analysis."""
    _require_bland_altman_table(table)
    execution = executor.run(db, table, "bland-altman", params.analysis)
    analysis = validate_analysis_result(BlandAltmanResult, execution.result)
    return compute_bland_altman_graph(analysis, params)


def export_bland_altman_graph_table(
    db: Session,
    executor: AnalysisExecutor,
    table: DataTable,
    params: BlandAltmanGraphParams,
    export_params: GraphExportParams,
) -> RenderedGraphExport:
    result = bland_altman_graph_table(db, executor, table, params)
    return render_graph_export(
        result.figure,
        export_params,
        filename_stem=f"{table.name}-bland-altman",
    )


def _stored_bland_altman_settings(table: DataTable) -> BlandAltmanGraphParams | None:
    if table.bland_altman_graph_settings is None:
        return None
    try:
        return BlandAltmanGraphParams.model_validate(table.bland_altman_graph_settings)
    except ValidationError:
        return None


def get_bland_altman_graph_settings(table: DataTable) -> BlandAltmanGraphSettingsResult:
    _require_bland_altman_table(table)
    saved = _stored_bland_altman_settings(table)
    if saved is not None:
        return BlandAltmanGraphSettingsResult(table_id=table.id, params=saved, saved=True)
    return BlandAltmanGraphSettingsResult(
        table_id=table.id,
        params=BlandAltmanGraphParams(),
        saved=False,
    )


def save_bland_altman_graph_settings(
    db: Session, table: DataTable, params: BlandAltmanGraphParams
) -> BlandAltmanGraphSettingsResult:
    _require_bland_altman_table(table)
    table.bland_altman_graph_settings = params.model_dump(mode="json")
    db.commit()
    db.refresh(table)
    return BlandAltmanGraphSettingsResult(table_id=table.id, params=params, saved=True)


def clear_bland_altman_graph_settings(
    db: Session, table: DataTable
) -> BlandAltmanGraphSettingsResult:
    _require_bland_altman_table(table)
    table.bland_altman_graph_settings = None
    db.commit()
    db.refresh(table)
    return BlandAltmanGraphSettingsResult(
        table_id=table.id,
        params=BlandAltmanGraphParams(),
        saved=False,
    )


__all__ = [
    "bland_altman_graph_table",
    "clear_bland_altman_graph_settings",
    "export_bland_altman_graph_table",
    "get_bland_altman_graph_settings",
    "save_bland_altman_graph_settings",
]
