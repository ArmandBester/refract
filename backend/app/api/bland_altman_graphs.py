from __future__ import annotations

from fastapi import APIRouter, Body, Response

from app.api.deps import AnalysisExecutorDep, CurrentUser, DbDep
from app.api.graph_common import export_response, get_owned_table, graph_errors
from app.graphs.bland_altman_models import (
    BlandAltmanGraphExportRequest,
    BlandAltmanGraphParams,
    BlandAltmanGraphResult,
    BlandAltmanGraphSettingsResult,
)
from app.services import bland_altman_graphs as graph_service

router = APIRouter(tags=["graphs"])


@router.post(
    "/api/tables/{table_id}/graphs/bland-altman",
    response_model=BlandAltmanGraphResult,
)
def bland_altman_graph(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: BlandAltmanGraphParams | None = Body(default=None),
) -> BlandAltmanGraphResult:
    table = get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else BlandAltmanGraphParams()
    with graph_errors():
        return graph_service.bland_altman_graph_table(db, executor, table, resolved)


@router.post("/api/tables/{table_id}/graphs/bland-altman/export")
def export_bland_altman_graph(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    payload: BlandAltmanGraphExportRequest | None = Body(default=None),
) -> Response:
    table = get_owned_table(current_user, db, table_id)
    resolved = payload if payload is not None else BlandAltmanGraphExportRequest()
    with graph_errors():
        rendered = graph_service.export_bland_altman_graph_table(
            db, executor, table, resolved.graph, resolved.export
        )
    return export_response(rendered)


@router.get(
    "/api/tables/{table_id}/graphs/bland-altman/settings",
    response_model=BlandAltmanGraphSettingsResult,
)
def get_bland_altman_graph_settings(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
) -> BlandAltmanGraphSettingsResult:
    table = get_owned_table(current_user, db, table_id)
    with graph_errors():
        return graph_service.get_bland_altman_graph_settings(table)


@router.put(
    "/api/tables/{table_id}/graphs/bland-altman/settings",
    response_model=BlandAltmanGraphSettingsResult,
)
def save_bland_altman_graph_settings(
    table_id: int,
    payload: BlandAltmanGraphParams,
    current_user: CurrentUser,
    db: DbDep,
) -> BlandAltmanGraphSettingsResult:
    table = get_owned_table(current_user, db, table_id)
    with graph_errors():
        return graph_service.save_bland_altman_graph_settings(db, table, payload)


@router.delete(
    "/api/tables/{table_id}/graphs/bland-altman/settings",
    response_model=BlandAltmanGraphSettingsResult,
)
def clear_bland_altman_graph_settings(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
) -> BlandAltmanGraphSettingsResult:
    table = get_owned_table(current_user, db, table_id)
    with graph_errors():
        return graph_service.clear_bland_altman_graph_settings(db, table)
