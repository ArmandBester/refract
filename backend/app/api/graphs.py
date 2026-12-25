from __future__ import annotations

from fastapi import APIRouter, Body, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.deps import AnalysisExecutorDep, CurrentUser, DbDep
from app.graphs.export import GraphExportError, RenderedGraphExport
from app.graphs.models import (
    ColumnGraphExportRequest,
    ColumnGraphParams,
    ColumnGraphResult,
    ColumnGraphSettingsResult,
    GraphExportDefaultsResult,
    GraphExportParams,
    GraphInputError,
    GroupedGraphExportRequest,
    GroupedGraphParams,
    GroupedGraphResult,
    GroupedGraphSettingsResult,
    VolcanoGraphExportRequest,
    VolcanoGraphParams,
    VolcanoGraphResult,
    VolcanoGraphSettingsResult,
    XyGraphExportRequest,
    XyGraphParams,
    XyGraphResult,
    XyGraphSettingsResult,
)
from app.jobs.analysis_executor import (
    AnalysisInputError,
    AnalysisMemoryLimitError,
    AnalysisTimeoutError,
    AnalysisWorkerError,
)
from app.models import DataTable, User
from app.services import graphs as graph_service
from app.services import tables as table_service
from app.services.exports import export_file_headers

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
    executor: AnalysisExecutorDep,
    params: ColumnGraphParams | None = Body(default=None),
) -> ColumnGraphResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else ColumnGraphParams()
    try:
        return graph_service.column_graph_table(db, executor, table, resolved)
    except (GraphInputError, AnalysisInputError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    except AnalysisTimeoutError as exc:
        raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail=str(exc)) from exc
    except (AnalysisMemoryLimitError, AnalysisWorkerError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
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
    executor: AnalysisExecutorDep,
    params: GroupedGraphParams | None = Body(default=None),
) -> GroupedGraphResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else GroupedGraphParams()
    try:
        return graph_service.grouped_graph_table(db, executor, table, resolved)
    except (GraphInputError, AnalysisInputError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    except AnalysisTimeoutError as exc:
        raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail=str(exc)) from exc
    except (AnalysisMemoryLimitError, AnalysisWorkerError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc


@router.post(
    "/api/tables/{table_id}/graphs/volcano",
    response_model=VolcanoGraphResult,
)
def volcano_graph(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: VolcanoGraphParams | None = Body(default=None),
) -> VolcanoGraphResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else VolcanoGraphParams()
    try:
        return graph_service.volcano_graph_table(db, executor, table, resolved)
    except (GraphInputError, AnalysisInputError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    except AnalysisTimeoutError as exc:
        raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail=str(exc)) from exc
    except (AnalysisMemoryLimitError, AnalysisWorkerError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc


def _export_response(rendered: RenderedGraphExport) -> Response:
    return Response(
        content=rendered.content,
        media_type=rendered.media_type,
        headers=export_file_headers(rendered.filename, rendered.params),
    )


@router.post("/api/tables/{table_id}/graphs/column/export")
def export_column_graph(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    payload: ColumnGraphExportRequest | None = Body(default=None),
) -> Response:
    table = _get_owned_table(current_user, db, table_id)
    resolved = payload if payload is not None else ColumnGraphExportRequest()
    try:
        rendered = graph_service.export_column_graph_table(
            db, executor, table, resolved.graph, resolved.export
        )
    except (GraphInputError, AnalysisInputError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    except AnalysisTimeoutError as exc:
        raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail=str(exc)) from exc
    except (AnalysisMemoryLimitError, AnalysisWorkerError, GraphExportError) as exc:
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
    executor: AnalysisExecutorDep,
    payload: GroupedGraphExportRequest | None = Body(default=None),
) -> Response:
    table = _get_owned_table(current_user, db, table_id)
    resolved = payload if payload is not None else GroupedGraphExportRequest()
    try:
        rendered = graph_service.export_grouped_graph_table(
            db, executor, table, resolved.graph, resolved.export
        )
    except (GraphInputError, AnalysisInputError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    except AnalysisTimeoutError as exc:
        raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail=str(exc)) from exc
    except (AnalysisMemoryLimitError, AnalysisWorkerError, GraphExportError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc
    return _export_response(rendered)


@router.post("/api/tables/{table_id}/graphs/volcano/export")
def export_volcano_graph(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    payload: VolcanoGraphExportRequest | None = Body(default=None),
) -> Response:
    table = _get_owned_table(current_user, db, table_id)
    resolved = payload if payload is not None else VolcanoGraphExportRequest()
    try:
        rendered = graph_service.export_volcano_graph_table(
            db, executor, table, resolved.graph, resolved.export
        )
    except (GraphInputError, AnalysisInputError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    except AnalysisTimeoutError as exc:
        raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail=str(exc)) from exc
    except (AnalysisMemoryLimitError, AnalysisWorkerError, GraphExportError) as exc:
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


@router.get(
    "/api/tables/{table_id}/graphs/column/settings",
    response_model=ColumnGraphSettingsResult,
)
def get_column_graph_settings(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
) -> ColumnGraphSettingsResult:
    table = _get_owned_table(current_user, db, table_id)
    try:
        return graph_service.get_column_graph_settings(table)
    except GraphInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


@router.put(
    "/api/tables/{table_id}/graphs/column/settings",
    response_model=ColumnGraphSettingsResult,
)
def save_column_graph_settings(
    table_id: int,
    payload: ColumnGraphParams,
    current_user: CurrentUser,
    db: DbDep,
) -> ColumnGraphSettingsResult:
    table = _get_owned_table(current_user, db, table_id)
    try:
        return graph_service.save_column_graph_settings(db, table, payload)
    except GraphInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


@router.delete(
    "/api/tables/{table_id}/graphs/column/settings",
    response_model=ColumnGraphSettingsResult,
)
def clear_column_graph_settings(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
) -> ColumnGraphSettingsResult:
    table = _get_owned_table(current_user, db, table_id)
    try:
        return graph_service.clear_column_graph_settings(db, table)
    except GraphInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


@router.get(
    "/api/tables/{table_id}/graphs/xy/settings",
    response_model=XyGraphSettingsResult,
)
def get_xy_graph_settings(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
) -> XyGraphSettingsResult:
    table = _get_owned_table(current_user, db, table_id)
    try:
        return graph_service.get_xy_graph_settings(table)
    except GraphInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


@router.put(
    "/api/tables/{table_id}/graphs/xy/settings",
    response_model=XyGraphSettingsResult,
)
def save_xy_graph_settings(
    table_id: int,
    payload: XyGraphParams,
    current_user: CurrentUser,
    db: DbDep,
) -> XyGraphSettingsResult:
    table = _get_owned_table(current_user, db, table_id)
    try:
        return graph_service.save_xy_graph_settings(db, table, payload)
    except GraphInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


@router.delete(
    "/api/tables/{table_id}/graphs/xy/settings",
    response_model=XyGraphSettingsResult,
)
def clear_xy_graph_settings(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
) -> XyGraphSettingsResult:
    table = _get_owned_table(current_user, db, table_id)
    try:
        return graph_service.clear_xy_graph_settings(db, table)
    except GraphInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


@router.get(
    "/api/tables/{table_id}/graphs/grouped/settings",
    response_model=GroupedGraphSettingsResult,
)
def get_grouped_graph_settings(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
) -> GroupedGraphSettingsResult:
    table = _get_owned_table(current_user, db, table_id)
    try:
        return graph_service.get_grouped_graph_settings(table)
    except GraphInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


@router.put(
    "/api/tables/{table_id}/graphs/grouped/settings",
    response_model=GroupedGraphSettingsResult,
)
def save_grouped_graph_settings(
    table_id: int,
    payload: GroupedGraphParams,
    current_user: CurrentUser,
    db: DbDep,
) -> GroupedGraphSettingsResult:
    table = _get_owned_table(current_user, db, table_id)
    try:
        return graph_service.save_grouped_graph_settings(db, table, payload)
    except GraphInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


@router.delete(
    "/api/tables/{table_id}/graphs/grouped/settings",
    response_model=GroupedGraphSettingsResult,
)
def clear_grouped_graph_settings(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
) -> GroupedGraphSettingsResult:
    table = _get_owned_table(current_user, db, table_id)
    try:
        return graph_service.clear_grouped_graph_settings(db, table)
    except GraphInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


@router.get(
    "/api/tables/{table_id}/graphs/volcano/settings",
    response_model=VolcanoGraphSettingsResult,
)
def get_volcano_graph_settings(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
) -> VolcanoGraphSettingsResult:
    table = _get_owned_table(current_user, db, table_id)
    try:
        return graph_service.get_volcano_graph_settings(table)
    except GraphInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


@router.put(
    "/api/tables/{table_id}/graphs/volcano/settings",
    response_model=VolcanoGraphSettingsResult,
)
def save_volcano_graph_settings(
    table_id: int,
    payload: VolcanoGraphParams,
    current_user: CurrentUser,
    db: DbDep,
) -> VolcanoGraphSettingsResult:
    table = _get_owned_table(current_user, db, table_id)
    try:
        return graph_service.save_volcano_graph_settings(db, table, payload)
    except GraphInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


@router.delete(
    "/api/tables/{table_id}/graphs/volcano/settings",
    response_model=VolcanoGraphSettingsResult,
)
def clear_volcano_graph_settings(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
) -> VolcanoGraphSettingsResult:
    table = _get_owned_table(current_user, db, table_id)
    try:
        return graph_service.clear_volcano_graph_settings(db, table)
    except GraphInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
