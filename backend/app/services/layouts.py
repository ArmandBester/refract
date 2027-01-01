from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.schemas import LayoutCreate, LayoutSpec, LayoutUpdate
from app.models import DataTable, Layout, Project

MAX_LAYOUTS = 100
MAX_NAME_LENGTH = 200

GRAPH_FAMILY_TABLE_KINDS: dict[str, set[str]] = {
    "column": {"column"},
    "xy": {"xy"},
    "grouped": {"grouped"},
    "volcano": {"column", "grouped"},
    "pie": {"parts_of_whole"},
    "roc": {"column", "grouped"},
    "bland-altman": {"xy"},
    "bubble": {"multiple_variables"},
    "n-way-anova-means": {"multiple_variables"},
    "survival": {"survival"},
    "contingency": {"contingency"},
}


class LayoutError(ValueError):
    """Raised when layout input is invalid."""


class LayoutConflict(LayoutError):
    """Raised when a layout name is already used in the project."""


def _clean_name(name: str) -> str:
    cleaned = name.strip()
    if not cleaned:
        raise LayoutError("Name cannot be blank.")
    if len(cleaned) > MAX_NAME_LENGTH:
        raise LayoutError(f"Name is longer than {MAX_NAME_LENGTH} characters.")
    return cleaned


def _validate_spec(db: Session, project_id: int, spec: LayoutSpec) -> LayoutSpec:
    # Validate panel positions and references.
    seen: set[tuple[int, int]] = set()
    for panel in spec.panels:
        if panel.graph_family not in GRAPH_FAMILY_TABLE_KINDS:
            raise LayoutError(f"Unknown graph family: {panel.graph_family}")
        table = db.get(DataTable, panel.table_id)
        if table is None or table.project_id != project_id:
            raise LayoutError(f"Table {panel.table_id} not found in this project.")
        if table.kind not in GRAPH_FAMILY_TABLE_KINDS[panel.graph_family]:
            raise LayoutError(
                f"Graph family {panel.graph_family} is not supported for "
                f"{table.kind} tables."
            )
        if panel.row + panel.rowspan > spec.rows:
            raise LayoutError("Panel extends beyond the layout rows.")
        if panel.col + panel.colspan > spec.columns:
            raise LayoutError("Panel extends beyond the layout columns.")
        for r in range(panel.row, panel.row + panel.rowspan):
            for c in range(panel.col, panel.col + panel.colspan):
                if (r, c) in seen:
                    raise LayoutError("Panels overlap.")
                seen.add((r, c))
    return spec


def list_layouts(db: Session, project_id: int) -> list[Layout]:
    return list(
        db.scalars(
            select(Layout)
            .where(Layout.project_id == project_id)
            .order_by(func.lower(Layout.name), Layout.id)
        ).all()
    )


def get_layout(db: Session, owner_id: int, layout_id: int) -> Layout | None:
    return db.scalar(
        select(Layout)
        .join(Project)
        .where(Layout.id == layout_id, Project.owner_id == owner_id)
    )


def create_layout(db: Session, project: Project, payload: LayoutCreate) -> Layout:
    count = db.scalar(
        select(func.count()).select_from(Layout).where(Layout.project_id == project.id)
    )
    if (count or 0) >= MAX_LAYOUTS:
        raise LayoutError(f"A project can have at most {MAX_LAYOUTS} layouts.")
    name = _clean_name(payload.name)
    existing = db.scalar(
        select(Layout.id).where(
            Layout.project_id == project.id,
            func.lower(Layout.name) == name.lower(),
        )
    )
    if existing is not None:
        raise LayoutConflict("A layout with this name already exists in the project.")
    spec = _validate_spec(db, project.id, payload.spec)
    layout = Layout(project_id=project.id, name=name, spec=spec.model_dump())
    db.add(layout)
    db.commit()
    db.refresh(layout)
    return layout


def update_layout(db: Session, layout: Layout, payload: LayoutUpdate) -> Layout:
    if payload.name is not None:
        name = _clean_name(payload.name)
        existing = db.scalar(
            select(Layout.id).where(
                Layout.project_id == layout.project_id,
                func.lower(Layout.name) == name.lower(),
                Layout.id != layout.id,
            )
        )
        if existing is not None:
            raise LayoutConflict("A layout with this name already exists in the project.")
        layout.name = name
    if payload.spec is not None:
        spec = _validate_spec(db, layout.project_id, payload.spec)
        layout.spec = spec.model_dump()
    db.commit()
    db.refresh(layout)
    return layout


def delete_layout(db: Session, layout: Layout) -> None:
    db.delete(layout)
    db.commit()
