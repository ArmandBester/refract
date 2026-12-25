from __future__ import annotations

import logging
from typing import Literal, cast

from fastapi import APIRouter, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import AnalysisExecutorDep, CurrentUser, DbDep
from app.api.schemas import (
    SavedAnalysisCreate,
    SavedAnalysisDetailOut,
    SavedAnalysisRecomputeItemOut,
    SavedAnalysisRecomputeJobOut,
    SavedAnalysisRecomputeUndoOut,
    SavedAnalysisSummaryOut,
    SavedAnalysisUpdate,
)
from app.jobs.saved_recompute import run_bulk_recompute_job
from app.models import DataTable, SavedAnalysis, SavedAnalysisRecomputeJob, User
from app.services import saved_analyses as service
from app.services import tables as table_service
from app.services.saved_analyses import SavedAnalysisError

logger = logging.getLogger(__name__)

router = APIRouter(tags=["saved-analyses"])


def _get_owned_table(current_user: User, db: Session, table_id: int) -> DataTable:
    table = table_service.get_table(db, current_user.id, table_id)
    if table is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Table not found")
    return table


def _get_owned_saved(db: Session, current_user: User, saved_id: int) -> SavedAnalysis:
    saved = service.get_saved_analysis(db, current_user.id, saved_id)
    if saved is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Saved analysis not found"
        )
    return saved


def _summary(saved: SavedAnalysis, table: DataTable) -> SavedAnalysisSummaryOut:
    return SavedAnalysisSummaryOut(
        id=saved.id,
        table_id=saved.table_id,
        analysis_key=saved.analysis_key,
        analysis_label=service.analysis_label(saved.analysis_key),
        title=saved.title,
        summary=saved.summary,
        pinned=saved.pinned,
        stale=service.is_stale(table, saved),
        pinned_at=saved.pinned_at,
        created_at=saved.created_at,
        updated_at=saved.updated_at,
    )


def _job_out(job: SavedAnalysisRecomputeJob) -> SavedAnalysisRecomputeJobOut:
    return SavedAnalysisRecomputeJobOut(
        table_id=job.table_id,
        status=cast("Literal['running', 'completed', 'failed', 'cancelled']", job.status),
        total_stale=job.total_stale,
        processed=job.processed,
        recomputed=job.recomputed,
        failed=job.failed,
        skipped=job.skipped,
        changed=job.changed,
        undo_available=job.undo_available,
        cancel_requested=job.cancel_requested,
        items=[SavedAnalysisRecomputeItemOut.model_validate(item) for item in job.items],
        error=job.error,
    )


def _detail(saved: SavedAnalysis, table: DataTable) -> SavedAnalysisDetailOut:
    base = _summary(saved, table).model_dump()
    return SavedAnalysisDetailOut(**base, params=saved.params, result=saved.result)


@router.get(
    "/api/tables/{table_id}/saved-analyses",
    response_model=list[SavedAnalysisSummaryOut],
)
def list_saved_analyses(
    table_id: int, current_user: CurrentUser, db: DbDep
) -> list[SavedAnalysisSummaryOut]:
    table = _get_owned_table(current_user, db, table_id)
    return [_summary(saved, table) for saved in service.list_saved_analyses(db, table)]


@router.post(
    "/api/tables/{table_id}/saved-analyses",
    response_model=SavedAnalysisSummaryOut,
    status_code=status.HTTP_201_CREATED,
)
def create_saved_analysis(
    table_id: int,
    payload: SavedAnalysisCreate,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
) -> SavedAnalysisSummaryOut:
    table = _get_owned_table(current_user, db, table_id)
    try:
        saved = service.create_saved_analysis(db, table, payload, executor)
    except SavedAnalysisError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    return _summary(saved, table)


