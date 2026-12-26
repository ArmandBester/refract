from __future__ import annotations

from fastapi import APIRouter, Body, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, DbDep
from app.graphs.contingency_models import (
    ContingencyGraphExportRequest,
    ContingencyGraphParams,
    ContingencyGraphResult,
    ContingencyGraphSettingsResult,
)
from app.graphs.export import GraphExportError, RenderedGraphExport
from app.graphs.models import GraphInputError
from app.models import DataTable, User
from app.services import contingency_graphs as graph_service
from app.services import tables as table_service
from app.services.exports import export_file_headers

router = APIRouter(tags=["graphs"])


def _get_owned_table(current_user: User, db: Session, table_id: int) -> DataTable:
    table = table_service.get_table(db, current_user.id, table_id)
    if table is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Table not found")
    return table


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
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else ContingencyGraphParams()
    try:
        return graph_service.contingency_graph_table(table, resolved)
    except GraphInputError as exc:
        raise _unprocessable(exc) from exc


def _export_response(rendered: RenderedGraphExport) -> Response:
    return Response(
        content=rendered.content,
        media_type=rendered.media_type,
        headers=export_file_headers(rendered.filename, rendered.params),
    )


@router.post("/api/tables/{table_id}/graphs/contingency/export")
def export_contingency_graph(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    payload: ContingencyGraphExportRequest | None = Body(default=None),
) -> Response:
    table = _get_owned_table(current_user, db, table_id)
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
    return _export_response(rendered)


@router.get(
    "/api/tables/{table_id}/graphs/contingency/settings",
    response_model=ContingencyGraphSettingsResult,
)
def get_contingency_graph_settings(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
) -> ContingencyGraphSettingsResult:
    table = _get_owned_table(current_user, db, table_id)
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
    table = _get_owned_table(current_user, db, table_id)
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
    table = _get_owned_table(current_user, db, table_id)
    try:
        return graph_service.clear_contingency_graph_settings(db, table)
    except GraphInputError as exc:
        raise _unprocessable(exc) from exc
