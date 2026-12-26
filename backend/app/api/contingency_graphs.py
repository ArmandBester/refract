from __future__ import annotations

from fastapi import APIRouter, Body, HTTPException, Response, status

from app.api.deps import CurrentUser, DbDep
from app.api.graph_common import export_response, get_owned_table
from app.graphs.contingency_models import (
    ContingencyGraphExportRequest,
    ContingencyGraphParams,
    ContingencyGraphResult,
    ContingencyGraphSettingsResult,
)
from app.graphs.export import GraphExportError
from app.graphs.models import GraphInputError
from app.services import contingency_graphs as graph_service

router = APIRouter(tags=["graphs"])


def _unprocessable(exc: GraphInputError) -> HTTPException:
    return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc))


@router.post(
    "/api/tables/{table_id}/graphs/contingency",
    response_model=ContingencyGraphResult,
)
def contingency_graph(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    params: ContingencyGraphParams | None = Body(default=None),
) -> ContingencyGraphResult:
    table = get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else ContingencyGraphParams()
    try:
        return graph_service.contingency_graph_table(table, resolved)
    except GraphInputError as exc:
        raise _unprocessable(exc) from exc


@router.post("/api/tables/{table_id}/graphs/contingency/export")
def export_contingency_graph(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    payload: ContingencyGraphExportRequest | None = Body(default=None),
) -> Response:
    table = get_owned_table(current_user, db, table_id)
    resolved = payload if payload is not None else ContingencyGraphExportRequest()
    try:
        rendered = graph_service.export_contingency_graph_table(
            table, resolved.graph, resolved.export
        )
    except GraphInputError as exc:
        raise _unprocessable(exc) from exc
    except GraphExportError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc
    return export_response(rendered)


@router.get(
    "/api/tables/{table_id}/graphs/contingency/settings",
    response_model=ContingencyGraphSettingsResult,
)
def get_contingency_graph_settings(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
) -> ContingencyGraphSettingsResult:
    table = get_owned_table(current_user, db, table_id)
    try:
        return graph_service.get_contingency_graph_settings(table)
    except GraphInputError as exc:
        raise _unprocessable(exc) from exc


@router.put(
    "/api/tables/{table_id}/graphs/contingency/settings",
    response_model=ContingencyGraphSettingsResult,
)
def save_contingency_graph_settings(
    table_id: int,
    payload: ContingencyGraphParams,
    current_user: CurrentUser,
    db: DbDep,
) -> ContingencyGraphSettingsResult:
    table = get_owned_table(current_user, db, table_id)
    try:
        return graph_service.save_contingency_graph_settings(db, table, payload)
    except GraphInputError as exc:
        raise _unprocessable(exc) from exc


@router.delete(
    "/api/tables/{table_id}/graphs/contingency/settings",
    response_model=ContingencyGraphSettingsResult,
)
def clear_contingency_graph_settings(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
) -> ContingencyGraphSettingsResult:
    table = get_owned_table(current_user, db, table_id)
    try:
        return graph_service.clear_contingency_graph_settings(db, table)
    except GraphInputError as exc:
        raise _unprocessable(exc) from exc
