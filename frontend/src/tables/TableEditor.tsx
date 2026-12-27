import {
  CompactSelection,
  DataEditor,
  GridCellKind,
  type DataEditorProps,
  type EditableGridCell,
  type GridCell,
  type GridColumn,
  type GridSelection,
  type Item,
} from "@glideapps/glide-data-grid";
import "@glideapps/glide-data-grid/dist/index.css";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import {
  ApiError,
  getTable,
  updateCells,
  updateTable,
  type CellUpdate,
  type ColumnSpec,
  type ColumnRole,
  type TableData,
  type TableKind,
} from "../api/client";

const HISTORY_LIMIT = 50;

type CellValue = string | null;
type Rows = CellValue[][];
type Structure = { columns: ColumnSpec[]; rows: Rows };

type CellChange = { row: number; col: number; before: CellValue; after: CellValue };

type HistoryEntry =
  | { type: "cells"; changes: CellChange[] }
  | { type: "structure"; before: Structure; after: Structure };

function cloneColumns(columns: ColumnSpec[]): ColumnSpec[] {
  return columns.map((column) => ({ ...column }));
}

function cloneRows(rows: Rows): Rows {
  return rows.map((row) => [...row]);
}

function structureOf(columns: ColumnSpec[], rows: Rows): Structure {
  return { columns: cloneColumns(columns), rows: cloneRows(rows) };
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Changes could not be saved.";
}

function makeSelection(col = 0, row = 0): GridSelection {
  return {
    columns: CompactSelection.empty(),
    rows: CompactSelection.empty(),
    current: { cell: [col, row], range: { x: col, y: row, width: 1, height: 1 }, rangeStack: [] },
  };
}

function defaultColumn(kind: TableKind, index: number): ColumnSpec {
  if (kind === "xy") {
    return { title: `Y${index + 1}`, role: "y", group: null };
  }
  if (kind === "grouped") {
    return { title: `Group ${index + 1}`, role: "value", group: null };
  }
  if (kind === "contingency") {
    if (index === 0) return { title: "Row", role: "label", group: null };
    return { title: `Column ${index}`, role: "value", group: null };
  }
  if (kind === "parts_of_whole") {
    return index === 0
      ? { title: "Label", role: "label", group: null }
      : { title: "Value", role: "value", group: null };
  }
  if (kind === "survival") {
    if (index === 0) return { title: "Time", role: "time", group: null };
    if (index === 1) return { title: "Event", role: "event", group: null };
    if (index === 2) return { title: "Group", role: "group", group: null };
    return { title: `Covariate ${index - 2}`, role: "covariate", group: null };
  }
  return { title: `Column ${index + 1}`, role: "value", group: null };
}

function normalizeCell(value: string | number | undefined | null): CellValue {
  if (value === undefined || value === null) return null;
  const text = String(value);
  return text === "" ? null : text;
}

function columnsValid(kind: TableKind, columns: ColumnSpec[]): string | null {
  if (columns.length === 0) return "A table needs at least one column.";
  if (kind === "xy") {
    const roles = new Set(columns.map((column) => column.role));
    if (!roles.has("x") || !roles.has("y")) {
      return "XY tables need at least one X column and one Y column.";
    }
  }
  if (kind === "contingency") {
    if (columns[0]?.role !== "label") {
      return "Contingency tables need the row-label column first.";
    }
    if (columns.slice(1).some((column) => column.role !== "value")) {
      return "Only the first contingency column may be the row-label column.";
    }
    if (columns.length < 3) {
      return "Contingency tables need at least two count columns.";
    }
  }
  if (kind === "parts_of_whole") {
    if (columns.length !== 2) {
      return "Parts-of-whole tables need exactly two columns.";
    }
    if (columns[0]?.role !== "label" || columns[1]?.role !== "value") {
      return "Parts-of-whole tables need the label column first and the value column second.";
    }
  }
  if (kind === "survival") {
    if (columns.length < 2) {
      return "Survival tables need a time column and an event column.";
    }
    if (columns[0]?.role !== "time" || columns[1]?.role !== "event") {
      return "Survival tables need the time column first and the event column second.";
    }
    const tail = columns.slice(2);
    if (tail.some((column) => column.role !== "group" && column.role !== "covariate")) {
      return "Survival columns after event must be group or covariate columns.";
    }
    if (tail.filter((column) => column.role === "group").length > 1) {
      return "Survival tables allow at most one group column.";
    }
  }
  return null;
}

