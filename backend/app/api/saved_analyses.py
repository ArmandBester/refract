from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, DbDep
from app.api.schemas import (
    SavedAnalysisCreate,
    SavedAnalysisDetailOut,
    SavedAnalysisRecomputeItemOut,
    SavedAnalysisRecomputeStaleOut,
    SavedAnalysisRecomputeUndoOut,
    SavedAnalysisSummaryOut,
    SavedAnalysisUndoItemOut,
    SavedAnalysisUpdate,
)
from app.models import DataTable, SavedAnalysis, User
from app.services import saved_analyses as service
from app.services import tables as table_service
from app.services.analysis_registry import ANALYSIS_SPECS
from app.services.saved_analyses import SavedAnalysisError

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


def _label(analysis_key: str) -> str:
    spec = ANALYSIS_SPECS.get(analysis_key)
    return spec.label if spec is not None else analysis_key


def _summary(saved: SavedAnalysis, current_fingerprint: str) -> SavedAnalysisSummaryOut:
    return SavedAnalysisSummaryOut(
        id=saved.id,
        table_id=saved.table_id,
        analysis_key=saved.analysis_key,
        analysis_label=_label(saved.analysis_key),
        title=saved.title,
        summary=saved.summary,
        pinned=saved.pinned,
        stale=saved.table_fingerprint != current_fingerprint,
        pinned_at=saved.pinned_at,
        created_at=saved.created_at,
        updated_at=saved.updated_at,
    )


def _detail(saved: SavedAnalysis, current_fingerprint: str) -> SavedAnalysisDetailOut:
    base = _summary(saved, current_fingerprint).model_dump()
    return SavedAnalysisDetailOut(**base, params=saved.params, result=saved.result)


@router.get(
    "/api/tables/{table_id}/saved-analyses",
    response_model=list[SavedAnalysisSummaryOut],
)
def list_saved_analyses(
    table_id: int, current_user: CurrentUser, db: DbDep
) -> list[SavedAnalysisSummaryOut]:
    table = _get_owned_table(current_user, db, table_id)
    fingerprint = service.table_fingerprint(table)
    return [_summary(saved, fingerprint) for saved in service.list_saved_analyses(db, table)]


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
) -> SavedAnalysisSummaryOut:
    table = _get_owned_table(current_user, db, table_id)
    try:
        saved = service.create_saved_analysis(db, table, payload)
    except SavedAnalysisError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    return _summary(saved, service.table_fingerprint(table))


@router.post(
    "/api/tables/{table_id}/saved-analyses/recompute-stale",
    response_model=SavedAnalysisRecomputeStaleOut,
)
def recompute_stale_saved_analyses(
    table_id: int, current_user: CurrentUser, db: DbDep
) -> SavedAnalysisRecomputeStaleOut:
    table = _get_owned_table(current_user, db, table_id)
    outcomes = service.recompute_stale_saved_analyses(db, table)
    items = [
        SavedAnalysisRecomputeItemOut(
            id=outcome.saved.id,
            title=outcome.saved.title,
            analysis_key=outcome.saved.analysis_key,
            analysis_label=_label(outcome.saved.analysis_key),
            status=outcome.status,
            stale=outcome.stale,
            changed=bool(outcome.changed_sections),
            changed_sections=outcome.changed_sections,
            previous_summary=outcome.previous_summary,
            summary=outcome.saved.summary,
            error=outcome.error,
        )
        for outcome in outcomes
    ]
    return SavedAnalysisRecomputeStaleOut(
        table_id=table.id,
        total_stale=len(items),
        recomputed=sum(1 for item in items if item.status == "recomputed"),
        failed=sum(1 for item in items if item.status == "failed"),
        changed=sum(1 for item in items if item.changed),
        undo_available=service.has_recompute_undo(db, table.id),
        items=items,
    )


@router.post(
    "/api/tables/{table_id}/saved-analyses/recompute-stale/undo",
    response_model=SavedAnalysisRecomputeUndoOut,
)
def undo_stale_recompute(
    table_id: int, current_user: CurrentUser, db: DbDep
) -> SavedAnalysisRecomputeUndoOut:
    table = _get_owned_table(current_user, db, table_id)
    batch = service.get_recompute_batch(db, table.id)
    if batch is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No bulk recompute to undo",
        )
    outcomes = service.undo_recompute_batch(db, table, batch)
    items = [
        SavedAnalysisUndoItemOut(
            id=outcome.saved_id,
            title=outcome.title,
            status=outcome.status,
            reason=outcome.reason,
        )
        for outcome in outcomes
    ]
    return SavedAnalysisRecomputeUndoOut(
        table_id=table.id,
        restored=sum(1 for item in items if item.status == "restored"),
        skipped=sum(1 for item in items if item.status == "skipped"),
        items=items,
    )


@router.get("/api/saved-analyses/{saved_id}", response_model=SavedAnalysisDetailOut)
def get_saved_analysis(
    saved_id: int, current_user: CurrentUser, db: DbDep
) -> SavedAnalysisDetailOut:
    saved = _get_owned_saved(db, current_user, saved_id)
    return _detail(saved, service.table_fingerprint(saved.table))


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
    return _summary(updated, service.table_fingerprint(updated.table))


@router.post(
    "/api/saved-analyses/{saved_id}/recompute",
    response_model=SavedAnalysisSummaryOut,
)
def recompute_saved_analysis(
    saved_id: int, current_user: CurrentUser, db: DbDep
) -> SavedAnalysisSummaryOut:
    saved = _get_owned_saved(db, current_user, saved_id)
    try:
        updated = service.recompute_saved_analysis(db, saved)
    except SavedAnalysisError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    return _summary(updated, service.table_fingerprint(updated.table))


@router.delete("/api/saved-analyses/{saved_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_saved_analysis(saved_id: int, current_user: CurrentUser, db: DbDep) -> None:
    saved = _get_owned_saved(db, current_user, saved_id)
    service.delete_saved_analysis(db, saved)
