from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, ValidationError
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.api.schemas import (
    SavedAnalysisCreate,
    SavedAnalysisUpdate,
)
from app.models import DataTable, Project, SavedAnalysis, SavedAnalysisRecomputeBatch
from app.services.analysis_registry import ANALYSIS_SPECS, AnalysisSpec

MAX_SAVED_ANALYSES = 50


class SavedAnalysisError(ValueError):
    """Raised when saved analysis input or limits are invalid."""


@dataclass
class BulkRecomputeOutcome:
    saved: SavedAnalysis
    status: Literal["recomputed", "failed"]
    previous_summary: str
    changed_sections: list[str]
    error: str | None
    stale: bool


@dataclass
class BulkUndoOutcome:
    saved_id: int
    title: str
    status: Literal["restored", "skipped"]
    reason: str | None


def table_fingerprint(table: DataTable) -> str:
    payload = {"kind": table.kind, "columns": table.columns, "rows": table.rows}
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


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
        table_fingerprint=table_fingerprint(table),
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
    if payload.title is not None:
        title = payload.title.strip()
        if not title:
            raise SavedAnalysisError("Title cannot be blank.")
        saved.title = title
    if payload.pinned is not None:
        if payload.pinned and not saved.pinned:
            saved.pinned_at = datetime.now(UTC)
        elif not payload.pinned:
            saved.pinned_at = None
        saved.pinned = payload.pinned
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
    saved.table_fingerprint = table_fingerprint(table)
    db.commit()
    db.refresh(saved)
    return saved


def _snapshot(saved: SavedAnalysis) -> dict[str, Any]:
    return {
        "params": saved.params,
        "result": saved.result,
        "summary": saved.summary,
        "table_fingerprint": saved.table_fingerprint,
    }


def _replace_recompute_batch(db: Session, table: DataTable, entries: list[dict[str, Any]]) -> None:
    batch = db.scalar(
        select(SavedAnalysisRecomputeBatch).where(SavedAnalysisRecomputeBatch.table_id == table.id)
    )
    if batch is None:
        db.add(SavedAnalysisRecomputeBatch(table_id=table.id, entries=entries))
    else:
        batch.entries = entries
    db.commit()


def has_recompute_undo(db: Session, table_id: int) -> bool:
    batch = db.scalar(
        select(SavedAnalysisRecomputeBatch.id).where(
            SavedAnalysisRecomputeBatch.table_id == table_id
        )
    )
    return batch is not None


def get_recompute_batch(db: Session, table_id: int) -> SavedAnalysisRecomputeBatch | None:
    return db.scalar(
        select(SavedAnalysisRecomputeBatch).where(SavedAnalysisRecomputeBatch.table_id == table_id)
    )


def recompute_stale_saved_analyses(db: Session, table: DataTable) -> list[BulkRecomputeOutcome]:
    fingerprint = table_fingerprint(table)
    outcomes: list[BulkRecomputeOutcome] = []
    undo_entries: list[dict[str, Any]] = []
    for saved in list_saved_analyses(db, table):
        if saved.table_fingerprint == fingerprint:
            continue
        previous_summary = saved.summary
        previous_result = saved.result
        previous_snapshot = _snapshot(saved)
        try:
            _, params_resolved, result_payload, summary = _run_analysis(
                table, saved.analysis_key, saved.params
            )
        except SavedAnalysisError as exc:
            outcomes.append(
                BulkRecomputeOutcome(
                    saved=saved,
                    status="failed",
                    previous_summary=previous_summary,
                    changed_sections=[],
                    error=str(exc),
                    stale=True,
                )
            )
            continue
        changed_sections = sorted(
            key
            for key in set(previous_result) | set(result_payload)
            if previous_result.get(key) != result_payload.get(key)
        )
        saved.params = params_resolved
        saved.result = result_payload
        saved.summary = summary
        saved.table_fingerprint = fingerprint
        db.commit()
        db.refresh(saved)
        undo_entries.append(
            {
                "saved_id": saved.id,
                "title": saved.title,
                "previous": previous_snapshot,
                "recomputed": _snapshot(saved),
            }
        )
        outcomes.append(
            BulkRecomputeOutcome(
                saved=saved,
                status="recomputed",
                previous_summary=previous_summary,
                changed_sections=changed_sections,
                error=None,
                stale=False,
            )
        )
    if undo_entries:
        _replace_recompute_batch(db, table, undo_entries)
    return outcomes


def undo_recompute_batch(
    db: Session, table: DataTable, batch: SavedAnalysisRecomputeBatch
) -> list[BulkUndoOutcome]:
    saved_by_id = {saved.id: saved for saved in list_saved_analyses(db, table)}
    outcomes: list[BulkUndoOutcome] = []
    for entry in batch.entries:
        saved_id = int(entry["saved_id"])
        saved = saved_by_id.get(saved_id)
        title = saved.title if saved is not None else str(entry.get("title", ""))
        if saved is None:
            outcomes.append(
                BulkUndoOutcome(
                    saved_id=saved_id,
                    title=title,
                    status="skipped",
                    reason="The saved analysis was deleted.",
                )
            )
            continue
        if _snapshot(saved) != entry["recomputed"]:
            outcomes.append(
                BulkUndoOutcome(
                    saved_id=saved_id,
                    title=title,
                    status="skipped",
                    reason="The saved analysis changed after the bulk recompute.",
                )
            )
            continue
        previous = entry["previous"]
        saved.params = previous["params"]
        saved.result = previous["result"]
        saved.summary = previous["summary"]
        saved.table_fingerprint = previous["table_fingerprint"]
        outcomes.append(
            BulkUndoOutcome(
                saved_id=saved_id,
                title=title,
                status="restored",
                reason=None,
            )
        )
    db.flush()
    db.delete(batch)
    db.commit()
    return outcomes


def delete_saved_analysis(db: Session, saved: SavedAnalysis) -> None:
    db.delete(saved)
    db.commit()
