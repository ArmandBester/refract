from __future__ import annotations

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.schemas import SavedCustomEquationCreate, SavedCustomEquationUpdate
from app.models import Project, SavedCustomEquation
from app.stats.nonlinear_regression_custom import CustomEquation

MAX_SAVED_CUSTOM_EQUATIONS = 50
MAX_NAME_LENGTH = 120


class SavedCustomEquationError(ValueError):
    """Raised when saved custom equation input is invalid."""


class SavedCustomEquationConflict(SavedCustomEquationError):
    """Raised when a saved custom equation name is already used in the project."""


def _clean_name(name: str) -> str:
    cleaned = name.strip()
    if not cleaned:
        raise SavedCustomEquationError("Name cannot be blank.")
    if len(cleaned) > MAX_NAME_LENGTH:
        raise SavedCustomEquationError(f"Name is longer than {MAX_NAME_LENGTH} characters.")
    return cleaned


def _clean_equation(expression: str, parameters: list[str]) -> tuple[str, list[str]]:
    try:
        equation = CustomEquation(expression=expression, parameters=parameters)
    except ValidationError as exc:
        first = exc.errors()[0]["msg"] if exc.errors() else str(exc)
        if first.startswith("Value error, "):
            first = first[len("Value error, ") :]
        raise SavedCustomEquationError(first) from exc
    return equation.expression, list(equation.parameters)


def _name_taken(
    db: Session,
    project_id: int,
    name: str,
    *,
    exclude_id: int | None = None,
) -> bool:
    stmt = select(SavedCustomEquation.id).where(
        SavedCustomEquation.project_id == project_id,
        func.lower(SavedCustomEquation.name) == name.lower(),
    )
    if exclude_id is not None:
        stmt = stmt.where(SavedCustomEquation.id != exclude_id)
    return db.scalar(stmt) is not None


def list_saved_custom_equations(db: Session, project_id: int) -> list[SavedCustomEquation]:
    return list(
        db.scalars(
            select(SavedCustomEquation)
            .where(SavedCustomEquation.project_id == project_id)
            .order_by(func.lower(SavedCustomEquation.name), SavedCustomEquation.id)
        ).all()
    )


def get_saved_custom_equation(
    db: Session, owner_id: int, equation_id: int
) -> SavedCustomEquation | None:
    return db.scalar(
        select(SavedCustomEquation)
        .join(Project)
        .where(
            SavedCustomEquation.id == equation_id,
            Project.owner_id == owner_id,
        )
    )


def create_saved_custom_equation(
    db: Session,
    project: Project,
    payload: SavedCustomEquationCreate,
) -> SavedCustomEquation:
    count = db.scalar(
        select(func.count())
        .select_from(SavedCustomEquation)
        .where(SavedCustomEquation.project_id == project.id)
    )
    if (count or 0) >= MAX_SAVED_CUSTOM_EQUATIONS:
        raise SavedCustomEquationError(
            f"A project can have at most {MAX_SAVED_CUSTOM_EQUATIONS} saved custom equations."
        )
    name = _clean_name(payload.name)
    if _name_taken(db, project.id, name):
        raise SavedCustomEquationConflict(
            "A saved custom equation with this name already exists in the project."
        )
    expression, parameters = _clean_equation(payload.expression, payload.parameters)
    equation = SavedCustomEquation(
        project_id=project.id,
        name=name,
        expression=expression,
        parameters=parameters,
    )
    db.add(equation)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise SavedCustomEquationConflict(
            "A saved custom equation with this name already exists in the project."
        ) from exc
    db.refresh(equation)
    return equation


def update_saved_custom_equation(
    db: Session,
    equation: SavedCustomEquation,
    payload: SavedCustomEquationUpdate,
) -> SavedCustomEquation:
    name = _clean_name(payload.name) if payload.name is not None else equation.name
    if _name_taken(db, equation.project_id, name, exclude_id=equation.id):
        raise SavedCustomEquationConflict(
            "A saved custom equation with this name already exists in the project."
        )
    expression = equation.expression
    parameters = list(equation.parameters)
    if payload.expression is not None:
        expression = payload.expression
    if payload.parameters is not None:
        parameters = payload.parameters
    if payload.expression is not None or payload.parameters is not None:
        expression, parameters = _clean_equation(expression, parameters)
    equation.name = name
    equation.expression = expression
    equation.parameters = parameters
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise SavedCustomEquationConflict(
            "A saved custom equation with this name already exists in the project."
        ) from exc
    db.refresh(equation)
    return equation


def delete_saved_custom_equation(db: Session, equation: SavedCustomEquation) -> None:
    db.delete(equation)
    db.commit()
