from __future__ import annotations

from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session

from app.graphs.column import compute_column_graph
from app.graphs.export import RenderedGraphExport, render_graph_export
from app.graphs.grouped import compute_grouped_graph
from app.graphs.models import (
    ColumnGraphInput,
    ColumnGraphParams,
    ColumnGraphResult,
    ColumnGraphSettingsResult,
    GraphColumnSpec,
    GraphExportDefaultsResult,
    GraphExportParams,
    GraphInputError,
    GroupedGraphInput,
    GroupedGraphParams,
    GroupedGraphResult,
    GroupedGraphSettingsResult,
    VolcanoGraphParams,
    VolcanoGraphResult,
    VolcanoGraphSettingsResult,
    XyGraphInput,
    XyGraphParams,
    XyGraphResult,
    XyGraphSettingsResult,
)
from app.graphs.volcano import compute_volcano_graph
from app.graphs.xy import compute_xy_graph
from app.models import DataTable
from app.services.analyses import table_to_multiple_t_input
from app.stats.column_data import column_title
from app.stats.multiple_t import MultipleTInputError, compute_multiple_t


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


def volcano_graph_table(table: DataTable, params: VolcanoGraphParams) -> VolcanoGraphResult:
    """Build a volcano plot from multiple t tests on a table snapshot."""
    try:
        analysis = compute_multiple_t(table_to_multiple_t_input(table), params.analysis)
    except MultipleTInputError as exc:
        raise GraphInputError(str(exc)) from exc
    return compute_volcano_graph(analysis, params)


def export_column_graph_table(
    table: DataTable, params: ColumnGraphParams, export_params: GraphExportParams
) -> RenderedGraphExport:
    result = column_graph_table(table, params)
    return render_graph_export(
        result.figure,
        export_params,
        filename_stem=f"{table.name}-column",
    )


