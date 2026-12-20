import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  CompactSelection,
  DataEditor,
  GridCellKind,
  type DataEditorProps,
  type DataEditorRef,
  type EditableGridCell,
  type GridCell,
  type GridColumn,
  type GridSelection,
  type Item,
} from "@glideapps/glide-data-grid";
import "@glideapps/glide-data-grid/dist/index.css";

import {
  type SpikeConfig,
  cellKey,
  defaultCell,
  groupForKey,
  initialHeader,
} from "./shared";

interface Props {
  config: SpikeConfig;
  startTime: number;
  onReady: () => void;
}

function makeInitialSelection(): GridSelection {
  return {
    columns: CompactSelection.empty(),
    rows: CompactSelection.empty(),
    current: { cell: [0, 0], range: { x: 0, y: 0, width: 1, height: 1 }, rangeStack: [] },
  };
}

export function GlideGrid({ config, onReady }: Props) {
  const { cols, rows, sparse, groupsEnabled } = config;
  const [edits, setEdits] = useState<Map<string, string>>(() => new Map());
  const [headers, setHeaders] = useState<string[]>(() =>
    Array.from({ length: cols }, (_, i) => initialHeader(i)),
  );
  const [groupLabels, setGroupLabels] = useState<Record<string, string>>({});
  const [selection, setSelection] = useState<GridSelection>(makeInitialSelection);
  const [historyVersion, setHistoryVersion] = useState(0);

  const editsRef = useRef(edits);
  editsRef.current = edits;
  const headersRef = useRef(headers);
  headersRef.current = headers;
  const selectionRef = useRef(selection);
  selectionRef.current = selection;
  const pastRef = useRef<Map<string, string>[]>([]);
  const futureRef = useRef<Map<string, string>[]>([]);
  const gridRef = useRef<DataEditorRef | null>(null);
  const firedReadyRef = useRef(false);

  useEffect(() => {
    if (!firedReadyRef.current) {
      firedReadyRef.current = true;
      onReady();
    }
  }, [onReady]);

  useEffect(() => {
    window.__spikeScrollTo = (col: number) => {
      gridRef.current?.scrollTo({ amount: col, unit: "cell" }, 0, "horizontal");
    };
  }, []);

  const pushHistory = useCallback(() => {
    pastRef.current.push(new Map(editsRef.current));
    futureRef.current = [];
  }, []);

  const applyChanges = useCallback(
    (changes: Array<[number, number, string]>) => {
      pushHistory();
      const next = new Map(editsRef.current);
      for (const [col, row, value] of changes) {
        next.set(cellKey(col, row), value);
      }
      editsRef.current = next;
      setEdits(next);
      setHistoryVersion((v) => v + 1);
    },
    [pushHistory],
  );

  const undo = useCallback(() => {
    const previous = pastRef.current.pop();
    if (previous === undefined) return;
    futureRef.current.push(new Map(editsRef.current));
    editsRef.current = previous;
    setEdits(previous);
    setHistoryVersion((v) => v + 1);
  }, []);

  const redo = useCallback(() => {
    const next = futureRef.current.pop();
    if (next === undefined) return;
    pastRef.current.push(new Map(editsRef.current));
    editsRef.current = next;
    setEdits(next);
    setHistoryVersion((v) => v + 1);
  }, []);

  const undoRef = useRef(undo);
  const redoRef = useRef(redo);
  undoRef.current = undo;
  redoRef.current = redo;
  useEffect(() => {
    const handler = (event: KeyboardEvent) => {
      if (!(event.ctrlKey || event.metaKey)) return;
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

  const columns: GridColumn[] = useMemo(
    () =>
      headers.map((title, i) => ({
        title,
        id: `c${i}`,
        width: 110,
        ...(groupsEnabled ? { group: groupForKey(i) } : {}),
      })),
    [headers, groupsEnabled],
  );

  const getCellContent = useCallback(
    (cell: Item): GridCell => {
      const [col, row] = cell;
      const stored = editsRef.current.get(cellKey(col, row));
      const value = stored ?? (sparse ? "" : defaultCell(col, row));
      return {
        kind: GridCellKind.Text,
        data: value,
        displayData: value,
        allowOverlay: true,
      };
    },
    [sparse],
  );

  const onCellEdited: NonNullable<DataEditorProps["onCellEdited"]> = useCallback(
    (cell: Item, newValue: EditableGridCell) => {
      const value =
        typeof newValue.data === "string" || typeof newValue.data === "number"
          ? String(newValue.data)
          : "";
      applyChanges([[cell[0], cell[1], value]]);
    },
    [applyChanges],
  );

  const onPaste: NonNullable<DataEditorProps["onPaste"]> = useCallback(
    (target: Item, values: readonly (readonly string[])[]) => {
      const changes: Array<[number, number, string]> = [];
      values.forEach((rowValues, rowOffset) => {
        rowValues.forEach((value, colOffset) => {
          changes.push([target[0] + colOffset, target[1] + rowOffset, value]);
        });
      });
      applyChanges(changes);
      return false;
    },
    [applyChanges],
  );

  const getGroupDetails: NonNullable<DataEditorProps["getGroupDetails"]> = useCallback(
    (group: string) => ({ name: groupLabels[group] ?? group }),
    [groupLabels],
  );

  const activeCol = selection.current?.cell[0] ?? 0;
  const activeRow = selection.current?.cell[1] ?? 0;

  useEffect(() => {
    window.__spikeState = {
      lib: "glide",
      version: "6.0.3",
      license: "MIT",
      cols,
      rows,
      sparse,
      groupedHeaders: groupsEnabled,
      inlineHeaderEditing: false,
      nativeUndoRedo: false,
      getCell: (col, row) =>
        editsRef.current.get(cellKey(col, row)) ?? (sparse ? "" : defaultCell(col, row)),
      getHeader: (col) => headersRef.current[col] ?? "",
      setHeader: (col, title) =>
        setHeaders((prev) => prev.map((value, i) => (i === col ? title : value))),
      getActiveCell: () => {
        const cell = selectionRef.current.current?.cell;
        return cell ? [cell[0], cell[1]] : null;
      },
      getGroups: () =>
        groupsEnabled
          ? [...new Set(columns.map((c) => (c.group ? (groupLabels[c.group] ?? c.group) : "")))]
          : [],
      undo,
      redo,
      canUndo: () => pastRef.current.length > 0,
      canRedo: () => futureRef.current.length > 0,
    };
    return () => {
      // keep window state; next render overwrites it
    };
  }, [columns, cols, groupLabels, groupsEnabled, redo, rows, sparse, undo]);

  // Touch values so the dependency is intentional in dev builds.
  void historyVersion;
  void activeRow;

  return (
    <div style={{ fontFamily: "system-ui, sans-serif", padding: 16 }}>
      <div style={{ display: "flex", gap: 12, alignItems: "center", marginBottom: 8, flexWrap: "wrap" }}>
        <strong>Glide Data Grid 6.0.3 (MIT)</strong>
        <span data-testid="cell-count">
          {cols} × {rows} cells{sparse ? " (sparse)" : ""}
        </span>
        <span data-testid="active-cell">
          active: {activeCol},{activeRow}
        </span>
        <button type="button" data-testid="undo-button" onClick={undo} disabled={pastRef.current.length === 0}>
          Undo
        </button>
        <button type="button" data-testid="redo-button" onClick={redo} disabled={futureRef.current.length === 0}>
          Redo
        </button>
        <label>
          Header for column {activeCol + 1}:{" "}
          <input
            data-testid="header-input"
            value={headers[activeCol] ?? ""}
            onChange={(event) => {
              const next = event.target.value;
              setHeaders((prev) => prev.map((value, i) => (i === activeCol ? next : value)));
            }}
          />
        </label>
        <span data-testid="groups">
          {groupsEnabled
            ? `Grouped headers: ${[...new Set(columns.map((c) => (c.group ? (groupLabels[c.group] ?? c.group) : "")))].join(", ")}`
            : "Grouped headers: off"}
        </span>
      </div>
      <div data-testid="grid" style={{ height: 520, width: "100%", border: "1px solid #ccc" }}>
        <DataEditor
          ref={gridRef}
          width="100%"
          height={520}
          columns={columns}
          rows={rows}
          getCellContent={getCellContent}
          getCellsForSelection
          onCellEdited={onCellEdited}
          onPaste={onPaste}
          gridSelection={selection}
          onGridSelectionChange={setSelection}
          onGroupHeaderRenamed={(oldName, newName) => {
            setGroupLabels((prev) => {
              const key =
                Object.keys(prev).find((candidate) => prev[candidate] === oldName) ?? oldName;
              return { ...prev, [key]: newName };
            });
          }}
          getGroupDetails={groupsEnabled ? getGroupDetails : undefined}
          rowMarkers="none"
          headerHeight={32}
          groupHeaderHeight={28}
          rowHeight={28}
          rangeSelect="rect"
          copyHeaders
          onVisibleRegionChanged={(range) => {
            window.__spikeMetrics = {
              ...(window.__spikeMetrics ?? { totalCells: cols * rows }),
              visibleCells: range.width * range.height,
            };
          }}
        />
      </div>
    </div>
  );
}
