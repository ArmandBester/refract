from __future__ import annotations

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.graphs.column import compute_column_graph
from app.graphs.export import RenderedGraphExport, render_graph_export
from app.graphs.grouped import compute_grouped_graph
from app.graphs.models import (
    ColumnGraphInput,
    ColumnGraphParams,
    ColumnGraphResult,
    GraphColumnSpec,
    GraphExportDefaultsResult,
    GraphExportParams,
    GroupedGraphInput,
    GroupedGraphParams,
    GroupedGraphResult,
    XyGraphInput,
    XyGraphParams,
    XyGraphResult,
)
from app.graphs.xy import compute_xy_graph
from app.models import DataTable
from app.stats.column_data import column_title


def _column_titles(table: DataTable) -> list[str]:
    return [column_title(column, index) for index, column in enumerate(table.columns)]


def _graph_columns(table: DataTable) -> list[GraphColumnSpec]:
    specs: list[GraphColumnSpec] = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        group = column.get("group")
        specs.append(
            GraphColumnSpec(
                title=column_title(column, index),
                role=role if isinstance(role, str) else "value",
                group=group if isinstance(group, str) else None,
            )
        )
    return specs


def table_to_column_graph_input(table: DataTable) -> ColumnGraphInput:
    return ColumnGraphInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        column_titles=_column_titles(table),
        rows=table.rows,
    )


def table_to_xy_graph_input(table: DataTable) -> XyGraphInput:
    return XyGraphInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=_graph_columns(table),
        rows=table.rows,
    )


def table_to_grouped_graph_input(table: DataTable) -> GroupedGraphInput:
    return GroupedGraphInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=_graph_columns(table),
        rows=table.rows,
    )


def column_graph_table(table: DataTable, params: ColumnGraphParams) -> ColumnGraphResult:
    """Build a column graph figure from a table snapshot."""
    return compute_column_graph(table_to_column_graph_input(table), params)


def xy_graph_table(table: DataTable, params: XyGraphParams) -> XyGraphResult:
    """Build an XY graph figure from a table snapshot."""
    return compute_xy_graph(table_to_xy_graph_input(table), params)


def grouped_graph_table(table: DataTable, params: GroupedGraphParams) -> GroupedGraphResult:
    """Build a grouped bar figure from a table snapshot."""
    return compute_grouped_graph(table_to_grouped_graph_input(table), params)


def export_column_graph_table(
    table: DataTable, params: ColumnGraphParams, export_params: GraphExportParams
) -> RenderedGraphExport:
    result = column_graph_table(table, params)
    return render_graph_export(
        result.figure,
        export_params,
        filename_stem=f"{table.name}-column",
    )


def export_xy_graph_table(
    table: DataTable, params: XyGraphParams, export_params: GraphExportParams
) -> RenderedGraphExport:
    result = xy_graph_table(table, params)
    return render_graph_export(
        result.figure,
        export_params,
        filename_stem=f"{table.name}-xy",
    )


def export_grouped_graph_table(
    table: DataTable, params: GroupedGraphParams, export_params: GraphExportParams
) -> RenderedGraphExport:
    result = grouped_graph_table(table, params)
    return render_graph_export(
        result.figure,
        export_params,
        filename_stem=f"{table.name}-grouped",
    )


def _stored_export_defaults(table: DataTable) -> GraphExportParams | None:
    if table.graph_export_defaults is None:
        return None
    try:
        return GraphExportParams.model_validate(table.graph_export_defaults)
    except ValidationError:
        return None


def get_graph_export_defaults(table: DataTable) -> GraphExportDefaultsResult:
    saved = _stored_export_defaults(table)
    if saved is not None:
        return GraphExportDefaultsResult(table_id=table.id, params=saved, saved=True)
    return GraphExportDefaultsResult(
        table_id=table.id,
        params=GraphExportParams(),
        saved=False,
    )


def save_graph_export_defaults(
    db: Session, table: DataTable, params: GraphExportParams
) -> GraphExportDefaultsResult:
    table.graph_export_defaults = params.model_dump(mode="json")
    db.commit()
    db.refresh(table)
    return GraphExportDefaultsResult(table_id=table.id, params=params, saved=True)


def clear_graph_export_defaults(db: Session, table: DataTable) -> GraphExportDefaultsResult:
    table.graph_export_defaults = None
    db.commit()
    db.refresh(table)
    return GraphExportDefaultsResult(
        table_id=table.id,
        params=GraphExportParams(),
        saved=False,
    )


__all__ = [
    "clear_graph_export_defaults",
    "column_graph_table",
    "export_column_graph_table",
    "export_grouped_graph_table",
    "export_xy_graph_table",
    "get_graph_export_defaults",
    "grouped_graph_table",
    "save_graph_export_defaults",
    "table_to_column_graph_input",
    "table_to_grouped_graph_input",
    "table_to_xy_graph_input",
    "xy_graph_table",
]
