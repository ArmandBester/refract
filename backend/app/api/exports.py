from __future__ import annotations

from fastapi import APIRouter, HTTPException, Response, status

from app.api.deps import CurrentUser
from app.graphs.export import GraphExportError, render_graph_export
from app.services.exports import (
    AnalysisFigureExportRequest,
    AnalysisTableExportRequest,
    export_file_headers,
    render_table_export,
)

router = APIRouter(tags=["exports"])


@router.post("/api/exports/figure")
def export_analysis_figure(
    payload: AnalysisFigureExportRequest,
    current_user: CurrentUser,
) -> Response:
    try:
        rendered = render_graph_export(
            payload.figure,
            payload.export,
            filename_stem=payload.filename_stem,
        )
    except GraphExportError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc
    return Response(
        content=rendered.content,
        media_type=rendered.media_type,
        headers=export_file_headers(rendered.filename, rendered.params),
    )


@router.post("/api/exports/table")
def export_analysis_table(
    payload: AnalysisTableExportRequest,
    current_user: CurrentUser,
) -> Response:
    rendered = render_table_export(payload)
    return Response(
        content=rendered.content,
        media_type=rendered.media_type,
        headers=export_file_headers(rendered.filename),
    )
