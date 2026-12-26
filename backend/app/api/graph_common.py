from __future__ import annotations

from fastapi import HTTPException, Response, status
from sqlalchemy.orm import Session

from app.graphs.export import RenderedGraphExport
from app.models import DataTable, User
from app.services import tables as table_service
from app.services.exports import export_file_headers

__all__ = ["export_response", "get_owned_table"]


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
