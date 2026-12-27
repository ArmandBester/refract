from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from app.api.deps import CurrentUser, DbDep
from app.api.schemas import (
    CellBatchResult,
    CellsUpdateRequest,
    TableCreate,
    TableImportRequest,
    TableLongToWideRequest,
    TableOut,
    TableReshapeRequest,
    TableSubsetRequest,
    TableSummaryOut,
    TableUpdate,
    TableWideToLongRequest,
)
from app.models import DataTable
from app.services import projects as project_service
from app.services import tables as table_service
from app.services.tables import TableValidationError

router = APIRouter(tags=["tables"])


def _summary(table: DataTable) -> TableSummaryOut:
    return TableSummaryOut(
        id=table.id,
        project_id=table.project_id,
        name=table.name,
        kind=table.kind,
        column_count=len(table.columns),
        row_count=len(table.rows),
        created_at=table.created_at,
        updated_at=table.updated_at,
    )


def _owned_table(table_id: int, current_user: CurrentUser, db: DbDep) -> DataTable:
    table = table_service.get_table(db, current_user.id, table_id)
    if table is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Table not found")
    return table


@router.get("/api/projects/{project_id}/tables", response_model=list[TableSummaryOut])
def list_tables(project_id: int, current_user: CurrentUser, db: DbDep) -> list[TableSummaryOut]:
    project = project_service.get_project(db, current_user.id, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return [_summary(table) for table in table_service.list_tables(db, project.id)]


@router.post(
    "/api/projects/{project_id}/tables",
    response_model=TableOut,
    status_code=status.HTTP_201_CREATED,
)
def create_table(
    project_id: int, payload: TableCreate, current_user: CurrentUser, db: DbDep
) -> TableOut:
    try:
        table = table_service.create_table(db, current_user.id, project_id, payload)
    except TableValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    if table is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return TableOut.model_validate(table)


@router.post(
    "/api/projects/{project_id}/tables/import",
    response_model=TableOut,
    status_code=status.HTTP_201_CREATED,
)
def import_table(
    project_id: int, payload: TableImportRequest, current_user: CurrentUser, db: DbDep
) -> TableOut:
    try:
        table = table_service.import_table(db, current_user.id, project_id, payload)
    except TableValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    if table is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return TableOut.model_validate(table)


@router.post(
    "/api/tables/{table_id}/subset",
    response_model=TableOut,
    status_code=status.HTTP_201_CREATED,
)
def create_table_subset(
    table_id: int,
    payload: TableSubsetRequest,
    current_user: CurrentUser,
    db: DbDep,
) -> TableOut:
    table = _owned_table(table_id, current_user, db)
    try:
        created = table_service.create_table_subset(db, table, payload)
    except TableValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    return TableOut.model_validate(created)


@router.post(
    "/api/tables/{table_id}/reshape",
    response_model=TableOut,
    status_code=status.HTTP_201_CREATED,
)
def create_table_reshape(
    table_id: int,
    payload: TableReshapeRequest,
    current_user: CurrentUser,
    db: DbDep,
) -> TableOut:
    table = _owned_table(table_id, current_user, db)
    try:
        created = table_service.create_table_reshape(db, table, payload)
    except TableValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    return TableOut.model_validate(created)


@router.post(
    "/api/tables/{table_id}/wide-to-long",
    response_model=TableOut,
    status_code=status.HTTP_201_CREATED,
)
def create_table_wide_to_long(
    table_id: int,
    payload: TableWideToLongRequest,
    current_user: CurrentUser,
    db: DbDep,
) -> TableOut:
    table = _owned_table(table_id, current_user, db)
    try:
        created = table_service.create_table_wide_to_long(db, table, payload)
    except TableValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    return TableOut.model_validate(created)


@router.post(
    "/api/tables/{table_id}/long-to-wide",
    response_model=TableOut,
    status_code=status.HTTP_201_CREATED,
)
def create_table_long_to_wide(
    table_id: int,
    payload: TableLongToWideRequest,
    current_user: CurrentUser,
    db: DbDep,
) -> TableOut:
    table = _owned_table(table_id, current_user, db)
    try:
        created = table_service.create_table_long_to_wide(db, table, payload)
    except TableValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    return TableOut.model_validate(created)


@router.get("/api/tables/{table_id}", response_model=TableOut)
def get_table(table_id: int, current_user: CurrentUser, db: DbDep) -> TableOut:
    table = _owned_table(table_id, current_user, db)
    return TableOut.model_validate(table)


@router.patch("/api/tables/{table_id}", response_model=TableOut)
def update_table(
    table_id: int, payload: TableUpdate, current_user: CurrentUser, db: DbDep
) -> TableOut:
    table = _owned_table(table_id, current_user, db)
    try:
        updated = table_service.update_table(db, table, payload)
    except TableValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    return TableOut.model_validate(updated)


@router.patch("/api/tables/{table_id}/cells", response_model=CellBatchResult)
def update_cells(
    table_id: int, payload: CellsUpdateRequest, current_user: CurrentUser, db: DbDep
) -> CellBatchResult:
    table = _owned_table(table_id, current_user, db)
    try:
        updated = table_service.apply_cell_updates(db, table, payload.updates)
    except TableValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    return CellBatchResult(applied=len(payload.updates), updated_at=updated.updated_at)


@router.delete("/api/tables/{table_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_table(table_id: int, current_user: CurrentUser, db: DbDep) -> None:
    table = _owned_table(table_id, current_user, db)
    table_service.delete_table(db, table)
