from __future__ import annotations

from fastapi import APIRouter, Body, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.deps import AnalysisExecutorDep, CurrentUser, DbDep
from app.api.graph_common import export_response, graph_errors
from app.api.schemas import LayoutCreate, LayoutOut, LayoutUpdate
from app.graphs.models import GraphExportParams
from app.models import Layout, Project, User
from app.services import layout_export
from app.services import layouts as service
from app.services import projects as project_service

router = APIRouter(tags=["layouts"])


def _owned_project(current_user: User, db: Session, project_id: int) -> Project:
    project = project_service.get_project(db, current_user.id, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return project


def _owned_layout(current_user: User, db: Session, layout_id: int) -> Layout:
    layout = service.get_layout(db, current_user.id, layout_id)
    if layout is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Layout not found")
    return layout


def _error(exc: Exception) -> HTTPException:
    if isinstance(exc, service.LayoutConflict):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc))


@router.get("/api/projects/{project_id}/layouts", response_model=list[LayoutOut])
def list_layouts(project_id: int, current_user: CurrentUser, db: DbDep) -> list[LayoutOut]:
    project = _owned_project(current_user, db, project_id)
    return [LayoutOut.model_validate(layout) for layout in service.list_layouts(db, project.id)]


@router.post(
    "/api/projects/{project_id}/layouts",
    response_model=LayoutOut,
    status_code=status.HTTP_201_CREATED,
)
def create_layout(
    project_id: int, payload: LayoutCreate, current_user: CurrentUser, db: DbDep
) -> LayoutOut:
    project = _owned_project(current_user, db, project_id)
    try:
        layout = service.create_layout(db, project, payload)
    except service.LayoutError as exc:
        raise _error(exc) from exc
    return LayoutOut.model_validate(layout)


@router.get("/api/layouts/{layout_id}", response_model=LayoutOut)
def get_layout(layout_id: int, current_user: CurrentUser, db: DbDep) -> LayoutOut:
    layout = _owned_layout(current_user, db, layout_id)
    return LayoutOut.model_validate(layout)


@router.patch("/api/layouts/{layout_id}", response_model=LayoutOut)
def update_layout(
    layout_id: int, payload: LayoutUpdate, current_user: CurrentUser, db: DbDep
) -> LayoutOut:
    layout = _owned_layout(current_user, db, layout_id)
    try:
        updated = service.update_layout(db, layout, payload)
    except service.LayoutError as exc:
        raise _error(exc) from exc
    return LayoutOut.model_validate(updated)


@router.delete("/api/layouts/{layout_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_layout(layout_id: int, current_user: CurrentUser, db: DbDep) -> None:
    layout = _owned_layout(current_user, db, layout_id)
    service.delete_layout(db, layout)


@router.post("/api/layouts/{layout_id}/export")
def export_layout(
    layout_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
    payload: GraphExportParams | None = Body(default=None),
) -> Response:
    layout = _owned_layout(current_user, db, layout_id)
    resolved = payload if payload is not None else GraphExportParams()
    with graph_errors():
        rendered = layout_export.render_layout_export(
            db, executor, current_user.id, layout.id, resolved
        )
    return export_response(rendered)
