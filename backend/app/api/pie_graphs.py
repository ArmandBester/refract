from __future__ import annotations

from fastapi import APIRouter, Body, HTTPException, Response, status

from app.api.deps import AnalysisExecutorDep, CurrentUser, DbDep
from app.api.graph_common import export_response, get_owned_table
from app.graphs.export import GraphExportError
from app.graphs.models import GraphInputError
from app.graphs.pie_models import (
    PieGraphExportRequest,
    PieGraphParams,
    PieGraphResult,
    PieGraphSettingsResult,
)
from app.services import pie_graphs as graph_service

router = APIRouter(tags=["graphs"])


def _unprocessable(exc: GraphInputError) -> HTTPException:
    return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc))


@router.post(
    "/api/tables/{table_id}/graphs/pie",
    response_model=PieGraphResult,
)
def pie_graph(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: PieGraphParams | None = Body(default=None),
) -> PieGraphResult:
    table = get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else PieGraphParams()
    try:
        return graph_service.pie_graph_table(db, executor, table, resolved)
    except GraphInputError as exc:
        raise _unprocessable(exc) from exc


@router.post("/api/tables/{table_id}/graphs/pie/export")
def export_pie_graph(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    payload: PieGraphExportRequest | None = Body(default=None),
) -> Response:
    table = get_owned_table(current_user, db, table_id)
    resolved = payload if payload is not None else PieGraphExportRequest()
    try:
        rendered = graph_service.export_pie_graph_table(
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
    "/api/tables/{table_id}/graphs/pie/settings",
    response_model=PieGraphSettingsResult,
)
def get_pie_graph_settings(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
) -> PieGraphSettingsResult:
    table = get_owned_table(current_user, db, table_id)
    try:
        return graph_service.get_pie_graph_settings(table)
    except GraphInputError as exc:
        raise _unprocessable(exc) from exc


@router.put(
    "/api/tables/{table_id}/graphs/pie/settings",
    response_model=PieGraphSettingsResult,
)
def save_pie_graph_settings(
    table_id: int,
    payload: PieGraphParams,
    current_user: CurrentUser,
    db: DbDep,
) -> PieGraphSettingsResult:
    table = get_owned_table(current_user, db, table_id)
    try:
        return graph_service.save_pie_graph_settings(db, table, payload)
    except GraphInputError as exc:
        raise _unprocessable(exc) from exc


@router.delete(
    "/api/tables/{table_id}/graphs/pie/settings",
    response_model=PieGraphSettingsResult,
)
def clear_pie_graph_settings(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
) -> PieGraphSettingsResult:
    table = get_owned_table(current_user, db, table_id)
    try:
        return graph_service.clear_pie_graph_settings(db, table)
    except GraphInputError as exc:
        raise _unprocessable(exc) from exc
