from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from app.api.deps import CurrentUser, DbDep
from app.services import projects as project_service
from app.stats.power_anova import compute_power_anova
from app.stats.power_anova_models import PowerAnovaParams, PowerAnovaResult
from app.stats.power_chisq import compute_power_chisq
from app.stats.power_chisq_models import PowerChiSquareParams, PowerChiSquareResult
from app.stats.power_corr import compute_power_corr
from app.stats.power_corr_models import PowerCorrelationParams, PowerCorrelationResult
from app.stats.power_ttest import compute_power_ttest
from app.stats.power_ttest_models import PowerTTestParams, PowerTTestResult

router = APIRouter(tags=["power"])


@router.post("/api/projects/{project_id}/power/t-test", response_model=PowerTTestResult)
def compute_project_power_ttest(
    project_id: int,
    payload: PowerTTestParams,
    current_user: CurrentUser,
    db: DbDep,
) -> PowerTTestResult:
    project = project_service.get_project(db, current_user.id, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    try:
        return compute_power_ttest(payload)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


@router.post("/api/projects/{project_id}/power/chi-square", response_model=PowerChiSquareResult)
def compute_project_power_chisq(
    project_id: int,
    payload: PowerChiSquareParams,
    current_user: CurrentUser,
    db: DbDep,
) -> PowerChiSquareResult:
    project = project_service.get_project(db, current_user.id, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    try:
        return compute_power_chisq(payload)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


@router.post("/api/projects/{project_id}/power/anova", response_model=PowerAnovaResult)
def compute_project_power_anova(
    project_id: int,
    payload: PowerAnovaParams,
    current_user: CurrentUser,
    db: DbDep,
) -> PowerAnovaResult:
    project = project_service.get_project(db, current_user.id, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    try:
        return compute_power_anova(payload)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


@router.post("/api/projects/{project_id}/power/correlation", response_model=PowerCorrelationResult)
def compute_project_power_corr(
    project_id: int,
    payload: PowerCorrelationParams,
    current_user: CurrentUser,
    db: DbDep,
) -> PowerCorrelationResult:
    project = project_service.get_project(db, current_user.id, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    try:
        return compute_power_corr(payload)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
