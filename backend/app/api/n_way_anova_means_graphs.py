from __future__ import annotations

from fastapi import APIRouter, Body, Response

from app.api.deps import AnalysisExecutorDep, CurrentUser, DbDep
from app.api.graph_common import export_response, get_owned_table, graph_errors
from app.graphs.n_way_anova_means_models import (
    NWayAnovaMeansGraphExportRequest,
    NWayAnovaMeansGraphParams,
    NWayAnovaMeansGraphResult,
    NWayAnovaMeansGraphSettingsResult,
)
from app.services import n_way_anova_means_graphs as graph_service

router = APIRouter(tags=["graphs"])


@router.post(
    "/api/tables/{table_id}/graphs/n-way-anova-means",
    response_model=NWayAnovaMeansGraphResult,
)
def n_way_anova_means_graph(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    params: NWayAnovaMeansGraphParams | None = Body(default=None),
) -> NWayAnovaMeansGraphResult:
    table = get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else NWayAnovaMeansGraphParams()
    with graph_errors():
        return graph_service.n_way_anova_means_graph_table(db, executor, table, resolved)


@router.post("/api/tables/{table_id}/graphs/n-way-anova-means/export")
def export_n_way_anova_means_graph(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    payload: NWayAnovaMeansGraphExportRequest | None = Body(default=None),
) -> Response:
    table = get_owned_table(current_user, db, table_id)
    resolved = payload if payload is not None else NWayAnovaMeansGraphExportRequest()
    with graph_errors():
        rendered = graph_service.export_n_way_anova_means_graph_table(
            db, executor, table, resolved.graph, resolved.export
        )
    return export_response(rendered)


@router.get(
    "/api/tables/{table_id}/graphs/n-way-anova-means/settings",
    response_model=NWayAnovaMeansGraphSettingsResult,
)
def get_n_way_anova_means_graph_settings(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
) -> NWayAnovaMeansGraphSettingsResult:
    table = get_owned_table(current_user, db, table_id)
    with graph_errors():
        return graph_service.get_n_way_anova_means_graph_settings(table)


@router.put(
    "/api/tables/{table_id}/graphs/n-way-anova-means/settings",
    response_model=NWayAnovaMeansGraphSettingsResult,
)
def save_n_way_anova_means_graph_settings(
    table_id: int,
    payload: NWayAnovaMeansGraphParams,
    current_user: CurrentUser,
    db: DbDep,
) -> NWayAnovaMeansGraphSettingsResult:
    table = get_owned_table(current_user, db, table_id)
    with graph_errors():
        return graph_service.save_n_way_anova_means_graph_settings(db, table, payload)


@router.delete(
    "/api/tables/{table_id}/graphs/n-way-anova-means/settings",
    response_model=NWayAnovaMeansGraphSettingsResult,
)
def clear_n_way_anova_means_graph_settings(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
) -> NWayAnovaMeansGraphSettingsResult:
    table = get_owned_table(current_user, db, table_id)
    with graph_errors():
        return graph_service.clear_n_way_anova_means_graph_settings(db, table)
