from __future__ import annotations

from fastapi import APIRouter, Body, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, DbDep
from app.graphs.models import (
    ColumnGraphParams,
    ColumnGraphResult,
    GraphInputError,
    GroupedGraphParams,
    GroupedGraphResult,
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
