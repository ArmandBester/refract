from __future__ import annotations

from fastapi import APIRouter, Body, Response

from app.api.deps import AnalysisExecutorDep, CurrentUser, DbDep
from app.api.graph_common import export_response, get_owned_table, graph_errors
from app.graphs.auc_models import (
    AucGraphExportRequest,
    AucGraphParams,
    AucGraphResult,
    AucGraphSettingsResult,
)
from app.services import auc_graphs as graph_service

router = APIRouter(tags=["graphs"])


@router.post(
    "/api/tables/{table_id}/graphs/auc",
    response_model=AucGraphResult,
)
def auc_graph(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: AucGraphParams | None = Body(default=None),
) -> AucGraphResult:
    table = get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else AucGraphParams()
    with graph_errors():
        return graph_service.auc_graph_table(db, executor, table, resolved)


@router.post("/api/tables/{table_id}/graphs/auc/export")
def export_auc_graph(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    payload: AucGraphExportRequest | None = Body(default=None),
) -> Response:
    table = get_owned_table(current_user, db, table_id)
    resolved = payload if payload is not None else AucGraphExportRequest()
    with graph_errors():
        rendered = graph_service.export_auc_graph_table(
            db, executor, table, resolved.graph, resolved.export
        )
    return export_response(rendered)


@router.get(
    "/api/tables/{table_id}/graphs/auc/settings",
    response_model=AucGraphSettingsResult,
)
def get_auc_graph_settings(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
) -> AucGraphSettingsResult:
    table = get_owned_table(current_user, db, table_id)
    with graph_errors():
        return graph_service.get_auc_graph_settings(table)


@router.put(
    "/api/tables/{table_id}/graphs/auc/settings",
    response_model=AucGraphSettingsResult,
)
def save_auc_graph_settings(
    table_id: int,
    payload: AucGraphParams,
    current_user: CurrentUser,
    db: DbDep,
) -> AucGraphSettingsResult:
    table = get_owned_table(current_user, db, table_id)
    with graph_errors():
        return graph_service.save_auc_graph_settings(db, table, payload)


@router.delete(
    "/api/tables/{table_id}/graphs/auc/settings",
    response_model=AucGraphSettingsResult,
)
def clear_auc_graph_settings(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
) -> AucGraphSettingsResult:
    table = get_owned_table(current_user, db, table_id)
    with graph_errors():
        return graph_service.clear_auc_graph_settings(db, table)