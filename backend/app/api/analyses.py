from __future__ import annotations

from fastapi import APIRouter, Body, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, DbDep
from app.models import DataTable, User
from app.services import analyses as analysis_service
from app.services import tables as table_service
from app.stats.descriptive import (
    DescriptiveInputError,
    DescriptiveParams,
    DescriptiveResult,
)
from app.stats.kruskal_wallis import (
    KruskalWallisInputError,
    KruskalWallisParams,
    KruskalWallisResult,
)
from app.stats.multiple_t import (
    MultipleTInputError,
    MultipleTParams,
    MultipleTResult,
)
from app.stats.one_sample import (
    OneSampleInputError,
    OneSampleParams,
    OneSampleResult,
)
from app.stats.one_way_anova import (
    OneWayAnovaInputError,
    OneWayAnovaParams,
    OneWayAnovaResult,
)
from app.stats.rout import RoutInputError, RoutParams, RoutResult
from app.stats.two_group import (
    TwoGroupInputError,
    TwoGroupParams,
    TwoGroupResult,
)

router = APIRouter(tags=["analyses"])


def _get_owned_table(current_user: User, db: Session, table_id: int) -> DataTable:
    table = table_service.get_table(db, current_user.id, table_id)
    if table is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Table not found")
    return table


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
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else DescriptiveParams()
    try:
        return analysis_service.describe_table(table, resolved)
    except DescriptiveInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


@router.post(
    "/api/tables/{table_id}/analyses/one-sample",
    response_model=OneSampleResult,
)
def one_sample_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    params: OneSampleParams | None = Body(default=None),
) -> OneSampleResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else OneSampleParams()
    try:
        return analysis_service.one_sample_table(table, resolved)
    except OneSampleInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


@router.post(
    "/api/tables/{table_id}/analyses/rout",
    response_model=RoutResult,
)
def rout_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    params: RoutParams | None = Body(default=None),
) -> RoutResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else RoutParams()
    try:
        return analysis_service.rout_table(table, resolved)
    except RoutInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


@router.post(
    "/api/tables/{table_id}/analyses/multiple-t-tests",
    response_model=MultipleTResult,
)
def multiple_t_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    params: MultipleTParams | None = Body(default=None),
) -> MultipleTResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else MultipleTParams()
    try:
        return analysis_service.multiple_t_table(table, resolved)
    except MultipleTInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


@router.post(
    "/api/tables/{table_id}/analyses/one-way-anova",
    response_model=OneWayAnovaResult,
)
def one_way_anova_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    params: OneWayAnovaParams | None = Body(default=None),
) -> OneWayAnovaResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else OneWayAnovaParams()
    try:
        return analysis_service.one_way_anova_table(table, resolved)
    except OneWayAnovaInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


@router.post(
    "/api/tables/{table_id}/analyses/kruskal-wallis",
    response_model=KruskalWallisResult,
)
def kruskal_wallis_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    params: KruskalWallisParams | None = Body(default=None),
) -> KruskalWallisResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else KruskalWallisParams()
    try:
        return analysis_service.kruskal_wallis_table(table, resolved)
    except KruskalWallisInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


@router.post(
    "/api/tables/{table_id}/analyses/two-group",
    response_model=TwoGroupResult,
)
def two_group_analysis(
    table_id: int,
    current_user: CurrentUser,
    db: DbDep,
    params: TwoGroupParams | None = Body(default=None),
) -> TwoGroupResult:
    table = _get_owned_table(current_user, db, table_id)
    resolved = params if params is not None else TwoGroupParams()
    try:
        return analysis_service.two_group_table(table, resolved)
    except TwoGroupInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
