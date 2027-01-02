from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session

from app.graphs.brackets import posthoc_result_model
from app.graphs.column import compute_column_graph, validate_column_graph_input
from app.graphs.export import RenderedGraphExport, render_graph_export
from app.graphs.grouped import compute_grouped_graph, validate_grouped_graph_input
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
from app.jobs.analysis_executor import AnalysisExecutor, validate_analysis_result
from app.models import DataTable
from app.stats.column_data import column_title
from app.stats.descriptive import DescriptiveParams
from app.stats.descriptive_models import DescriptiveResult
from app.stats.grouping import parse_pooled_group, resolve_grouped_columns
from app.stats.multiple_t_models import MultipleTResult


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
        entry_mode=getattr(table, "entry_mode", "raw") or "raw",
        summary_sd_kind=getattr(table, "summary_sd_kind", None),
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


def _graph_posthoc(
    db: Session,
    executor: AnalysisExecutor,
    table: DataTable,
    params: ColumnGraphParams | GroupedGraphParams,
) -> BaseModel | None:
    source = params.bracket_source
    if source is None:
        return None
    execution = executor.run(db, table, source.analysis, source.params)
    result_type = posthoc_result_model(source)
    return validate_analysis_result(result_type, execution.result)


def _grouped_descriptive_table(group_title: str, values: list[float]) -> DataTable:
    return DataTable(
        id=0,
        name="Grouped graph",
        kind="column",
        columns=[{"title": group_title, "role": "value", "group": None}],
        rows=[[str(value)] for value in values],
    )


def column_graph_table(
    db: Session,
    executor: AnalysisExecutor,
    table: DataTable,
    params: ColumnGraphParams,
) -> ColumnGraphResult:
    """Build a column graph figure from a table snapshot."""
    data = table_to_column_graph_input(table)
    validate_column_graph_input(data)
    descriptive_params = DescriptiveParams(
        confidence_level=params.confidence_level,
        frequency_bins=params.frequency_bins,
        alpha=0.05,
    )
    execution = executor.run(db, table, "descriptive", descriptive_params)
    descriptive = validate_analysis_result(DescriptiveResult, execution.result)
    posthoc = _graph_posthoc(db, executor, table, params)
    return compute_column_graph(data, params, descriptive=descriptive, posthoc=posthoc)


def xy_graph_table(table: DataTable, params: XyGraphParams) -> XyGraphResult:
    """Build an XY graph figure from a table snapshot."""
    return compute_xy_graph(table_to_xy_graph_input(table), params)


def grouped_graph_table(
    db: Session,
    executor: AnalysisExecutor,
    table: DataTable,
    params: GroupedGraphParams,
) -> GroupedGraphResult:
    """Build a grouped bar figure from a table snapshot."""
    data = table_to_grouped_graph_input(table)
    validate_grouped_graph_input(data)
    descriptive_params = DescriptiveParams(
        confidence_level=params.confidence_level,
        frequency_bins=1,
        alpha=0.05,
    )
    group_stats = []
    for group in resolve_grouped_columns(data.columns):
        parsed = parse_pooled_group(data.rows, group.column_indices)
        group_table = _grouped_descriptive_table(group.title, parsed.values)
        execution = executor.run(db, group_table, "descriptive", descriptive_params)
        result = validate_analysis_result(DescriptiveResult, execution.result)
        group_stats.append(result.columns[0])
    posthoc = _graph_posthoc(db, executor, table, params)
    return compute_grouped_graph(data, params, group_stats=group_stats, posthoc=posthoc)


def volcano_graph_table(
    db: Session,
    executor: AnalysisExecutor,
    table: DataTable,
    params: VolcanoGraphParams,
) -> VolcanoGraphResult:
    """Build a volcano plot from multiple t tests on a table snapshot."""
    _require_volcano_table_kind(table)
    execution = executor.run(db, table, "multiple-t-tests", params.analysis)
    analysis = validate_analysis_result(MultipleTResult, execution.result)
    return compute_volcano_graph(analysis, params)


def export_column_graph_table(
    db: Session,
    executor: AnalysisExecutor,
    table: DataTable,
    params: ColumnGraphParams,
    export_params: GraphExportParams,
) -> RenderedGraphExport:
    result = column_graph_table(db, executor, table, params)
    return render_graph_export(
        result.figure,
        export_params,
        filename_stem=f"{table.name}-column",
    )


