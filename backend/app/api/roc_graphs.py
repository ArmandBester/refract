from __future__ import annotations

from fastapi import APIRouter, Body, HTTPException, Response, status

from app.api.deps import AnalysisExecutorDep, CurrentUser, DbDep
from app.api.graph_common import export_response, get_owned_table
from app.graphs.export import GraphExportError
from app.graphs.models import GraphInputError
from app.graphs.roc_models import (
    RocGraphExportRequest,
    RocGraphParams,
    RocGraphResult,
    RocGraphSettingsResult,
)
from app.services import roc_graphs as graph_service

router = APIRouter(tags=["graphs"])


def _unprocessable(exc: GraphInputError) -> HTTPException:
    return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc))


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
    try:
        return graph_service.roc_graph_table(db, executor, table, resolved)
    except GraphInputError as exc:
        raise _unprocessable(exc) from exc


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
    try:
        rendered = graph_service.export_roc_graph_table(
            db, executor, table, resolved.graph, resolved.export
        )
    except GraphInputError as exc:
        raise _unprocessable(exc) from exc
    except GraphExportError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc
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
    try:
        return graph_service.get_roc_graph_settings(table)
    except GraphInputError as exc:
        raise _unprocessable(exc) from exc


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
    try:
        return graph_service.save_roc_graph_settings(db, table, payload)
    except GraphInputError as exc:
        raise _unprocessable(exc) from exc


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
    try:
        return graph_service.clear_roc_graph_settings(db, table)
    except GraphInputError as exc:
        raise _unprocessable(exc) from exc
