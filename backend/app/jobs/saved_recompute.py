"""Background worker for bulk stale saved-analysis recompute jobs."""

from __future__ import annotations

import logging

from sqlalchemy.orm import Session, sessionmaker

from app.jobs.analysis_executor import AnalysisExecutor
from app.services import saved_analyses as service

logger = logging.getLogger(__name__)


def run_bulk_recompute_job(
    session_factory: sessionmaker[Session],
    table_id: int,
    analysis_executor: AnalysisExecutor,
) -> None:
    with session_factory() as db:
        try:
            service.run_recompute_job(db, table_id, analysis_executor)
        except Exception as exc:
            logger.exception("Bulk saved-analysis recompute failed for table %s", table_id)
            db.rollback()
            try:
                service.fail_recompute_job(db, table_id, str(exc) or type(exc).__name__)
            except Exception:
                logger.exception("Could not record failure for table %s recompute", table_id)
