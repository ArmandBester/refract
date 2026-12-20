from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Project


def list_projects(db: Session, owner_id: int) -> list[Project]:
    return list(
        db.scalars(select(Project).where(Project.owner_id == owner_id).order_by(Project.id)).all()
    )


def create_project(db: Session, owner_id: int, name: str, description: str) -> Project:
    project = Project(owner_id=owner_id, name=name, description=description)
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


def get_project(db: Session, owner_id: int, project_id: int) -> Project | None:
    return db.scalar(select(Project).where(Project.id == project_id, Project.owner_id == owner_id))


def update_project(
    db: Session, project: Project, name: str | None, description: str | None
) -> Project:
    if name is not None:
        project.name = name
    if description is not None:
        project.description = description
    db.commit()
    db.refresh(project)
    return project


def delete_project(db: Session, project: Project) -> None:
    db.delete(project)
    db.commit()
