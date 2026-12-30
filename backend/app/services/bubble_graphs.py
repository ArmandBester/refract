from __future__ import annotations

from sqlalchemy.orm import Session

from app.graphs.bubble import compute_bubble_graph
from app.graphs.bubble_models import (
    BubbleGraphInput,
    BubbleGraphParams,
    BubbleGraphResult,
    BubbleGraphSettingsResult,
)
from app.graphs.export import RenderedGraphExport, render_graph_export
from app.graphs.models import GraphExportParams, GraphInputError
from app.models import DataTable
from app.services.graphs import (
    clear_graph_settings,
    store_graph_settings,
    stored_graph_settings,
)


def table_to_bubble_graph_input(table: DataTable) -> BubbleGraphInput:
    from app.stats.column_data import column_title

    columns = []
    for index, column in enumerate(table.columns):
        role = column.get("role")
        group = column.get("group")
        title = column_title(column, index)
        from app.graphs.models import GraphColumnSpec

        columns.append(
            GraphColumnSpec(
                title=title,
                role=role if isinstance(role, str) else "value",
                group=group if isinstance(group, str) else None,
            )
        )
    return BubbleGraphInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        columns=columns,
        rows=table.rows,
    )


def _require_bubble_table(table: DataTable) -> None:
    if table.kind != "multiple_variables":
        raise GraphInputError("Bubble plots are supported for Multiple variables tables.")


def bubble_graph_table(
    table: DataTable, params: BubbleGraphParams
) -> BubbleGraphResult:
    """Build a bubble plot figure from a table snapshot."""
    _require_bubble_table(table)
    data = table_to_bubble_graph_input(table)
    return compute_bubble_graph(data, params)


def export_bubble_graph_table(
    table: DataTable,
    params: BubbleGraphParams,
    export_params: GraphExportParams,
    *,
    figure: str = "bubble",
) -> RenderedGraphExport:
    result = bubble_graph_table(table, params)
    if "influence" in figure.lower().replace("-", "_"):
        if result.influence_plot is None:
            raise GraphInputError("No influence plot is available for this bubble plot.")
        return render_graph_export(
            result.influence_plot,
            export_params,
            filename_stem=f"{table.name}-bubble-trend-influence",
        )
    return render_graph_export(
        result.figure,
        export_params,
        filename_stem=f"{table.name}-bubble",
    )


def export_bubble_influence_graph_table(
    table: DataTable, params: BubbleGraphParams, export_params: GraphExportParams
) -> RenderedGraphExport:
    return export_bubble_graph_table(
        table, params, export_params, figure="influence_plot"
    )


def get_bubble_graph_settings(table: DataTable) -> BubbleGraphSettingsResult:
    _require_bubble_table(table)
    saved = stored_graph_settings(table, BubbleGraphParams)
    if saved is not None:
        return BubbleGraphSettingsResult(table_id=table.id, params=saved, saved=True)
    return BubbleGraphSettingsResult(
        table_id=table.id, params=BubbleGraphParams(), saved=False
    )


def save_bubble_graph_settings(
    db: Session, table: DataTable, params: BubbleGraphParams
) -> BubbleGraphSettingsResult:
    _require_bubble_table(table)
    store_graph_settings(db, table, params)
    return BubbleGraphSettingsResult(table_id=table.id, params=params, saved=True)


def clear_bubble_graph_settings(
    db: Session, table: DataTable
) -> BubbleGraphSettingsResult:
    _require_bubble_table(table)
    clear_graph_settings(db, table)
    return BubbleGraphSettingsResult(
        table_id=table.id, params=BubbleGraphParams(), saved=False
    )


__all__ = [
    "bubble_graph_table",
    "clear_bubble_graph_settings",
    "export_bubble_graph_table",
    "get_bubble_graph_settings",
    "save_bubble_graph_settings",
    "table_to_bubble_graph_input",
]
