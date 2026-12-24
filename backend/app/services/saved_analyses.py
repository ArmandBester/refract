from __future__ import annotations

import copy
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, ValidationError
from sqlalchemy import case, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import ObjectDeletedError

from app.api.schemas import (
    SavedAnalysisCreate,
    SavedAnalysisUpdate,
)
from app.models import (
    DataTable,
    Project,
    SavedAnalysis,
    SavedAnalysisRecomputeBatch,
    SavedAnalysisRecomputeJob,
)
from app.services.analysis_inputs import analysis_input_fingerprint
from app.services.analysis_registry import ANALYSIS_SPECS, AnalysisSpec

MAX_SAVED_ANALYSES = 50
_SKIP_MESSAGES = {
    "changed": "Saved analysis changed after the bulk recompute started; it was not overwritten.",
    "deleted": "Saved analysis was deleted after the bulk recompute started.",
}


class SavedAnalysisError(ValueError):
    """Raised when saved analysis input or limits are invalid."""


def input_fingerprint(table: DataTable, analysis_key: str, params: dict[str, Any]) -> str:
    return analysis_input_fingerprint(table.kind, table.columns, table.rows, analysis_key, params)


def is_stale(table: DataTable, saved: SavedAnalysis) -> bool:
    return saved.table_fingerprint != input_fingerprint(table, saved.analysis_key, saved.params)


def analysis_label(analysis_key: str) -> str:
    spec = ANALYSIS_SPECS.get(analysis_key)
    return spec.label if spec is not None else analysis_key


def get_saved_analysis(db: Session, owner_id: int, saved_id: int) -> SavedAnalysis | None:
    return db.scalar(
        select(SavedAnalysis)
        .join(DataTable)
        .join(Project)
        .where(SavedAnalysis.id == saved_id, Project.owner_id == owner_id)
    )


def list_saved_analyses(db: Session, table: DataTable) -> list[SavedAnalysis]:
    pinned_order = case((SavedAnalysis.pinned.is_(True), 0), else_=1)
    pinned_at_order = case((SavedAnalysis.pinned_at.is_(None), 1), else_=0)
    stmt = (
        select(SavedAnalysis)
        .where(SavedAnalysis.table_id == table.id)
        .order_by(
            pinned_order,
            pinned_at_order,
            SavedAnalysis.pinned_at.desc(),
            SavedAnalysis.updated_at.desc(),
            SavedAnalysis.id.desc(),
        )
    )
    return list(db.scalars(stmt).all())


def _spec_for(analysis_key: str) -> AnalysisSpec:
    spec = ANALYSIS_SPECS.get(analysis_key)
    if spec is None:
        raise SavedAnalysisError(f"Unknown analysis key: {analysis_key}")
    return spec


def _run_analysis(
    table: DataTable, analysis_key: str, params_payload: Any
) -> tuple[AnalysisSpec, dict[str, Any], dict[str, Any], str]:
    spec = _spec_for(analysis_key)
    try:
        resolved = spec.params_model.model_validate(params_payload)
    except ValidationError as exc:
        first = exc.errors()[0]["msg"] if exc.errors() else str(exc)
        raise SavedAnalysisError(f"Invalid analysis parameters: {first}") from exc
    try:
        result: BaseModel = spec.run(table, resolved)
    except ValueError as exc:
        raise SavedAnalysisError(str(exc)) from exc
    summary = getattr(result, "summary", "")
    result_payload = result.model_dump(mode="json")
    params_resolved = resolved.model_dump(mode="json")
    return spec, params_resolved, result_payload, summary if isinstance(summary, str) else ""


