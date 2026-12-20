from __future__ import annotations

from fastapi import APIRouter, Body, HTTPException, status

from app.api.deps import CurrentUser, DbDep
from app.services import analyses as analysis_service
from app.services import tables as table_service
from app.stats.descriptive import (
    DescriptiveInputError,
    DescriptiveParams,
    DescriptiveResult,
)

router = APIRouter(tags=["analyses"])


@router.post(
    "/api/tables/{table_id}/analyses/descriptive",
    response_model=DescriptiveResult,
)
def descriptive_statistics(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    params: DescriptiveParams | None = Body(default=None),
) -> DescriptiveResult:
    table = table_service.get_table(db, current_user.id, table_id)
    if table is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Table not found")
    resolved = params if params is not None else DescriptiveParams()
    try:
        return analysis_service.describe_table(table, resolved)
    except DescriptiveInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
