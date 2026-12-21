from __future__ import annotations

import json

from fastapi import APIRouter, Body, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, DbDep
from app.graphs.export import GraphExportError, RenderedGraphExport
from app.graphs.models import (
    ColumnGraphExportRequest,
    ColumnGraphParams,
    ColumnGraphResult,
    GraphExportDefaultsResult,
    GraphExportParams,
    GraphInputError,
    GroupedGraphExportRequest,
    GroupedGraphParams,
    GroupedGraphResult,
    XyGraphExportRequest,
    XyGraphParams,
    XyGraphResult,
)
from app.models import DataTable, User
from app.services import graphs as graph_service
from app.services import tables as table_service

router = APIRouter(tags=["graphs"])


def _get_owned_table(current_user: User, db: Session, table_id: int) -> DataTable:
    table = table_service.get_table(db, current_user.id, table_id)
    if table is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Table not found")
    return table


@router.post(
    "/api/tables/{table_id}/graphs/column",
    response_model=ColumnGraphResult,
)
def column_graph(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    params: ColumnGraphParams | None = Body(default=None),
) -> ColumnGraphResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else ColumnGraphParams()
    try:
        return graph_service.column_graph_table(table, resolved)
    except GraphInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


@router.post(
    "/api/tables/{table_id}/graphs/xy",
    response_model=XyGraphResult,
)
def xy_graph(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    params: XyGraphParams | None = Body(default=None),
) -> XyGraphResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else XyGraphParams()
    try:
        return graph_service.xy_graph_table(table, resolved)
    except GraphInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


@router.post(
    "/api/tables/{table_id}/graphs/grouped",
    response_model=GroupedGraphResult,
)
def grouped_graph(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    params: GroupedGraphParams | None = Body(default=None),
) -> GroupedGraphResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else GroupedGraphParams()
    try:
        return graph_service.grouped_graph_table(table, resolved)
    except GraphInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


def _export_response(rendered: RenderedGraphExport) -> Response:
    headers = {
        "Content-Disposition": f'attachment; filename="{rendered.filename}"',
        "X-Refract-Export-Params": json.dumps(
            rendered.params.model_dump(mode="json"), separators=(",", ":")
        ),
        "Cache-Control": "no-store",
    }
    return Response(
        content=rendered.content,
        media_type=rendered.media_type,
        headers=headers,
    )


@router.post("/api/tables/{table_id}/graphs/column/export")
def export_column_graph(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    payload: ColumnGraphExportRequest | None = Body(default=None),
) -> Response:
    table = _get_owned_table(current_user, db, table_id)
    resolved = payload if payload is not None else ColumnGraphExportRequest()
    try:
        rendered = graph_service.export_column_graph_table(table, resolved.graph, resolved.export)
    except GraphInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    except GraphExportError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc
    return _export_response(rendered)


@router.post("/api/tables/{table_id}/graphs/xy/export")
def export_xy_graph(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    payload: XyGraphExportRequest | None = Body(default=None),
) -> Response:
    table = _get_owned_table(current_user, db, table_id)
    resolved = payload if payload is not None else XyGraphExportRequest()
    try:
        rendered = graph_service.export_xy_graph_table(table, resolved.graph, resolved.export)
    except GraphInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    except GraphExportError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc
    return _export_response(rendered)


@router.post("/api/tables/{table_id}/graphs/grouped/export")
def export_grouped_graph(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    payload: GroupedGraphExportRequest | None = Body(default=None),
) -> Response:
    table = _get_owned_table(current_user, db, table_id)
    resolved = payload if payload is not None else GroupedGraphExportRequest()
    try:
        rendered = graph_service.export_grouped_graph_table(table, resolved.graph, resolved.export)
    except GraphInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    except GraphExportError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc
    return _export_response(rendered)


@router.get(
    "/api/tables/{table_id}/graphs/export-defaults",
    response_model=GraphExportDefaultsResult,
)
def get_graph_export_defaults(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
) -> GraphExportDefaultsResult:
    table = _get_owned_table(current_user, db, table_id)
    return graph_service.get_graph_export_defaults(table)


@router.put(
    "/api/tables/{table_id}/graphs/export-defaults",
    response_model=GraphExportDefaultsResult,
)
def save_graph_export_defaults(
    table_id: int,
    payload: GraphExportParams,
    current_user: CurrentUser,
    db: DbDep,
) -> GraphExportDefaultsResult:
    table = _get_owned_table(current_user, db, table_id)
    return graph_service.save_graph_export_defaults(db, table, payload)


@router.delete(
    "/api/tables/{table_id}/graphs/export-defaults",
    response_model=GraphExportDefaultsResult,
)
def clear_graph_export_defaults(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
) -> GraphExportDefaultsResult:
    table = _get_owned_table(current_user, db, table_id)
    return graph_service.clear_graph_export_defaults(db, table)