def create_saved_analysis(
    db: Session, table: DataTable, payload: SavedAnalysisCreate
) -> SavedAnalysis:
    spec = _spec_for(payload.analysis_key)
    count = db.scalar(
        select(func.count()).select_from(SavedAnalysis).where(SavedAnalysis.table_id == table.id)
    )
    if (count or 0) >= MAX_SAVED_ANALYSES:
        raise SavedAnalysisError(f"A table can have at most {MAX_SAVED_ANALYSES} saved analyses.")
    _, params_resolved, result_payload, summary = _run_analysis(
        table, payload.analysis_key, payload.params
    )
    title = payload.title.strip() if payload.title is not None else spec.label
    if not title:
        raise SavedAnalysisError("Title cannot be blank.")
    now = datetime.now(UTC)
    saved = SavedAnalysis(
        table_id=table.id,
        analysis_key=payload.analysis_key,
        title=title,
        params=params_resolved,
        result=result_payload,
        summary=summary,
        table_fingerprint=input_fingerprint(table, payload.analysis_key, params_resolved),
        pinned=payload.pinned,
        pinned_at=now if payload.pinned else None,
    )
    db.add(saved)
    db.commit()
    db.refresh(saved)
    return saved


def update_saved_analysis(
    db: Session, saved: SavedAnalysis, payload: SavedAnalysisUpdate
) -> SavedAnalysis:
    changed = False
    if payload.title is not None:
        title = payload.title.strip()
        if not title:
            raise SavedAnalysisError("Title cannot be blank.")
        saved.title = title
        changed = True
    if payload.pinned is not None:
        if payload.pinned and not saved.pinned:
            saved.pinned_at = datetime.now(UTC)
        elif not payload.pinned:
            saved.pinned_at = None
        saved.pinned = payload.pinned
        changed = True
    if changed:
        saved.version += 1
    db.commit()
    db.refresh(saved)
    return saved


def recompute_saved_analysis(db: Session, saved: SavedAnalysis) -> SavedAnalysis:
    table = saved.table
    _, params_resolved, result_payload, summary = _run_analysis(
        table, saved.analysis_key, saved.params
    )
    saved.params = params_resolved
    saved.result = result_payload
    saved.summary = summary
    saved.table_fingerprint = input_fingerprint(table, saved.analysis_key, params_resolved)
    saved.version += 1
    db.commit()
    db.refresh(saved)
    return saved


def _store_recompute_batch(db: Session, table: DataTable, entries: list[dict[str, Any]]) -> None:
    batch = db.scalar(
        select(SavedAnalysisRecomputeBatch).where(SavedAnalysisRecomputeBatch.table_id == table.id)
    )
    if not entries:
        if batch is not None:
            db.delete(batch)
    elif batch is None:
        db.add(SavedAnalysisRecomputeBatch(table_id=table.id, entries=entries))
    else:
        batch.entries = entries
    db.commit()


def get_recompute_batch(db: Session, table_id: int) -> SavedAnalysisRecomputeBatch | None:
    return db.scalar(
        select(SavedAnalysisRecomputeBatch).where(SavedAnalysisRecomputeBatch.table_id == table_id)
    )


def get_recompute_job(db: Session, table_id: int) -> SavedAnalysisRecomputeJob | None:
    return db.scalar(
        select(SavedAnalysisRecomputeJob).where(SavedAnalysisRecomputeJob.table_id == table_id)
    )


def _stale_saved_analyses(db: Session, table: DataTable) -> list[SavedAnalysis]:
    return [saved for saved in list_saved_analyses(db, table) if is_stale(table, saved)]


def start_recompute_job(db: Session, table: DataTable) -> tuple[SavedAnalysisRecomputeJob, bool]:
    job = get_recompute_job(db, table.id)
    if job is not None and job.status == "running":
        return job, False
    stale_count = len(_stale_saved_analyses(db, table))
    running = stale_count > 0
    values: dict[str, Any] = {
        "status": "running" if running else "completed",
        "total_stale": stale_count,
        "processed": 0,
        "recomputed": 0,
        "failed": 0,
        "skipped": 0,
        "changed": 0,
        "undo_available": False,
        "items": [],
        "error": None,
        "claimed": False,
        "cancel_requested": False,
    }
    if job is None:
        job = SavedAnalysisRecomputeJob(table_id=table.id, **values)
        db.add(job)
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            existing = get_recompute_job(db, table.id)
            assert existing is not None
            return existing, False
    else:
        claimed_id = db.scalar(
            update(SavedAnalysisRecomputeJob)
            .where(
                SavedAnalysisRecomputeJob.id == job.id,
                SavedAnalysisRecomputeJob.status != "running",
            )
            .values(**values)
            .returning(SavedAnalysisRecomputeJob.id)
            .execution_options(synchronize_session=False)
        )
        if claimed_id is None:
            db.rollback()
            current = get_recompute_job(db, table.id)
            assert current is not None
            return current, False
    _store_recompute_batch(db, table, [])
    db.refresh(job)
    return job, running