def export_volcano_graph_table(
    db: Session,
    executor: AnalysisExecutor,
    table: DataTable,
    params: VolcanoGraphParams,
    export_params: GraphExportParams,
) -> RenderedGraphExport:
    result = volcano_graph_table(db, executor, table, params)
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
    db: Session,
    executor: AnalysisExecutor,
    table: DataTable,
    params: GroupedGraphParams,
    export_params: GraphExportParams,
) -> RenderedGraphExport:
    result = grouped_graph_table(db, executor, table, params)
    return render_graph_export(
        result.figure,
        export_params,
        filename_stem=f"{table.name}-grouped",
    )


def _export_defaults_storage(table: DataTable) -> dict[str, Any]:
    raw = table.graph_export_defaults
    if not isinstance(raw, dict):
        return {}
    # Backward-compatible storage: an older row may store one params object
    # directly instead of a figure-keyed mapping.
    if "format" in raw:
        return {"bubble": raw}
    return dict(raw)


def _stored_export_defaults(
    table: DataTable, figure: str = "bubble"
) -> GraphExportParams | None:
    storage = _export_defaults_storage(table)
    stored = storage.get(figure)
    if not isinstance(stored, dict):
        return None
    try:
        return GraphExportParams.model_validate(stored)
    except ValidationError:
        return None


def get_graph_export_defaults(
    table: DataTable, figure: str = "bubble"
) -> GraphExportDefaultsResult:
    saved = _stored_export_defaults(table, figure)
    if saved is not None:
        return GraphExportDefaultsResult(table_id=table.id, params=saved, saved=True)
    return GraphExportDefaultsResult(
        table_id=table.id,
        params=GraphExportParams(),
        saved=False,
    )


def save_graph_export_defaults(
    db: Session, table: DataTable, params: GraphExportParams, figure: str = "bubble"
) -> GraphExportDefaultsResult:
    storage = _export_defaults_storage(table)
    storage[figure] = params.model_dump(mode="json")
    table.graph_export_defaults = storage
    db.commit()
    db.refresh(table)
    return GraphExportDefaultsResult(table_id=table.id, params=params, saved=True)


def clear_graph_export_defaults(
    db: Session, table: DataTable, figure: str = "bubble"
) -> GraphExportDefaultsResult:
    storage = _export_defaults_storage(table)
    storage.pop(figure, None)
    table.graph_export_defaults = storage if storage else None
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


def stored_graph_settings[SettingsModel: BaseModel](
    table: DataTable, model: type[SettingsModel]
) -> SettingsModel | None:
    if table.graph_settings is None:
        return None
    try:
        return model.model_validate(table.graph_settings)
    except ValidationError:
        return None


def store_graph_settings(db: Session, table: DataTable, params: BaseModel) -> None:
    table.graph_settings = params.model_dump(mode="json")
    db.commit()
    db.refresh(table)


def clear_graph_settings(db: Session, table: DataTable) -> None:
    table.graph_settings = None
    db.commit()
    db.refresh(table)


def get_column_graph_settings(table: DataTable) -> ColumnGraphSettingsResult:
    _require_table_kind(table, "column")
    saved = stored_graph_settings(table, ColumnGraphParams)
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
    store_graph_settings(db, table, params)
    return ColumnGraphSettingsResult(table_id=table.id, params=params, saved=True)


def clear_column_graph_settings(db: Session, table: DataTable) -> ColumnGraphSettingsResult:
    _require_table_kind(table, "column")
    clear_graph_settings(db, table)
    return ColumnGraphSettingsResult(
        table_id=table.id,
        params=ColumnGraphParams(),
        saved=False,
    )


def get_xy_graph_settings(table: DataTable) -> XyGraphSettingsResult:
    _require_table_kind(table, "xy")
    saved = stored_graph_settings(table, XyGraphParams)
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
    store_graph_settings(db, table, params)
    return XyGraphSettingsResult(table_id=table.id, params=params, saved=True)


def clear_xy_graph_settings(db: Session, table: DataTable) -> XyGraphSettingsResult:
    _require_table_kind(table, "xy")
    clear_graph_settings(db, table)
    return XyGraphSettingsResult(
        table_id=table.id,
        params=XyGraphParams(),
        saved=False,
    )


def get_grouped_graph_settings(table: DataTable) -> GroupedGraphSettingsResult:
    _require_table_kind(table, "grouped")
    saved = stored_graph_settings(table, GroupedGraphParams)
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
    store_graph_settings(db, table, params)
    return GroupedGraphSettingsResult(table_id=table.id, params=params, saved=True)


def clear_grouped_graph_settings(db: Session, table: DataTable) -> GroupedGraphSettingsResult:
    _require_table_kind(table, "grouped")
    clear_graph_settings(db, table)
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
