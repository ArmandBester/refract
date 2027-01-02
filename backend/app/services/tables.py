from __future__ import annotations

import math
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.schemas import (
    CellUpdate,
    ColumnRole,
    ColumnSpec,
    TableCreate,
    TableImportRequest,
    TableKind,
    TableLongToWideRequest,
    TableReshapeRequest,
    TableSubsetRequest,
    TableUpdate,
    TableWideToLongRequest,
)
from app.io.column_inference import infer_columns
from app.io.csv_import import CsvImportError, parse_delimited_text
from app.io.excel_import import parse_excel_bytes
from app.models import DataTable, Project
from app.services.calculated_columns import (
    CalculatedColumnError,
    apply_calculated_columns,
    normalize_formula,
)
from app.services.table_reshape import TableReshapeError, build_table_reshape
from app.services.table_subset import TableSubsetError, build_table_subset
from app.services.table_value_reshape import (
    TableValueReshapeError,
    build_long_to_wide,
    build_wide_to_long,
)
from app.stats.column_data import column_title


class TableValidationError(ValueError):
    """Raised when table structure or cell mutations are invalid."""


def _columns_to_dicts(columns: list[ColumnSpec]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for column in columns:
        item: dict[str, Any] = {
            "title": column.title,
            "role": column.role,
            "group": column.group,
        }
        if column.formula is not None:
            try:
                item["formula"] = normalize_formula(column.formula)
            except CalculatedColumnError as exc:
                raise TableValidationError(str(exc)) from exc
        result.append(item)
    return result


def _apply_calculated_columns(
    kind: str, columns: list[dict[str, Any]], rows: list[list[str | None]]
) -> list[list[str | None]]:
    try:
        return apply_calculated_columns(kind, columns, rows)
    except CalculatedColumnError as exc:
        raise TableValidationError(str(exc)) from exc


def validate_columns(kind: TableKind, columns: list[dict[str, Any]]) -> None:
    if not columns:
        raise TableValidationError("A table needs at least one column")
    if any(column.get("formula") is not None for column in columns):
        if kind != "multiple_variables":
            raise TableValidationError(
                "Calculated columns are only supported for Multiple variables tables"
            )
    roles = [column["role"] for column in columns]
    if kind == "xy":
        if any(role not in {"x", "y"} for role in roles):
            raise TableValidationError("XY tables only allow x and y columns")
        if "x" not in roles or "y" not in roles:
            raise TableValidationError("XY tables need at least one X column and one Y column")
    elif kind == "contingency":
        if roles[0] != "label" or any(role != "value" for role in roles[1:]):
            raise TableValidationError(
                "Contingency tables need a row-label column first and count columns after it"
            )
        if len(columns) < 3:
            raise TableValidationError("Contingency tables need at least two count columns")
    elif kind == "parts_of_whole":
        if len(columns) != 2 or roles[0] != "label" or roles[1] != "value":
            raise TableValidationError(
                "Parts-of-whole tables need a label column first and one value column"
            )
    elif kind == "survival":
        tail = roles[2:]
        valid_tail = all(role in {"group", "covariate"} for role in tail)
        if (
            len(columns) < 2
            or roles[0] != "time"
            or roles[1] != "event"
            or not valid_tail
            or tail.count("group") > 1
        ):
            raise TableValidationError(
                "Survival tables need a time column first, an event column second, "
                "and optional group and covariate columns after event"
            )
    elif kind == "multiple_variables":
        if any(role != "value" for role in roles):
            raise TableValidationError("Multiple variables tables only allow value columns")
    elif any(role != "value" for role in roles):
        raise TableValidationError("Column and grouped tables only allow value columns")


def default_columns(kind: TableKind) -> list[dict[str, Any]]:
    if kind == "xy":
        return [
            {"title": "X", "role": "x", "group": None},
            {"title": "Y1", "role": "y", "group": None},
        ]
    if kind == "grouped":
        return [
            {"title": "Group 1", "role": "value", "group": None},
            {"title": "Group 2", "role": "value", "group": None},
        ]
    if kind == "contingency":
        return [
            {"title": "Row", "role": "label", "group": None},
            {"title": "Column 1", "role": "value", "group": None},
            {"title": "Column 2", "role": "value", "group": None},
        ]
    if kind == "survival":
        return [
            {"title": "Time", "role": "time", "group": None},
            {"title": "Event", "role": "event", "group": None},
            {"title": "Group", "role": "group", "group": None},
        ]
    if kind == "parts_of_whole":
        return [
            {"title": "Label", "role": "label", "group": None},
            {"title": "Value", "role": "value", "group": None},
        ]
    if kind == "multiple_variables":
        return [
            {"title": "Column 1", "role": "value", "group": None},
            {"title": "Column 2", "role": "value", "group": None},
            {"title": "Column 3", "role": "value", "group": None},
        ]
    return [
        {"title": "Column 1", "role": "value", "group": None},
        {"title": "Column 2", "role": "value", "group": None},
    ]


def _validate_contingency_value(value: str | None, row_index: int, column_index: int) -> None:
    if value is None:
        return
    text = value.strip()
    if text == "":
        return
    if not text.isdigit():
        raise TableValidationError(
            f"Count in row {row_index + 1}, column {column_index + 1} "
            "must be a non-negative whole number"
        )


def _validate_contingency_rows(column_count: int, rows: list[list[str | None]]) -> None:
    for row_index, row in enumerate(rows):
        for column_index in range(1, column_count):
            _validate_contingency_value(row[column_index], row_index, column_index)


def _validate_survival_value(role: object, value: str | None, row_index: int) -> None:
    if value is None:
        return
    text = value.strip()
    if text == "":
        return
    if role == "time":
        try:
            parsed = float(text)
        except ValueError:
            parsed = math.nan
        if not math.isfinite(parsed) or parsed < 0.0:
            raise TableValidationError(f"Time in row {row_index + 1} must be a non-negative number")
    elif role == "event" and text not in {"0", "1"}:
        raise TableValidationError(
            f"Event in row {row_index + 1} must be 0 (censored) or 1 (event)"
        )


def _validate_survival_rows(columns: list[dict[str, Any]], rows: list[list[str | None]]) -> None:
    for row_index, row in enumerate(rows):
        for column_index, column in enumerate(columns[:2]):
            value = row[column_index] if column_index < len(row) else None
            _validate_survival_value(column.get("role"), value, row_index)


def _validate_parts_of_whole_value(value: str | None, row_index: int) -> None:
    if value is None:
        return
    text = value.strip()
    if text == "":
        return
    try:
        parsed = float(text)
    except ValueError:
        parsed = math.nan
    if not math.isfinite(parsed) or parsed < 0.0:
        raise TableValidationError(f"Value in row {row_index + 1} must be a non-negative number")


def _validate_parts_of_whole_rows(rows: list[list[str | None]]) -> None:
    for row_index, row in enumerate(rows):
        _validate_parts_of_whole_value(row[1] if len(row) > 1 else None, row_index)


def _validate_kind_rows(
    kind: TableKind, columns: list[dict[str, Any]], rows: list[list[str | None]]
) -> None:
    if kind == "contingency":
        _validate_contingency_rows(len(columns), rows)
    if kind == "survival":
        _validate_survival_rows(columns, rows)
    if kind == "parts_of_whole":
        _validate_parts_of_whole_rows(rows)


def _import_role(kind: TableKind, index: int) -> str:
    if kind == "parts_of_whole":
        return "label" if index == 0 else "value"
    if kind == "xy":
        return "x" if index == 0 else "y"
    if kind == "contingency" and index == 0:
        return "label"
    if kind == "survival":
        if index == 0:
            return "time"
        if index == 1:
            return "event"
        if index == 2:
            return "group"
        return "covariate"
    return "value"


def list_tables(db: Session, project_id: int) -> list[DataTable]:
    return list(
        db.scalars(
            select(DataTable).where(DataTable.project_id == project_id).order_by(DataTable.id)
        ).all()
    )


def get_table(db: Session, owner_id: int, table_id: int) -> DataTable | None:
    return db.scalar(
        select(DataTable)
        .join(Project)
        .where(DataTable.id == table_id, Project.owner_id == owner_id)
    )


def _owned_project(db: Session, owner_id: int, project_id: int) -> Project | None:
    return db.scalar(select(Project).where(Project.id == project_id, Project.owner_id == owner_id))


def _validate_entry_mode(
    kind: str, entry_mode: str, summary_sd_kind: str | None
) -> None:
    if entry_mode not in {"raw", "summary"}:
        raise TableValidationError("entry_mode must be 'raw' or 'summary'")
    if entry_mode == "summary":
        if kind != "column":
            raise TableValidationError("Summary entry is only supported for column tables")
        if summary_sd_kind not in {"sd", "sem"}:
            raise TableValidationError("summary_sd_kind must be 'sd' or 'sem' for summary tables")
    elif summary_sd_kind is not None:
        raise TableValidationError("summary_sd_kind is only used for summary tables")


def _validate_summary_row_count(entry_mode: str, rows: list[list[str | None]]) -> None:
    if entry_mode == "summary" and len(rows) != 3:
        raise TableValidationError("Summary tables must have exactly 3 rows")


def create_table(
    db: Session, owner_id: int, project_id: int, payload: TableCreate
) -> DataTable | None:
    project = _owned_project(db, owner_id, project_id)
    if project is None:
        return None
    columns = (
        _columns_to_dicts(payload.columns)
        if payload.columns is not None
        else default_columns(payload.kind)
    )
    validate_columns(payload.kind, columns)
    _validate_entry_mode(payload.kind, payload.entry_mode, payload.summary_sd_kind)
    row_count = payload.row_count
    if row_count is None:
        row_count = (
            3
            if payload.entry_mode == "summary"
            else (2 if payload.kind == "contingency" else 10)
        )
    rows: list[list[str | None]] = [[None] * len(columns) for _ in range(row_count)]
    rows = _apply_calculated_columns(payload.kind, columns, rows)
    _validate_summary_row_count(payload.entry_mode, rows)
    table = DataTable(
        project_id=project.id,
        name=payload.name,
        kind=payload.kind,
        entry_mode=payload.entry_mode,
        summary_sd_kind=payload.summary_sd_kind,
        columns=columns,
        rows=rows,
    )
    db.add(table)
    db.commit()
    db.refresh(table)
    return table


def _create_imported_table(
    db: Session,
    project: Project,
    name: str,
    kind: str,
    titles: list[str],
    rows: list[list[str | None]],
    columns_override: list[ColumnSpec] | None = None,
    column_roles: list[ColumnRole] | None = None,
    column_titles: list[str] | None = None,
    entry_mode: str = "raw",
    summary_sd_kind: str | None = None,
) -> DataTable:
    if columns_override is not None:
        if len(columns_override) != len(titles):
            raise TableValidationError(
                f"Column override has {len(columns_override)} columns; expected {len(titles)}"
            )
        columns = _columns_to_dicts(columns_override)
    elif column_roles is not None or column_titles is not None:
        roles = column_roles if column_roles is not None else [
            _import_role(kind, index) for index in range(len(titles))  # type: ignore[arg-type]
        ]
        title_values = column_titles if column_titles is not None else titles
        if len(roles) != len(titles):
            raise TableValidationError(
                f"Column roles has {len(roles)} entries; expected {len(titles)}"
            )
        if len(title_values) != len(titles):
            raise TableValidationError(
                f"Column titles has {len(title_values)} entries; expected {len(titles)}"
            )
        columns = [
            {
                "title": title_values[index],
                "role": roles[index],
                "group": None,
            }
            for index in range(len(titles))
        ]
    else:
        columns = [
            {
                "title": title,
                "role": _import_role(kind, index),  # type: ignore[arg-type]
                "group": None,
            }
            for index, title in enumerate(titles)
        ]
    validate_columns(kind, columns)  # type: ignore[arg-type]
    _validate_entry_mode(kind, entry_mode, summary_sd_kind)
    _validate_summary_row_count(entry_mode, rows)  # type: ignore[arg-type]
    _validate_kind_rows(kind, columns, rows)  # type: ignore[arg-type]
    table = DataTable(
        project_id=project.id,
        name=name,
        kind=kind,
        entry_mode=entry_mode,
        summary_sd_kind=summary_sd_kind,
        columns=columns,
        rows=rows,
    )
    db.add(table)
    db.commit()
    db.refresh(table)
    return table


def import_table(
    db: Session, owner_id: int, project_id: int, payload: TableImportRequest
) -> DataTable | None:
    project = _owned_project(db, owner_id, project_id)
    if project is None:
        return None
    try:
        titles, rows = parse_delimited_text(
            payload.csv_text,
            has_header=payload.has_header,
            delimiter=payload.delimiter,
        )
    except CsvImportError as exc:
        raise TableValidationError(str(exc)) from exc
    columns_override = (
        payload.columns
        or payload.column_overrides
        or payload.overrides
    )
    return _create_imported_table(
        db,
        project,
        payload.name,
        payload.kind,
        titles,
        rows,
        columns_override=columns_override,
        column_roles=payload.column_roles,
        column_titles=payload.column_titles,
        entry_mode=payload.entry_mode,
        summary_sd_kind=payload.summary_sd_kind,
    )


def _is_excel(filename: str) -> bool:
    return filename.lower().endswith((".xlsx", ".xls"))


def parse_upload(
    filename: str, data: bytes, *, has_header: bool, delimiter: str
) -> tuple[list[str], list[list[str | None]]]:
    if len(data) > 5_000_000:
        raise TableValidationError("File is larger than 5 MB")
    if _is_excel(filename):
        try:
            return parse_excel_bytes(data, has_header=has_header)
        except CsvImportError as exc:
            raise TableValidationError(str(exc)) from exc
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise TableValidationError("File is not valid UTF-8 text") from exc
    try:
        return parse_delimited_text(text, has_header=has_header, delimiter=delimiter)  # type: ignore[arg-type]
    except CsvImportError as exc:
        raise TableValidationError(str(exc)) from exc


def preview_import(
    db: Session,
    owner_id: int,
    project_id: int,
    filename: str,
    data: bytes,
    *,
    has_header: bool,
    delimiter: str,
) -> dict[str, Any] | None:
    project = _owned_project(db, owner_id, project_id)
    if project is None:
        return None
    titles, rows = parse_upload(filename, data, has_header=has_header, delimiter=delimiter)
    inferred = infer_columns(titles, rows)
    preview_rows = rows[:50]
    return {
        "filename": filename,
        "titles": titles,
        "rows": preview_rows,
        "inferred": inferred,
    }


def import_uploaded_table(
    db: Session,
    owner_id: int,
    project_id: int,
    name: str,
    kind: str,
    filename: str,
    data: bytes,
    *,
    has_header: bool,
    delimiter: str,
    columns: list[ColumnSpec] | None = None,
    column_overrides: list[ColumnSpec] | None = None,
    overrides: list[ColumnSpec] | None = None,
    column_roles: list[ColumnRole] | None = None,
    column_titles: list[str] | None = None,
    entry_mode: str = "raw",
    summary_sd_kind: str | None = None,
) -> DataTable | None:
    project = _owned_project(db, owner_id, project_id)
    if project is None:
        return None
    titles, rows = parse_upload(
        filename, data, has_header=has_header, delimiter=delimiter
    )
    resolved_columns = columns or column_overrides or overrides
    return _create_imported_table(
        db,
        project,
        name,
        kind,
        titles,
        rows,
        columns_override=resolved_columns,
        column_roles=column_roles,
        column_titles=column_titles,
        entry_mode=entry_mode,
        summary_sd_kind=summary_sd_kind,
    )


def _insert_derived_table(
    db: Session,
    table: DataTable,
    name: str,
    kind: TableKind,
    columns: list[dict[str, Any]],
    rows: list[list[str | None]],
) -> DataTable:
    new_table = DataTable(
        project_id=table.project_id, name=name, kind=kind, columns=columns, rows=rows
    )
    db.add(new_table)
    db.commit()
    db.refresh(new_table)
    return new_table


def create_table_subset(db: Session, table: DataTable, params: TableSubsetRequest) -> DataTable:
    name = params.name.strip()
    if not name:
        raise TableValidationError("Table name cannot be blank")
    kind: TableKind = table.kind  # type: ignore[assignment]
    try:
        columns, rows = build_table_subset(table.columns, table.rows, params)
    except TableSubsetError as exc:
        raise TableValidationError(str(exc)) from exc
    validate_columns(kind, columns)
    rows = _apply_calculated_columns(kind, columns, rows)
    return _insert_derived_table(db, table, name, kind, columns, rows)


def create_table_reshape(db: Session, table: DataTable, params: TableReshapeRequest) -> DataTable:
    name = params.name.strip()
    if not name:
        raise TableValidationError("Table name cannot be blank")
    kind: TableKind = params.target_kind
    try:
        columns, rows = build_table_reshape(table.columns, table.rows, params)
    except TableReshapeError as exc:
        raise TableValidationError(str(exc)) from exc
    validate_columns(kind, columns)
    _validate_kind_rows(kind, columns, rows)
    rows = _apply_calculated_columns(kind, columns, rows)
    return _insert_derived_table(db, table, name, kind, columns, rows)


def create_table_wide_to_long(
    db: Session, table: DataTable, params: TableWideToLongRequest
) -> DataTable:
    name = params.name.strip()
    if not name:
        raise TableValidationError("Table name cannot be blank")
    kind: TableKind = "multiple_variables"
    try:
        columns, rows = build_wide_to_long(table.columns, table.rows, params)
    except TableValueReshapeError as exc:
        raise TableValidationError(str(exc)) from exc
    validate_columns(kind, columns)
    _validate_kind_rows(kind, columns, rows)
    return _insert_derived_table(db, table, name, kind, columns, rows)


def create_table_long_to_wide(
    db: Session, table: DataTable, params: TableLongToWideRequest
) -> DataTable:
    name = params.name.strip()
    if not name:
        raise TableValidationError("Table name cannot be blank")
    kind: TableKind = "grouped"
    try:
        columns, rows = build_long_to_wide(table.columns, table.rows, params)
    except TableValueReshapeError as exc:
        raise TableValidationError(str(exc)) from exc
    validate_columns(kind, columns)
    _validate_kind_rows(kind, columns, rows)
    return _insert_derived_table(db, table, name, kind, columns, rows)


def update_table(db: Session, table: DataTable, payload: TableUpdate) -> DataTable:
    kind: TableKind = table.kind  # type: ignore[assignment]
    if payload.columns is not None:
        new_columns = _columns_to_dicts(payload.columns)
        validate_columns(kind, new_columns)
    else:
        new_columns = table.columns

    if payload.rows is not None:
        width = len(new_columns)
        for row_index, row in enumerate(payload.rows):
            if len(row) != width:
                raise TableValidationError(
                    f"Row {row_index + 1} has {len(row)} cells; expected {width}"
                )
        _validate_kind_rows(kind, new_columns, payload.rows)
        new_rows = [list(row) for row in payload.rows]
    elif payload.columns is not None:
        new_width = len(new_columns)
        new_rows = []
        for row in table.rows:
            updated_row = list(row[:new_width])
            updated_row.extend([None] * (new_width - len(updated_row)))
            new_rows.append(updated_row)
    else:
        new_rows = table.rows

    if payload.columns is not None or payload.rows is not None:
        new_rows = _apply_calculated_columns(table.kind, new_columns, new_rows)
    effective_entry_mode = (
        payload.entry_mode if payload.entry_mode is not None else table.entry_mode
    )
    _validate_summary_row_count(effective_entry_mode, new_rows)

    if payload.name is not None:
        table.name = payload.name
    if payload.entry_mode is not None:
        _validate_entry_mode(
            kind,
            payload.entry_mode,
            (
                payload.summary_sd_kind
                if payload.summary_sd_kind is not None
                else table.summary_sd_kind
            ),
        )
        table.entry_mode = payload.entry_mode
    if payload.summary_sd_kind is not None:
        table.summary_sd_kind = payload.summary_sd_kind
    if payload.columns is not None:
        table.columns = new_columns
    if payload.columns is not None or payload.rows is not None:
        table.rows = new_rows
    db.commit()
    db.refresh(table)
    return table


def apply_cell_updates(db: Session, table: DataTable, updates: list[CellUpdate]) -> DataTable:
    row_count = len(table.rows)
    column_count = len(table.columns)
    new_rows = [list(row) for row in table.rows]
    contingency = table.kind == "contingency"
    for update in updates:
        if update.row >= row_count or update.col >= column_count:
            raise TableValidationError(
                f"Cell (row {update.row + 1}, column {update.col + 1}) is outside the table "
                f"({row_count} rows x {column_count} columns)"
            )
        if table.columns[update.col].get("formula") is not None:
            title = column_title(table.columns[update.col], update.col)
            raise TableValidationError(f"Column '{title}' is a calculated column and is read-only")
        if contingency and table.columns[update.col].get("role") != "label":
            _validate_contingency_value(update.value, update.row, update.col)
        if table.kind == "survival":
            role = table.columns[update.col].get("role")
            _validate_survival_value(role, update.value, update.row)
        if table.kind == "parts_of_whole" and table.columns[update.col].get("role") == "value":
            _validate_parts_of_whole_value(update.value, update.row)
        new_rows[update.row][update.col] = update.value
    new_rows = _apply_calculated_columns(table.kind, table.columns, new_rows)
    table.rows = new_rows
    db.commit()
    db.refresh(table)
    return table


def delete_table(db: Session, table: DataTable) -> None:
    db.delete(table)
    db.commit()
