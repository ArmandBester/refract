from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from app.api.deps import CurrentUser, DbDep
from app.api.schemas import ProjectCreate, ProjectOut, ProjectUpdate
from app.services import projects as project_service

router = APIRouter(prefix="/api/projects", tags=["projects"])


@router.get("", response_model=list[ProjectOut])
def list_projects(current_user: CurrentUser, db: DbDep) -> list[ProjectOut]:
    items = project_service.list_projects(db, current_user.id)
    return [ProjectOut.model_validate(item) for item in items]


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(payload: ProjectCreate, current_user: CurrentUser, db: DbDep) -> ProjectOut:
    project = project_service.create_project(db, current_user.id, payload.name, payload.description)
    return ProjectOut.model_validate(project)


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(project_id: int, current_user: CurrentUser, db: DbDep) -> ProjectOut:
    project = project_service.get_project(db, current_user.id, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return ProjectOut.model_validate(project)


@router.patch("/{project_id}", response_model=ProjectOut)
def update_project(
    project_id: int, payload: ProjectUpdate, current_user: CurrentUser, db: DbDep
) -> ProjectOut:
    project = project_service.get_project(db, current_user.id, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    updated = project_service.update_project(db, project, payload.name, payload.description)
    return ProjectOut.model_validate(updated)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: int, current_user: CurrentUser, db: DbDep) -> None:
    project = project_service.get_project(db, current_user.id, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    project_service.delete_project(db, project)
