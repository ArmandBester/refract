from __future__ import annotations

from fastapi import APIRouter, Body, Response

from app.api.deps import CurrentUser, DbDep
from app.api.graph_common import export_response, get_owned_table, graph_errors
from app.graphs.bubble_models import (
    BubbleGraphExportRequest,
    BubbleGraphParams,
    BubbleGraphResult,
    BubbleGraphSettingsResult,
)
from app.services import bubble_graphs as graph_service

router = APIRouter(tags=["graphs"])


@router.post(
    "/api/tables/{table_id}/graphs/bubble",
    response_model=BubbleGraphResult,
)
def bubble_graph(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    params: BubbleGraphParams | None = Body(default=None),
) -> BubbleGraphResult:
    table = get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else BubbleGraphParams()
    with graph_errors():
        return graph_service.bubble_graph_table(table, resolved)


@router.post("/api/tables/{table_id}/graphs/bubble/export")
def export_bubble_graph(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    payload: BubbleGraphExportRequest | None = Body(default=None),
) -> Response:
    table = get_owned_table(current_user, db, table_id)
    resolved = payload if payload is not None else BubbleGraphExportRequest()
    with graph_errors():
        rendered = graph_service.export_bubble_graph_table(
            table, resolved.graph, resolved.export
        )
    return export_response(rendered)


@router.post("/api/tables/{table_id}/graphs/bubble/influence/export")
def export_bubble_influence_graph(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    payload: BubbleGraphExportRequest | None = Body(default=None),
) -> Response:
    table = get_owned_table(current_user, db, table_id)
    resolved = payload if payload is not None else BubbleGraphExportRequest()
    with graph_errors():
        rendered = graph_service.export_bubble_graph_table(
            table, resolved.graph, resolved.export, figure="influence_plot"
        )
    return export_response(rendered)


@router.get(
    "/api/tables/{table_id}/graphs/bubble/settings",
    response_model=BubbleGraphSettingsResult,
)
def get_bubble_graph_settings(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
) -> BubbleGraphSettingsResult:
    table = get_owned_table(current_user, db, table_id)
    with graph_errors():
        return graph_service.get_bubble_graph_settings(table)


@router.put(
    "/api/tables/{table_id}/graphs/bubble/settings",
    response_model=BubbleGraphSettingsResult,
)
def save_bubble_graph_settings(
    table_id: int,
    payload: BubbleGraphParams,
    current_user: CurrentUser,
    db: DbDep,
) -> BubbleGraphSettingsResult:
    table = get_owned_table(current_user, db, table_id)
    with graph_errors():
        return graph_service.save_bubble_graph_settings(db, table, payload)


@router.delete(
    "/api/tables/{table_id}/graphs/bubble/settings",
    response_model=BubbleGraphSettingsResult,
)
def clear_bubble_graph_settings(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
) -> BubbleGraphSettingsResult:
    table = get_owned_table(current_user, db, table_id)
    with graph_errors():
        return graph_service.clear_bubble_graph_settings(db, table)
