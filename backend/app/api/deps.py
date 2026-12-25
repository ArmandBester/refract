from __future__ import annotations

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.jobs.analysis_executor import AnalysisExecutor
from app.jobs.analysis_jobs import AnalysisJobManager
from app.models import User
from app.services.auth import get_user_by_session_token


def get_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def get_db(request: Request) -> Iterator[Session]:
    factory = request.app.state.session_factory
    db: Session = factory()
    try:
        yield db
    finally:
        db.close()


DbDep = Annotated[Session, Depends(get_db)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


def get_analysis_executor(request: Request) -> AnalysisExecutor:
    executor: AnalysisExecutor = request.app.state.analysis_executor
    return executor


AnalysisExecutorDep = Annotated[AnalysisExecutor, Depends(get_analysis_executor)]


def get_analysis_job_manager(request: Request) -> AnalysisJobManager:
    manager: AnalysisJobManager = request.app.state.analysis_job_manager
    return manager


AnalysisJobManagerDep = Annotated[AnalysisJobManager, Depends(get_analysis_job_manager)]


def get_current_user(request: Request, db: DbDep, settings: SettingsDep) -> User:
    if settings.auth_mode == "single_user":
        user = db.scalar(select(User).where(User.username == settings.single_user_username))
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Single-user account is not initialized",
            )
        return user

    raw_token = request.cookies.get(settings.session_cookie_name)
    if not raw_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    user = get_user_by_session_token(db, raw_token)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]

__all__ = [
    "AnalysisExecutorDep",
    "AnalysisJobManagerDep",
    "CurrentUser",
    "DbDep",
    "SettingsDep",
    "get_analysis_executor",
    "get_analysis_job_manager",
    "get_current_user",
]