@router.post(
    "/api/tables/{table_id}/saved-analyses/recompute-stale",
    response_model=SavedAnalysisRecomputeJobOut,
    status_code=status.HTTP_202_ACCEPTED,
)
def recompute_stale_saved_analyses(
    table_id: int,
    request: Request,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
) -> SavedAnalysisRecomputeJobOut:
    table = _get_owned_table(current_user, db, table_id)
    job, should_start = service.start_recompute_job(db, table)
    if should_start:
        try:
            request.app.state.recompute_executor.submit(
                run_bulk_recompute_job, request.app.state.session_factory, table.id, executor
            )
        except Exception as exc:
            logger.exception("Could not submit bulk recompute job for table %s", table.id)
            service.fail_recompute_job(db, table.id, str(exc) or type(exc).__name__)
    return _job_out(job)


@router.get(
    "/api/tables/{table_id}/saved-analyses/recompute-stale",
    response_model=SavedAnalysisRecomputeJobOut,
)
def get_stale_recompute_job(
    table_id: int, current_user: CurrentUser, db: DbDep
) -> SavedAnalysisRecomputeJobOut:
    table = _get_owned_table(current_user, db, table_id)
    job = service.get_recompute_job(db, table.id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No bulk recompute job",
        )
    return _job_out(job)


@router.post(
    "/api/tables/{table_id}/saved-analyses/recompute-stale/cancel",
    response_model=SavedAnalysisRecomputeJobOut,
    status_code=status.HTTP_202_ACCEPTED,
)
def cancel_stale_recompute(
    table_id: int, current_user: CurrentUser, db: DbDep
) -> SavedAnalysisRecomputeJobOut:
    table = _get_owned_table(current_user, db, table_id)
    job = service.cancel_recompute_job(db, table.id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No bulk recompute job",
        )
    if job.status != "running":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No bulk recompute is running",
        )
    return _job_out(job)


@router.post(
    "/api/tables/{table_id}/saved-analyses/recompute-stale/undo",
    response_model=SavedAnalysisRecomputeUndoOut,
)
def undo_stale_recompute(
    table_id: int, current_user: CurrentUser, db: DbDep
) -> SavedAnalysisRecomputeUndoOut:
    table = _get_owned_table(current_user, db, table_id)
    job = service.get_recompute_job(db, table.id)
    if job is not None and job.status == "running":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A bulk recompute is in progress",
        )
    batch = service.get_recompute_batch(db, table.id)
    if batch is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No bulk recompute to undo",
        )
    restored, skipped = service.undo_recompute_batch(db, table, batch)
    return SavedAnalysisRecomputeUndoOut(
        table_id=table.id,
        restored=restored,
        skipped=skipped,
    )


@router.get("/api/saved-analyses/{saved_id}", response_model=SavedAnalysisDetailOut)
def get_saved_analysis(
    saved_id: int, current_user: CurrentUser, db: DbDep
) -> SavedAnalysisDetailOut:
    saved = _get_owned_saved(db, current_user, saved_id)
    return _detail(saved, saved.table)


@router.patch("/api/saved-analyses/{saved_id}", response_model=SavedAnalysisSummaryOut)
def update_saved_analysis(
    saved_id: int,
    payload: SavedAnalysisUpdate,
    current_user: CurrentUser,
    db: DbDep,
) -> SavedAnalysisSummaryOut:
    saved = _get_owned_saved(db, current_user, saved_id)
    try:
        updated = service.update_saved_analysis(db, saved, payload)
    except SavedAnalysisError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    return _summary(updated, updated.table)


@router.post(
    "/api/saved-analyses/{saved_id}/recompute",
    response_model=SavedAnalysisSummaryOut,
)
def recompute_saved_analysis(
    saved_id: int,
    current_user: CurrentUser,
    db: DbDep,
    executor: AnalysisExecutorDep,
) -> SavedAnalysisSummaryOut:
    saved = _get_owned_saved(db, current_user, saved_id)
    try:
        updated = service.recompute_saved_analysis(db, saved, executor)
    except SavedAnalysisError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    return _summary(updated, updated.table)


@router.delete("/api/saved-analyses/{saved_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_saved_analysis(saved_id: int, current_user: CurrentUser, db: DbDep) -> None:
    saved = _get_owned_saved(db, current_user, saved_id)
    service.delete_saved_analysis(db, saved)
