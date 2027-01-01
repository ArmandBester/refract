from __future__ import annotations

import base64
from typing import Any, cast

from fastapi import APIRouter, HTTPException, Response, status

from app.api.deps import CurrentUser, DbDep
from app.api.schemas import (
    ProjectBundleImportRequest,
    ProjectBundleValidationResult,
    ProjectCreate,
    ProjectOut,
    ProjectUpdate,
)
from app.services import bundle as bundle_service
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


@router.get("/{project_id}/bundle")
def export_project_bundle(
    project_id: int, current_user: CurrentUser, db: DbDep
) -> Response:
    try:
        content = bundle_service.build_project_bundle(db, current_user.id, project_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    filename = f"project-{project_id}-bundle.zip"
    return Response(
        content=content,
        media_type="application/zip",
        headers={"content-disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/import-bundle")
def import_project_bundle(
    payload: ProjectBundleImportRequest, current_user: CurrentUser, db: DbDep
) -> Any:
    try:
        data = base64.b64decode(payload.content_base64, validate=True)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Invalid base64 content",
        ) from exc
    if payload.dry_run:
        try:
            result = bundle_service.validate_project_bundle(data)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
            ) from exc
        return ProjectBundleValidationResult(
            valid=bool(result["valid"]),
            project_name=str(result["project_name"]),
            table_count=int(cast(int, result["table_count"])),
            equation_count=int(cast(int, result["equation_count"])),
            analysis_count=int(cast(int, result["analysis_count"])),
            layout_count=int(cast(int, result["layout_count"])),
        )
    try:
        project = bundle_service.restore_project_bundle(db, current_user.id, data)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    return ProjectOut.model_validate(project)
