"""Static image rendering for graph exports."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

import plotly.graph_objects as go
import plotly.io as pio

from app.graphs.models import FigurePayload, GraphExportFormat, GraphExportParams

__all__ = [
    "GraphExportError",
    "MEDIA_TYPES",
    "RenderedGraphExport",
    "render_graph_export",
    "safe_filename_part",
]

LOGICAL_DPI = 96.0
MEDIA_TYPES: dict[GraphExportFormat, str] = {
    "png": "image/png",
    "svg": "image/svg+xml",
    "pdf": "application/pdf",
}


class GraphExportError(RuntimeError):
    """Raised when the static renderer cannot produce an export file."""


@dataclass(frozen=True)
class RenderedGraphExport:
    content: bytes
    media_type: str
    filename: str
    params: GraphExportParams


def safe_filename_part(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", normalized.strip()).strip("-._")
    return cleaned[:80] or "graph"


def _figure_from_payload(figure: FigurePayload) -> go.Figure:
    return go.Figure(data=figure.data, layout=figure.layout)


def render_graph_export(
    figure: FigurePayload,
    params: GraphExportParams,
    *,
    filename_stem: str,
) -> RenderedGraphExport:
    """Render a Plotly figure payload to PNG, SVG, or PDF bytes.

    ``width_inches``/``height_inches`` define a logical 96-dpi Plotly canvas. For PNG,
    ``scale`` applies ``dpi / 96`` so the raster resolution reflects ``dpi``; SVG and PDF
    stay vector at the physical size implied by the logical canvas (CSS px for SVG and
    72-point inches for PDF).
    """
    plotly_figure = _figure_from_payload(figure)
    logical_width = max(1, round(params.width_inches * LOGICAL_DPI))
    logical_height = max(1, round(params.height_inches * LOGICAL_DPI))
    scale = params.dpi / LOGICAL_DPI if params.format == "png" else 1.0
    try:
        raw = pio.to_image(
            plotly_figure,
            format=params.format,
            width=logical_width,
            height=logical_height,
            scale=scale,
            validate=True,
        )
    except Exception as exc:  # Kaleido raises several browser/process exception types.
        raise GraphExportError("The graph could not be rendered for export.") from exc
    content = raw.encode("utf-8") if isinstance(raw, str) else raw
    stem = safe_filename_part(filename_stem)
    filename = f"{stem}.{params.format}"
    return RenderedGraphExport(
        content=content,
        media_type=MEDIA_TYPES[params.format],
        filename=filename,
        params=params,
    )
