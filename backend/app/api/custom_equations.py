from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, DbDep
from app.api.schemas import (
    SavedCustomEquationCreate,
    SavedCustomEquationOut,
    SavedCustomEquationUpdate,
)
from app.models import Project, SavedCustomEquation, User
from app.services import custom_equations as service
from app.services import projects as project_service
from app.services.custom_equations import (
    SavedCustomEquationConflict,
    SavedCustomEquationError,
)

router = APIRouter(tags=["custom-equations"])


def _owned_project(current_user: User, db: Session, project_id: int) -> Project:
    project = project_service.get_project(db, current_user.id, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return project


def _owned_equation(current_user: User, db: Session, equation_id: int) -> SavedCustomEquation:
    equation = service.get_saved_custom_equation(db, current_user.id, equation_id)
    if equation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Saved custom equation not found",
        )
    return equation


def _error(exc: SavedCustomEquationError) -> HTTPException:
    if isinstance(exc, SavedCustomEquationConflict):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    return HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        detail=str(exc),
    )


@router.get(
    "/api/projects/{project_id}/custom-equations",
    response_model=list[SavedCustomEquationOut],
)
def list_saved_custom_equations(
    project_id: int, current_user: CurrentUser, db: DbDep
) -> list[SavedCustomEquationOut]:
    project = _owned_project(current_user, db, project_id)
    return [
        SavedCustomEquationOut.model_validate(equation)
        for equation in service.list_saved_custom_equations(db, project.id)
    ]


@router.post(
    "/api/projects/{project_id}/custom-equations",
    response_model=SavedCustomEquationOut,
    status_code=status.HTTP_201_CREATED,
)
def create_saved_custom_equation(
    project_id: int,
    payload: SavedCustomEquationCreate,
    current_user: CurrentUser,
    db: DbDep,
) -> SavedCustomEquationOut:
    project = _owned_project(current_user, db, project_id)
    try:
        equation = service.create_saved_custom_equation(db, project, payload)
    except SavedCustomEquationError as exc:
        raise _error(exc) from exc
    return SavedCustomEquationOut.model_validate(equation)


@router.get(
    "/api/custom-equations/{equation_id}",
    response_model=SavedCustomEquationOut,
)
def get_saved_custom_equation(
    equation_id: int, current_user: CurrentUser, db: DbDep
) -> SavedCustomEquationOut:
    equation = _owned_equation(current_user, db, equation_id)
    return SavedCustomEquationOut.model_validate(equation)


@router.patch(
    "/api/custom-equations/{equation_id}",
    response_model=SavedCustomEquationOut,
)
def update_saved_custom_equation(
    equation_id: int,
    payload: SavedCustomEquationUpdate,
    current_user: CurrentUser,
    db: DbDep,
) -> SavedCustomEquationOut:
    equation = _owned_equation(current_user, db, equation_id)
    try:
        updated = service.update_saved_custom_equation(db, equation, payload)
    except SavedCustomEquationError as exc:
        raise _error(exc) from exc
    return SavedCustomEquationOut.model_validate(updated)


@router.delete(
    "/api/custom-equations/{equation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_saved_custom_equation(equation_id: int, current_user: CurrentUser, db: DbDep) -> None:
    equation = _owned_equation(current_user, db, equation_id)
    service.delete_saved_custom_equation(db, equation)