interface Props {
  initialTable: TableData;
  onSaved?: () => void;
  onStructureChange?: (columns: ColumnSpec[], rowCount: number) => void;
}

export default function TableEditor({
  initialTable,
  onSaved,
  onStructureChange,
}: Props) {
  const tableId = initialTable.id;
  const kind = initialTable.kind;
  const [columns, setColumns] = useState<ColumnSpec[]>(() =>
    cloneColumns(initialTable.columns),
  );
  const [rows, setRows] = useState<Rows>(() => cloneRows(initialTable.rows));
  const [selection, setSelection] = useState<GridSelection>(() => makeSelection());
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [, setHistoryVersion] = useState(0);

  const columnsRef = useRef(columns);
  columnsRef.current = columns;
  const rowsRef = useRef(rows);
  rowsRef.current = rows;
  const selectionRef = useRef(selection);
  selectionRef.current = selection;
  const pastRef = useRef<HistoryEntry[]>([]);
  const futureRef = useRef<HistoryEntry[]>([]);
  const queueRef = useRef<Promise<void>>(Promise.resolve());
  const pendingRef = useRef(0);
  const failedRef = useRef(false);
  const onSavedRef = useRef(onSaved);
  onSavedRef.current = onSaved;
  const onStructureChangeRef = useRef(onStructureChange);
  onStructureChangeRef.current = onStructureChange;

  const bumpHistory = () => setHistoryVersion((version) => version + 1);

  const mergeCalculatedRows = useCallback((freshRows: Rows) => {
    const formulaColumns = columnsRef.current
      .map((column, index) => (column.formula ? index : -1))
      .filter((index) => index >= 0);
    if (formulaColumns.length === 0) return;
    const nextRows = cloneRows(rowsRef.current);
    const rowCount = Math.min(nextRows.length, freshRows.length);
    for (let rowIndex = 0; rowIndex < rowCount; rowIndex += 1) {
      for (const columnIndex of formulaColumns) {
        nextRows[rowIndex][columnIndex] = freshRows[rowIndex]?.[columnIndex] ?? null;
      }
    }
    rowsRef.current = nextRows;
    setRows(nextRows);
  }, []);

  const refreshCalculatedCells = useCallback(async () => {
    if (!columnsRef.current.some((column) => Boolean(column.formula))) return;
    const fresh = await getTable(tableId);
    mergeCalculatedRows(fresh.rows);
  }, [mergeCalculatedRows, tableId]);

  const resync = useCallback(() => {
    void getTable(tableId)
      .then((fresh) => {
        columnsRef.current = fresh.columns;
        rowsRef.current = fresh.rows;
        setColumns(fresh.columns);
        setRows(fresh.rows);
        onStructureChangeRef.current?.(fresh.columns, fresh.rows.length);
        pastRef.current = [];
        futureRef.current = [];
        setSelection(makeSelection());
        bumpHistory();
        onSavedRef.current?.();
      })
      .catch(() => undefined);
  }, [tableId]);

  const enqueue = useCallback(
    (task: () => Promise<unknown>) => {
      pendingRef.current += 1;
      setSaving(true);
      const run = queueRef.current.then(task);
      queueRef.current = run.then(
        () => undefined,
        () => undefined,
      );
      run.then(
        () => {
          pendingRef.current -= 1;
          onSavedRef.current?.();
          if (pendingRef.current === 0) {
            setSaving(false);
            if (failedRef.current) {
              failedRef.current = false;
              resync();
            }
          }
        },
        (err: unknown) => {
          pendingRef.current -= 1;
          failedRef.current = true;
          setSaving(false);
          setError(errorMessage(err));
        },
      );
    },
    [resync],
  );

  const pushHistory = useCallback((entry: HistoryEntry) => {
    pastRef.current.push(entry);
    if (pastRef.current.length > HISTORY_LIMIT) pastRef.current.shift();
    futureRef.current = [];
    bumpHistory();
  }, []);

  const recordCellChanges = useCallback(
    (changes: CellChange[]) => {
      if (changes.length === 0) return;
      pushHistory({ type: "cells", changes });
      enqueue(async () => {
        await updateCells(
          tableId,
          changes.map((change) => ({
            row: change.row,
            col: change.col,
            value: change.after,
          })),
        );
        await refreshCalculatedCells();
      });
    },
    [enqueue, pushHistory, refreshCalculatedCells, tableId],
  );

  const applyCells = useCallback(
    (changes: CellChange[]) => {
      if (changes.length === 0) return;
      const nextRows = cloneRows(rowsRef.current);
      for (const change of changes) {
        nextRows[change.row][change.col] = change.after;
      }
      rowsRef.current = nextRows;
      setRows(nextRows);
      recordCellChanges(changes);
    },
    [recordCellChanges],
  );

  const applyStructure = useCallback(
    (nextColumns: ColumnSpec[], nextRows: Rows, record = true) => {
      const before = structureOf(columnsRef.current, rowsRef.current);
      const after = structureOf(nextColumns, nextRows);
      columnsRef.current = after.columns;
      rowsRef.current = after.rows;
      setColumns(after.columns);
      setRows(after.rows);
      onStructureChangeRef.current?.(after.columns, after.rows.length);
      if (record) {
        pushHistory({ type: "structure", before, after });
        enqueue(async () => {
          const saved = await updateTable(tableId, {
            columns: after.columns,
            rows: after.rows,
          });
          mergeCalculatedRows(saved.rows);
        });
      }
    },
    [enqueue, mergeCalculatedRows, pushHistory, tableId],
  );

  const sendCells = useCallback(
    (changes: CellChange[], direction: "before" | "after") => {
      const updates: CellUpdate[] = changes.map((change) => ({
        row: change.row,
        col: change.col,
        value: change[direction],
      }));
      if (updates.length > 0) {
        enqueue(async () => {
          await updateCells(tableId, updates);
          await refreshCalculatedCells();
        });
      }
    },
    [enqueue, refreshCalculatedCells, tableId],
  );

  const undo = useCallback(() => {
    const entry = pastRef.current.pop();
    if (entry === undefined) return;
    futureRef.current.push(entry);
    if (entry.type === "cells") {
      const nextRows = cloneRows(rowsRef.current);
      for (const change of entry.changes) nextRows[change.row][change.col] = change.before;
      rowsRef.current = nextRows;
      setRows(nextRows);
      sendCells(entry.changes, "before");
    } else {
      columnsRef.current = cloneColumns(entry.before.columns);
      rowsRef.current = cloneRows(entry.before.rows);
      setColumns(columnsRef.current);
      setRows(rowsRef.current);
      onStructureChangeRef.current?.(columnsRef.current, rowsRef.current.length);
      setSelection(makeSelection());
      enqueue(async () => {
        const saved = await updateTable(tableId, {
          columns: entry.before.columns,
          rows: entry.before.rows,
        });
        mergeCalculatedRows(saved.rows);
      });
    }
    bumpHistory();
  }, [enqueue, mergeCalculatedRows, sendCells, tableId]);

  const redo = useCallback(() => {
    const entry = futureRef.current.pop();
    if (entry === undefined) return;
    pastRef.current.push(entry);
    if (entry.type === "cells") {
      const nextRows = cloneRows(rowsRef.current);
      for (const change of entry.changes) nextRows[change.row][change.col] = change.after;
      rowsRef.current = nextRows;
      setRows(nextRows);
      sendCells(entry.changes, "after");
    } else {
      columnsRef.current = cloneColumns(entry.after.columns);
      rowsRef.current = cloneRows(entry.after.rows);
      setColumns(columnsRef.current);
      setRows(rowsRef.current);
      onStructureChangeRef.current?.(columnsRef.current, rowsRef.current.length);
      setSelection(makeSelection());
      enqueue(async () => {
        const saved = await updateTable(tableId, {
          columns: entry.after.columns,
          rows: entry.after.rows,
        });
        mergeCalculatedRows(saved.rows);
      });
    }
    bumpHistory();
  }, [enqueue, mergeCalculatedRows, sendCells, tableId]);

  const undoRef = useRef(undo);
  const redoRef = useRef(redo);
  undoRef.current = undo;
  redoRef.current = redo;
  useEffect(() => {
    const handler = (event: KeyboardEvent) => {
      if (!(event.ctrlKey || event.metaKey)) return;
      const target = event.target as HTMLElement | null;
      if (
        target &&
        (target.tagName === "INPUT" ||
          target.tagName === "TEXTAREA" ||
          target.tagName === "SELECT")
      ) {
        return;
      }
      const key = event.key.toLowerCase();
      if (key === "z") {
        event.preventDefault();
        if (event.shiftKey) redoRef.current();
        else undoRef.current();
      } else if (key === "y") {
        event.preventDefault();
        redoRef.current();
      }
    };
    window.addEventListener("keydown", handler, true);
    return () => window.removeEventListener("keydown", handler, true);
  }, []);

  const activeCol = Math.min(
    selection.current?.cell[0] ?? 0,
    Math.max(columns.length - 1, 0),
  );

  const gridColumns: GridColumn[] = useMemo(
    () =>
      columns.map((column, index) => ({
        id: `col-${index}`,
        title: column.title || `Column ${index + 1}`,
        width: 120,
        ...(column.group ? { group: column.group } : {}),
      })),
    [columns],
  );

  const getCellContent = useCallback(
    (cell: Item): GridCell => {
      const [col, row] = cell;
      const value = rows[row]?.[col] ?? "";
      return {
        kind: GridCellKind.Text,
        data: value,
        displayData: value,
        allowOverlay: !columns[col]?.formula,
      };
    },
    [columns, rows],
  );

  const onCellEdited: NonNullable<DataEditorProps["onCellEdited"]> = useCallback(
    (cell: Item, newValue: EditableGridCell) => {
      const [col, row] = cell;
      if (columnsRef.current[col]?.formula) return;
      const before = rowsRef.current[row]?.[col] ?? null;
      const raw = newValue.data;
      const after =
        typeof raw === "string" || typeof raw === "number" ? normalizeCell(raw) : null;
      if (before === after) return;
      applyCells([{ row, col, before, after }]);
    },
    [applyCells],
  );

  const onPaste: NonNullable<DataEditorProps["onPaste"]> = useCallback(
    (target: Item, values: readonly (readonly string[])[]) => {
      const [targetCol, targetRow] = target;
      const pasteRows = values.length;
      const pasteCols = values.reduce((max, row) => Math.max(max, row.length), 0);
      if (pasteRows === 0 || pasteCols === 0) return false;

      const currentColumns = columnsRef.current;
      const currentRows = rowsRef.current;
      const neededCols = Math.max(0, targetCol + pasteCols - currentColumns.length);
      const neededRows = Math.max(0, targetRow + pasteRows - currentRows.length);

      if (neededCols > 0 || neededRows > 0) {
        const nextColumns = cloneColumns(currentColumns);
        for (let i = 0; i < neededCols; i += 1) {
          nextColumns.push(defaultColumn(kind, nextColumns.length));
        }
        const width = nextColumns.length;
        const nextRows: Rows = currentRows.map((row) => {
          const copy = [...row];
          while (copy.length < width) copy.push(null);
          return copy;
        });
        for (let i = 0; i < neededRows; i += 1) {
          nextRows.push(new Array<CellValue>(width).fill(null));
        }
        values.forEach((rowValues, rowOffset) => {
          rowValues.forEach((raw, colOffset) => {
            const col = targetCol + colOffset;
            if (nextColumns[col]?.formula) return;
            nextRows[targetRow + rowOffset][col] = normalizeCell(raw);
          });
        });
        applyStructure(nextColumns, nextRows);
        setSelection(makeSelection(targetCol, targetRow));
        return false;
      }

      const changes: CellChange[] = [];
      values.forEach((rowValues, rowOffset) => {
        rowValues.forEach((raw, colOffset) => {
          const col = targetCol + colOffset;
          const row = targetRow + rowOffset;
          if (currentColumns[col]?.formula) return;
          const before = currentRows[row]?.[col] ?? null;
          const after = normalizeCell(raw);
          if (before !== after) changes.push({ row, col, before, after });
        });
      });
      if (changes.length > 0) applyCells(changes);
      return false;
    },
    [applyCells, applyStructure, kind],
  );

  const onGroupHeaderRenamed = useCallback(
    (oldName: string, newName: string) => {
      const trimmed = newName.trim();
      if (!trimmed || trimmed === oldName) return;
      const nextColumns = columnsRef.current.map((column) =>
        column.group === oldName ? { ...column, group: trimmed } : column,
      );
      applyStructure(nextColumns, rowsRef.current);
    },
    [applyStructure],
  );

  const [draftTitle, setDraftTitle] = useState(() => columns[0]?.title ?? "");
  const [draftGroup, setDraftGroup] = useState(() => columns[0]?.group ?? "");
  const [draftRole, setDraftRole] = useState<ColumnRole>(() => columns[0]?.role ?? "value");
  const [draftFormula, setDraftFormula] = useState(() => columns[0]?.formula ?? "");
  const activeColumn = columns[activeCol];

  useEffect(() => {
    setDraftTitle(activeColumn?.title ?? "");
    setDraftGroup(activeColumn?.group ?? "");
    setDraftRole(activeColumn?.role ?? "value");
    setDraftFormula(activeColumn?.formula ?? "");
  }, [
    activeCol,
    activeColumn?.title,
    activeColumn?.group,
    activeColumn?.role,
    activeColumn?.formula,
  ]);

  const commitColumnEdit = (patch: {
    title?: string;
    group?: string;
    role?: ColumnRole;
    formula?: string | null;
  }) => {
    if (!activeColumn) return;
    const title = (patch.title ?? activeColumn.title).trim();
    if (!title) {
      setError("Column title cannot be blank.");
      setDraftTitle(activeColumn.title);
      return;
    }
    const groupText = (patch.group ?? activeColumn.group ?? "").trim();
    const group = groupText === "" ? null : groupText;
    const canEditRole = kind === "xy" || (kind === "survival" && activeCol >= 2);
    const role = canEditRole ? (patch.role ?? activeColumn.role) : activeColumn.role;
    const rawFormula = patch.formula !== undefined ? patch.formula : (activeColumn.formula ?? null);
    let formula: string | null = null;
    if (rawFormula !== null) {
      let text = rawFormula.trim();
      if (text.startsWith("=")) text = text.slice(1).trim();
      formula = text === "" ? null : text;
    }
    const currentFormula = activeColumn.formula ?? null;
    if (
      title === activeColumn.title &&
      group === activeColumn.group &&
      role === activeColumn.role &&
      formula === currentFormula
    ) {
      return;
    }
    const nextColumns = columns.map((column, index) =>
      index === activeCol ? { title, role, group, formula } : column,
    );
    const validation = columnsValid(kind, nextColumns);
    if (validation) {
      setError(validation);
      setDraftRole(activeColumn.role);
      setDraftTitle(activeColumn.title);
      setDraftGroup(activeColumn.group ?? "");
      setDraftFormula(activeColumn.formula ?? "");
      return;
    }
    setError(null);
    setDraftFormula(formula ?? "");
    applyStructure(nextColumns, rowsRef.current);
  };

  const addRows = (count: number) => {
    const width = columnsRef.current.length;
    const extra = Array.from({ length: count }, () =>
      new Array<CellValue>(width).fill(null),
    );
    applyStructure(columnsRef.current, [...rowsRef.current, ...extra]);
  };

  const removeLastRow = () => {
    if (rowsRef.current.length <= 1) return;
    const col = selectionRef.current.current?.cell[0] ?? 0;
    const currentRow = selectionRef.current.current?.cell[1] ?? 0;
    applyStructure(columnsRef.current, rowsRef.current.slice(0, -1));
    const row = Math.min(currentRow, Math.max(rowsRef.current.length - 1, 0));
    setSelection(makeSelection(col, row));
  };

  const addColumn = () => {
    const nextColumns = [...columnsRef.current, defaultColumn(kind, columnsRef.current.length)];
    const nextRows = rowsRef.current.map((row) => [...row, null]);
    applyStructure(nextColumns, nextRows);
  };

  const removeActiveColumn = () => {
    if (columnsRef.current.length <= 1) return;
    const nextColumns = columnsRef.current.filter((_, index) => index !== activeCol);
    const validation = columnsValid(kind, nextColumns);
    if (validation) {
      setError(validation);
      return;
    }
    setError(null);
    const nextRows = rowsRef.current.map((row) => row.filter((_, index) => index !== activeCol));
    applyStructure(nextColumns, nextRows);
    setSelection(makeSelection(Math.min(activeCol, nextColumns.length - 1), 0));
  };

  const canUndo = pastRef.current.length > 0;
  const canRedo = futureRef.current.length > 0;
  const getGroupDetails = useCallback((group: string) => ({ name: group }), []);

  return (
    <div className="stack">
      <div className="table-toolbar">
        <button type="button" className="secondary" onClick={undo} disabled={!canUndo}>
          Undo
        </button>
        <button type="button" className="secondary" onClick={redo} disabled={!canRedo}>
          Redo
        </button>
        <button type="button" className="secondary" onClick={() => addRows(1)}>
          + Row
        </button>
        <button type="button" className="secondary" onClick={() => addRows(10)}>
          + 10 Rows
        </button>
        <button
          type="button"
          className="secondary"
          onClick={removeLastRow}
          disabled={rows.length <= 1}
        >
          − Last row
        </button>
        {kind !== "parts_of_whole" && (
          <>
            <button type="button" className="secondary" onClick={addColumn}>
              + Column
            </button>
            <button
              type="button"
              className="secondary"
              onClick={removeActiveColumn}
              disabled={columns.length <= 1}
            >
              − Active column
            </button>
          </>
        )}
        <span className="muted" aria-live="polite">
          {saving ? "Saving…" : "All changes saved"}
        </span>
      </div>

      {activeColumn && (
        <div className="table-column-settings">
          <span className="muted">Column {activeCol + 1}:</span>
          <label>
            Title
            <input
              value={draftTitle}
              maxLength={200}
              onChange={(event) => setDraftTitle(event.target.value)}
              onBlur={() => commitColumnEdit({ title: draftTitle })}
              onKeyDown={(event) => {
                if (event.key === "Enter") event.currentTarget.blur();
              }}
            />
          </label>
          <label>
            Group (replicates)
            <input
              value={draftGroup}
              maxLength={200}
              placeholder="none"
              onChange={(event) => setDraftGroup(event.target.value)}
              onBlur={() => commitColumnEdit({ group: draftGroup })}
              onKeyDown={(event) => {
                if (event.key === "Enter") event.currentTarget.blur();
              }}
            />
          </label>
          {kind === "xy" && (
            <label>
              Role
              <select
                value={draftRole}
                onChange={(event) => {
                  const role = event.target.value as ColumnRole;
                  setDraftRole(role);
                  commitColumnEdit({ role });
                }}
              >
                <option value="x">X</option>
                <option value="y">Y</option>
              </select>
            </label>
          )}
          {kind === "survival" && activeCol >= 2 && (
            <label>
              Role
              <select
                value={draftRole}
                onChange={(event) => {
                  const role = event.target.value as ColumnRole;
                  setDraftRole(role);
                  commitColumnEdit({ role });
                }}
              >
                <option value="group">Group</option>
                <option value="covariate">Covariate</option>
              </select>
            </label>
          )}
          {kind === "multiple_variables" && (
            <label>
              Formula
              <input
                value={draftFormula}
                maxLength={1000}
                placeholder="=[Column 1] + [Column 2]"
                onChange={(event) => setDraftFormula(event.target.value)}
                onBlur={() => commitColumnEdit({ formula: draftFormula })}
                onKeyDown={(event) => {
                  if (event.key === "Enter") event.currentTarget.blur();
                }}
              />
            </label>
          )}
        </div>
      )}

      {error && <p className="error">{error}</p>}

      <div className="table-grid">
        <DataEditor
          width="100%"
          height={520}
          columns={gridColumns}
          rows={rows.length}
          getCellContent={getCellContent}
          getCellsForSelection
          onCellEdited={onCellEdited}
          onPaste={onPaste}
          gridSelection={selection}
          onGridSelectionChange={setSelection}
          onGroupHeaderRenamed={onGroupHeaderRenamed}
          getGroupDetails={getGroupDetails}
          rowMarkers="number"
          headerHeight={32}
          groupHeaderHeight={28}
          rowHeight={28}
          rangeSelect="rect"
          copyHeaders
        />
      </div>
      <p className="muted">
        Paste ranges copied from a spreadsheet. Ctrl/Cmd+Z undoes, Ctrl/Cmd+Shift+Z or
        Ctrl+Y redoes. Select a cell to edit its column settings. On Multiple variables
        tables, enter a formula such as =[Column 1] + [Column 2] to make a column
        calculated; calculated cells are read-only.
      </p>
    </div>
  );
}
