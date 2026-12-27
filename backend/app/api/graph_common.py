from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import HTTPException, Response, status
from sqlalchemy.orm import Session

from app.graphs.export import GraphExportError, RenderedGraphExport
from app.graphs.models import GraphInputError
from app.jobs.analysis_executor import (
    AnalysisInputError,
    AnalysisMemoryLimitError,
    AnalysisTimeoutError,
    AnalysisWorkerError,
)
from app.models import DataTable, User
from app.services import tables as table_service
from app.services.exports import export_file_headers

__all__ = ["export_response", "get_owned_table", "graph_errors"]


@contextmanager
def graph_errors() -> Iterator[None]:
    """Map graph compute, analysis, and export failures to HTTP responses."""
    try:
        yield
    except (GraphInputError, AnalysisInputError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    except AnalysisTimeoutError as exc:
        raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail=str(exc)) from exc
    except (AnalysisMemoryLimitError, AnalysisWorkerError, GraphExportError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc


def get_owned_table(current_user: User, db: Session, table_id: int) -> DataTable:
    table = table_service.get_table(db, current_user.id, table_id)
    if table is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Table not found")
    return table


def export_response(rendered: RenderedGraphExport) -> Response:
    return Response(
        content=rendered.content,
        media_type=rendered.media_type,
        headers=export_file_headers(rendered.filename, rendered.params),
    )
