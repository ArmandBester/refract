from __future__ import annotations

from fastapi import APIRouter, Body, Response

from app.api.deps import AnalysisExecutorDep, CurrentUser, DbDep
from app.api.graph_common import export_response, get_owned_table, graph_errors
from app.graphs.roc_models import (
    RocGraphExportRequest,
    RocGraphParams,
    RocGraphResult,
    RocGraphSettingsResult,
)
from app.services import roc_graphs as graph_service

router = APIRouter(tags=["graphs"])


@router.post(
    "/api/tables/{table_id}/graphs/roc",
    response_model=RocGraphResult,
)
def roc_graph(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: RocGraphParams | None = Body(default=None),
) -> RocGraphResult:
    table = get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else RocGraphParams()
    with graph_errors():
        return graph_service.roc_graph_table(db, executor, table, resolved)


@router.post("/api/tables/{table_id}/graphs/roc/export")
def export_roc_graph(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    payload: RocGraphExportRequest | None = Body(default=None),
) -> Response:
    table = get_owned_table(current_user, db, table_id)
    resolved = payload if payload is not None else RocGraphExportRequest()
    with graph_errors():
        rendered = graph_service.export_roc_graph_table(
            db, executor, table, resolved.graph, resolved.export
        )
    return export_response(rendered)


@router.get(
    "/api/tables/{table_id}/graphs/roc/settings",
    response_model=RocGraphSettingsResult,
)
def get_roc_graph_settings(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
) -> RocGraphSettingsResult:
    table = get_owned_table(current_user, db, table_id)
    with graph_errors():
        return graph_service.get_roc_graph_settings(table)


@router.put(
    "/api/tables/{table_id}/graphs/roc/settings",
    response_model=RocGraphSettingsResult,
)
def save_roc_graph_settings(
    table_id: int,
    payload: RocGraphParams,
    current_user: CurrentUser,
    db: DbDep,
) -> RocGraphSettingsResult:
    table = get_owned_table(current_user, db, table_id)
    with graph_errors():
        return graph_service.save_roc_graph_settings(db, table, payload)


@router.delete(
    "/api/tables/{table_id}/graphs/roc/settings",
    response_model=RocGraphSettingsResult,
)
def clear_roc_graph_settings(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
) -> RocGraphSettingsResult:
    table = get_owned_table(current_user, db, table_id)
    with graph_errors():
        return graph_service.clear_roc_graph_settings(db, table)