def export_volcano_graph_table(
    table: DataTable, params: VolcanoGraphParams, export_params: GraphExportParams
) -> RenderedGraphExport:
    result = volcano_graph_table(table, params)
    return render_graph_export(
        result.figure,
        export_params,
        filename_stem=f"{table.name}-volcano",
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


def _require_table_kind(table: DataTable, expected_kind: str) -> None:
    if table.kind != expected_kind:
        label = expected_kind.capitalize()
        if expected_kind == "xy":
            label = "XY"
        raise GraphInputError(f"{label} graphs are supported for {label} tables.")


def _stored_graph_settings[SettingsModel: BaseModel](
    table: DataTable, model: type[SettingsModel]
) -> SettingsModel | None:
    if table.graph_settings is None:
        return None
    try:
        return model.model_validate(table.graph_settings)
    except ValidationError:
        return None


def _store_graph_settings(db: Session, table: DataTable, params: BaseModel) -> None:
    table.graph_settings = params.model_dump(mode="json")
    db.commit()
    db.refresh(table)


def _clear_graph_settings(db: Session, table: DataTable) -> None:
    table.graph_settings = None
    db.commit()
    db.refresh(table)


def get_column_graph_settings(table: DataTable) -> ColumnGraphSettingsResult:
    _require_table_kind(table, "column")
    saved = _stored_graph_settings(table, ColumnGraphParams)
    if saved is not None:
        return ColumnGraphSettingsResult(table_id=table.id, params=saved, saved=True)
    return ColumnGraphSettingsResult(
        table_id=table.id,
        params=ColumnGraphParams(),
        saved=False,
    )


def save_column_graph_settings(
    db: Session, table: DataTable, params: ColumnGraphParams
) -> ColumnGraphSettingsResult:
    _require_table_kind(table, "column")
    _store_graph_settings(db, table, params)
    return ColumnGraphSettingsResult(table_id=table.id, params=params, saved=True)


def clear_column_graph_settings(db: Session, table: DataTable) -> ColumnGraphSettingsResult:
    _require_table_kind(table, "column")
    _clear_graph_settings(db, table)
    return ColumnGraphSettingsResult(
        table_id=table.id,
        params=ColumnGraphParams(),
        saved=False,
    )


def get_xy_graph_settings(table: DataTable) -> XyGraphSettingsResult:
    _require_table_kind(table, "xy")
    saved = _stored_graph_settings(table, XyGraphParams)
    if saved is not None:
        return XyGraphSettingsResult(table_id=table.id, params=saved, saved=True)
    return XyGraphSettingsResult(
        table_id=table.id,
        params=XyGraphParams(),
        saved=False,
    )


def save_xy_graph_settings(
    db: Session, table: DataTable, params: XyGraphParams
) -> XyGraphSettingsResult:
    _require_table_kind(table, "xy")
    _store_graph_settings(db, table, params)
    return XyGraphSettingsResult(table_id=table.id, params=params, saved=True)


def clear_xy_graph_settings(db: Session, table: DataTable) -> XyGraphSettingsResult:
    _require_table_kind(table, "xy")
    _clear_graph_settings(db, table)
    return XyGraphSettingsResult(
        table_id=table.id,
        params=XyGraphParams(),
        saved=False,
    )


def get_grouped_graph_settings(table: DataTable) -> GroupedGraphSettingsResult:
    _require_table_kind(table, "grouped")
    saved = _stored_graph_settings(table, GroupedGraphParams)
    if saved is not None:
        return GroupedGraphSettingsResult(table_id=table.id, params=saved, saved=True)
    return GroupedGraphSettingsResult(
        table_id=table.id,
        params=GroupedGraphParams(),
        saved=False,
    )


def save_grouped_graph_settings(
    db: Session, table: DataTable, params: GroupedGraphParams
) -> GroupedGraphSettingsResult:
    _require_table_kind(table, "grouped")
    _store_graph_settings(db, table, params)
    return GroupedGraphSettingsResult(table_id=table.id, params=params, saved=True)


def clear_grouped_graph_settings(db: Session, table: DataTable) -> GroupedGraphSettingsResult:
    _require_table_kind(table, "grouped")
    _clear_graph_settings(db, table)
    return GroupedGraphSettingsResult(
        table_id=table.id,
        params=GroupedGraphParams(),
        saved=False,
    )


def _stored_volcano_settings(table: DataTable) -> VolcanoGraphParams | None:
    if table.volcano_graph_settings is None:
        return None
    try:
        return VolcanoGraphParams.model_validate(table.volcano_graph_settings)
    except ValidationError:
        return None


def _require_volcano_table_kind(table: DataTable) -> None:
    if table.kind not in {"column", "grouped"}:
        raise GraphInputError("Volcano graphs are supported for Column and Grouped tables.")


def get_volcano_graph_settings(table: DataTable) -> VolcanoGraphSettingsResult:
    _require_volcano_table_kind(table)
    saved = _stored_volcano_settings(table)
    if saved is not None:
        return VolcanoGraphSettingsResult(table_id=table.id, params=saved, saved=True)
    return VolcanoGraphSettingsResult(
        table_id=table.id,
        params=VolcanoGraphParams(),
        saved=False,
    )


def save_volcano_graph_settings(
    db: Session, table: DataTable, params: VolcanoGraphParams
) -> VolcanoGraphSettingsResult:
    _require_volcano_table_kind(table)
    table.volcano_graph_settings = params.model_dump(mode="json")
    db.commit()
    db.refresh(table)
    return VolcanoGraphSettingsResult(table_id=table.id, params=params, saved=True)


def clear_volcano_graph_settings(db: Session, table: DataTable) -> VolcanoGraphSettingsResult:
    _require_volcano_table_kind(table)
    table.volcano_graph_settings = None
    db.commit()
    db.refresh(table)
    return VolcanoGraphSettingsResult(
        table_id=table.id,
        params=VolcanoGraphParams(),
        saved=False,
    )


__all__ = [
    "clear_column_graph_settings",
    "clear_graph_export_defaults",
    "clear_grouped_graph_settings",
    "clear_volcano_graph_settings",
    "clear_xy_graph_settings",
    "column_graph_table",
    "export_column_graph_table",
    "export_grouped_graph_table",
    "export_volcano_graph_table",
    "export_xy_graph_table",
    "get_column_graph_settings",
    "get_graph_export_defaults",
    "get_grouped_graph_settings",
    "get_volcano_graph_settings",
    "get_xy_graph_settings",
    "grouped_graph_table",
    "save_column_graph_settings",
    "save_graph_export_defaults",
    "save_grouped_graph_settings",
    "save_volcano_graph_settings",
    "save_xy_graph_settings",
    "table_to_column_graph_input",
    "table_to_grouped_graph_input",
    "table_to_xy_graph_input",
    "volcano_graph_table",
    "xy_graph_table",
]
