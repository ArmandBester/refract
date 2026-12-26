from __future__ import annotations

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.graphs.contingency import compute_contingency_graph
from app.graphs.contingency_models import (
    ContingencyGraphParams,
    ContingencyGraphResult,
    ContingencyGraphSettingsResult,
)
from app.graphs.export import RenderedGraphExport, render_graph_export
from app.graphs.models import GraphExportParams, GraphInputError
from app.models import DataTable
from app.services.analyses import table_to_contingency_input


def _require_contingency_table(table: DataTable) -> None:
    if table.kind != "contingency":
        raise GraphInputError("Contingency graphs are supported for Contingency tables.")


def contingency_graph_table(
    table: DataTable, params: ContingencyGraphParams
) -> ContingencyGraphResult:
    """Build the contingency count graph from a table snapshot."""
    _require_contingency_table(table)
    data = table_to_contingency_input(table)
    return compute_contingency_graph(data, params)


def export_contingency_graph_table(
    table: DataTable,
    params: ContingencyGraphParams,
    export_params: GraphExportParams,
) -> RenderedGraphExport:
    result = contingency_graph_table(table, params)
    return render_graph_export(
        result.figure,
        export_params,
        filename_stem=f"{table.name}-contingency",
    )


def _stored_contingency_settings(table: DataTable) -> ContingencyGraphParams | None:
    if table.graph_settings is None:
        return None
    try:
        return ContingencyGraphParams.model_validate(table.graph_settings)
    except ValidationError:
        return None


def get_contingency_graph_settings(table: DataTable) -> ContingencyGraphSettingsResult:
    _require_contingency_table(table)
    saved = _stored_contingency_settings(table)
    if saved is not None:
        return ContingencyGraphSettingsResult(table_id=table.id, params=saved, saved=True)
    return ContingencyGraphSettingsResult(
        table_id=table.id,
        params=ContingencyGraphParams(),
        saved=False,
    )


def save_contingency_graph_settings(
    db: Session, table: DataTable, params: ContingencyGraphParams
) -> ContingencyGraphSettingsResult:
    _require_contingency_table(table)
    table.graph_settings = params.model_dump(mode="json")
    db.commit()
    db.refresh(table)
    return ContingencyGraphSettingsResult(table_id=table.id, params=params, saved=True)


def clear_contingency_graph_settings(
    db: Session, table: DataTable
) -> ContingencyGraphSettingsResult:
    _require_contingency_table(table)
    table.graph_settings = None
    db.commit()
    db.refresh(table)
    return ContingencyGraphSettingsResult(
        table_id=table.id,
        params=ContingencyGraphParams(),
        saved=False,
    )


__all__ = [
    "clear_contingency_graph_settings",
    "contingency_graph_table",
    "export_contingency_graph_table",
    "get_contingency_graph_settings",
    "save_contingency_graph_settings",
]
