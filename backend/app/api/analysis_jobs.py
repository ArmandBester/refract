"""Async analysis job routes with Server-Sent Events progress."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import AnalysisJobManagerDep, CurrentUser, DbDep
from app.jobs.analysis_executor import AnalysisInputError
from app.jobs.analysis_jobs import (
    AnalysisJobCapacityError,
    AnalysisJobManager,
    AnalysisJobSnapshot,
    AnalysisJobStatus,
)
from app.models import DataTable, User
from app.services import tables as table_service

router = APIRouter(tags=["analyses"])


class AnalysisJobCreate(BaseModel):
    analysis_key: str
    params: dict[str, Any] = Field(default_factory=dict)


class AnalysisJobOut(BaseModel):
    id: str
    table_id: int
    analysis_key: str
    status: AnalysisJobStatus
    params: dict[str, Any]
    created_at: datetime
    updated_at: datetime
    cached: bool
    error_status: int | None
    error_detail: str | None


def _get_owned_table(current_user: User, db: Session, table_id: int) -> DataTable:
    table = table_service.get_table(db, current_user.id, table_id)
    if table is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Table not found")
    return table


def _job_out(snapshot: AnalysisJobSnapshot) -> AnalysisJobOut:
    return AnalysisJobOut(
        id=snapshot.id,
        table_id=snapshot.table_id,
        analysis_key=snapshot.analysis_key,
        status=snapshot.status,
        params=snapshot.params,
        created_at=snapshot.created_at,
        updated_at=snapshot.updated_at,
        cached=snapshot.cached,
        error_status=snapshot.error_status,
        error_detail=snapshot.error_detail,
    )


def _get_job(manager: AnalysisJobManager, user_id: int, job_id: str) -> AnalysisJobSnapshot:
    snapshot = manager.snapshot(job_id, user_id)
    if snapshot is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis job not found")
    return snapshot


def _sse_event(event: str, data: Any) -> str:
    payload = json.dumps(data, separators=(",", ":"), ensure_ascii=False)
    return f"event: {event}\ndata: {payload}\n\n"


@router.post(
    "/api/tables/{table_id}/analysis-jobs",
    response_model=AnalysisJobOut,
    status_code=status.HTTP_202_ACCEPTED,
)
def create_analysis_job(
    table_id: int,
    payload: AnalysisJobCreate,
    current_user: CurrentUser,
    db: DbDep,
    manager: AnalysisJobManagerDep,
) -> AnalysisJobOut:
    table = _get_owned_table(current_user, db, table_id)
    try:
        snapshot = manager.start(current_user.id, table, payload.analysis_key, payload.params)
    except AnalysisInputError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    except AnalysisJobCapacityError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc
    return _job_out(snapshot)


@router.get("/api/analysis-jobs/{job_id}", response_model=AnalysisJobOut)
def get_analysis_job(
    job_id: str,
    current_user: CurrentUser,
    manager: AnalysisJobManagerDep,
) -> AnalysisJobOut:
    return _job_out(_get_job(manager, current_user.id, job_id))


@router.get("/api/analysis-jobs/{job_id}/result")
def get_analysis_job_result(
    job_id: str,
    current_user: CurrentUser,
    manager: AnalysisJobManagerDep,
) -> JSONResponse:
    snapshot = _get_job(manager, current_user.id, job_id)
    if snapshot.status == "failed":
        raise HTTPException(
            status_code=snapshot.error_status or status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=snapshot.error_detail or "Analysis failed.",
        )
    if snapshot.status != "completed" or snapshot.result is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Analysis job is not finished",
        )
    return JSONResponse(content=snapshot.result)


@router.get("/api/analysis-jobs/{job_id}/events")
async def stream_analysis_job_events(
    job_id: str,
    current_user: CurrentUser,
    manager: AnalysisJobManagerDep,
) -> StreamingResponse:
    initial = _get_job(manager, current_user.id, job_id)

    async def event_stream() -> AsyncIterator[str]:
        snapshot: AnalysisJobSnapshot | None = initial
        last_version = -1
        while True:
            if snapshot is None:
                yield _sse_event("error", {"status": 404, "detail": "Analysis job not found."})
                return
            if snapshot.status == "completed":
                yield _sse_event("result", snapshot.result)
                return
            if snapshot.status == "failed":
                yield _sse_event(
                    "error",
                    {
                        "status": snapshot.error_status or 500,
                        "detail": snapshot.error_detail or "Analysis failed.",
                    },
                )
                return
            if snapshot.version != last_version:
                yield _sse_event("status", _job_out(snapshot).model_dump(mode="json"))
                last_version = snapshot.version
            snapshot = await asyncio.to_thread(
                manager.wait_for_update, job_id, snapshot.version, 1.0
            )

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


__all__ = ["router"]