def _item_payload(
    saved: SavedAnalysis,
    *,
    status: str,
    stale: bool,
    changed_sections: list[str],
    previous_summary: str,
    error: str | None,
    skip_reason: str | None = None,
) -> dict[str, Any]:
    return {
        "id": saved.id,
        "title": saved.title,
        "analysis_key": saved.analysis_key,
        "analysis_label": analysis_label(saved.analysis_key),
        "status": status,
        "stale": stale,
        "changed": bool(changed_sections),
        "changed_sections": changed_sections,
        "previous_summary": previous_summary,
        "summary": saved.summary,
        "error": error,
        "skip_reason": skip_reason,
    }


def _not_recomputed_item(
    saved: SavedAnalysis,
    previous_summary: str,
    status: str,
    error: str,
    skip_reason: str | None = None,
) -> dict[str, Any]:
    return _item_payload(
        saved,
        status=status,
        stale=True,
        changed_sections=[],
        previous_summary=previous_summary,
        error=error,
        skip_reason=skip_reason,
    )


def _skipped_item(
    saved: SavedAnalysis, previous_summary: str, reason: str
) -> dict[str, Any]:
    return _not_recomputed_item(
        saved, previous_summary, "skipped", _SKIP_MESSAGES[reason], reason
    )


def _recompute_one(
    db: Session, table: DataTable, saved: SavedAnalysis, expected_version: int
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    previous_summary = saved.summary
    try:
        previous_result = saved.result
    except ObjectDeletedError:
        return _skipped_item(saved, previous_summary, "deleted"), None
    previous_snapshot = {
        "saved_id": saved.id,
        "result": previous_result,
        "summary": previous_summary,
        "table_fingerprint": saved.table_fingerprint,
        "version": expected_version + 1,
    }
    try:
        _, params_resolved, result_payload, summary = _run_analysis(
            table, saved.analysis_key, saved.params
        )
    except SavedAnalysisError as exc:
        return _not_recomputed_item(saved, previous_summary, "failed", str(exc)), None
    changed_sections = sorted(
        key
        for key in set(previous_result) | set(result_payload)
        if previous_result.get(key) != result_payload.get(key)
    )
    fingerprint = input_fingerprint(table, saved.analysis_key, params_resolved)
    saved_id = db.scalar(
        update(SavedAnalysis)
        .where(SavedAnalysis.id == saved.id, SavedAnalysis.version == expected_version)
        .values(
            params=params_resolved,
            result=result_payload,
            summary=summary,
            table_fingerprint=fingerprint,
            version=expected_version + 1,
        )
        .returning(SavedAnalysis.id)
        .execution_options(synchronize_session=False)
    )
    db.commit()
    if saved_id is None:
        exists = db.scalar(select(SavedAnalysis.id).where(SavedAnalysis.id == saved.id))
        reason = "deleted" if exists is None else "changed"
        return _skipped_item(saved, previous_summary, reason), None
    db.refresh(saved)
    item = _item_payload(
        saved,
        status="recomputed",
        stale=False,
        changed_sections=changed_sections,
        previous_summary=previous_summary,
        error=None,
    )
    return item, previous_snapshot


def _cancel_requested(db: Session, job_id: int) -> bool:
    return bool(
        db.scalar(
            select(SavedAnalysisRecomputeJob.cancel_requested).where(
                SavedAnalysisRecomputeJob.id == job_id
            )
        )
    )


def cancel_recompute_job(db: Session, table_id: int) -> SavedAnalysisRecomputeJob | None:
    job = get_recompute_job(db, table_id)
    if job is None or job.status != "running":
        return job
    db.execute(
        update(SavedAnalysisRecomputeJob)
        .where(
            SavedAnalysisRecomputeJob.id == job.id,
            SavedAnalysisRecomputeJob.status == "running",
        )
        .values(cancel_requested=True)
        .execution_options(synchronize_session=False)
    )
    db.commit()
    db.refresh(job)
    return job


def _table_snapshot(table: DataTable) -> DataTable:
    return DataTable(
        id=table.id,
        name=table.name,
        kind=table.kind,
        columns=copy.deepcopy(table.columns),
        rows=copy.deepcopy(table.rows),
    )


def run_recompute_job(db: Session, table_id: int) -> None:
    claimed_id = db.scalar(
        update(SavedAnalysisRecomputeJob)
        .where(
            SavedAnalysisRecomputeJob.table_id == table_id,
            SavedAnalysisRecomputeJob.status == "running",
            SavedAnalysisRecomputeJob.claimed.is_(False),
        )
        .values(claimed=True)
        .returning(SavedAnalysisRecomputeJob.id)
    )
    db.commit()
    if claimed_id is None:
        return
    job = db.get(SavedAnalysisRecomputeJob, claimed_id)
    table = db.get(DataTable, table_id)
    if job is None or table is None or job.status != "running":
        return
    table = _table_snapshot(table)
    stale = _stale_saved_analyses(db, table)
    job.total_stale = len(stale)
    db.commit()
    undo_entries: list[dict[str, Any]] = []
    for saved in stale:
        if _cancel_requested(db, job.id):
            break
        item, undo_entry = _recompute_one(db, table, saved, saved.version)
        if undo_entry is not None:
            undo_entries.append(undo_entry)
        job.items = [*job.items, item]
        job.processed += 1
        if item["status"] == "recomputed":
            job.recomputed += 1
            if item["changed"]:
                job.changed += 1
            job.undo_available = True
        elif item["status"] == "skipped":
            job.skipped += 1
        else:
            job.failed += 1
        if undo_entry is not None:
            _store_recompute_batch(db, table, undo_entries)
        else:
            db.commit()
    cancelled = _cancel_requested(db, job.id) and job.processed < job.total_stale
    job.status = "cancelled" if cancelled else "completed"
    db.commit()


def fail_recompute_job(db: Session, table_id: int, message: str) -> None:
    job = get_recompute_job(db, table_id)
    if job is None or job.status != "running":
        return
    job.status = "failed"
    job.error = message
    db.commit()


def interrupt_running_recompute_jobs(db: Session) -> None:
    jobs = db.scalars(
        select(SavedAnalysisRecomputeJob).where(SavedAnalysisRecomputeJob.status == "running")
    )
    for job in jobs:
        job.status = "failed"
        job.error = "Interrupted by backend restart. Start the recompute again."
    db.commit()


def undo_recompute_batch(
    db: Session, table: DataTable, batch: SavedAnalysisRecomputeBatch
) -> tuple[int, int]:
    saved_by_id = {saved.id: saved for saved in list_saved_analyses(db, table)}
    restored = 0
    for entry in batch.entries:
        saved = saved_by_id.get(int(entry["saved_id"]))
        if saved is None or entry.get("version") != saved.version:
            continue
        saved.result = entry["result"]
        saved.summary = entry["summary"]
        saved.table_fingerprint = entry["table_fingerprint"]
        saved.version += 1
        restored += 1
    job = get_recompute_job(db, table.id)
    if job is not None:
        job.undo_available = False
    db.flush()
    db.delete(batch)
    db.commit()
    return restored, len(batch.entries) - restored


def delete_saved_analysis(db: Session, saved: SavedAnalysis) -> None:
    db.delete(saved)
    db.commit()
