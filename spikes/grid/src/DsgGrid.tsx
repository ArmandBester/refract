import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  DataSheetGrid,
  keyColumn,
  textColumn,
  type DataSheetGridRef,
} from "react-datasheet-grid";
import "react-datasheet-grid/dist/style.css";

import { type SpikeConfig, defaultCell, initialHeader } from "./shared";

type Row = Record<string, string | null>;

interface Props {
  config: SpikeConfig;
  startTime: number;
  onReady: () => void;
}

function makeRows(config: SpikeConfig): Row[] {
  const { cols, rows, sparse } = config;
  const out: Row[] = new Array<Row>(rows);
  if (sparse) {
    for (let r = 0; r < rows; r += 1) out[r] = {};
    return out;
  }
  for (let r = 0; r < rows; r += 1) {
    const row: Row = {};
    for (let c = 0; c < cols; c += 1) row[`c${c}`] = defaultCell(c, r);
    out[r] = row;
  }
  return out;
}

export function DsgGrid({ config, onReady }: Props) {
  const { cols, rows, sparse } = config;
  const [rowsData, setRowsData] = useState<Row[]>(() => makeRows(config));
  const [headers, setHeaders] = useState<string[]>(() =>
    Array.from({ length: cols }, (_, i) => initialHeader(i)),
  );
  const [activeCell, setActiveCell] = useState<{ col: number; row: number }>({ col: 0, row: 0 });
  const [historyVersion, setHistoryVersion] = useState(0);

  const rowsRef = useRef(rowsData);
  rowsRef.current = rowsData;
  const headersRef = useRef(headers);
  headersRef.current = headers;
  const activeRef = useRef(activeCell);
  activeRef.current = activeCell;
  const pastRef = useRef<Row[][]>([]);
  const futureRef = useRef<Row[][]>([]);
  const gridRef = useRef<DataSheetGridRef | null>(null);
  const wrapperRef = useRef<HTMLDivElement | null>(null);
  const firedReadyRef = useRef(false);

  useEffect(() => {
    if (!firedReadyRef.current) {
      firedReadyRef.current = true;
      onReady();
    }
  }, [onReady]);

  useEffect(() => {
    gridRef.current?.setActiveCell({ col: 0, row: 0 });
    window.__spikeScrollTo = (col: number) => {
      const container = wrapperRef.current?.querySelector<HTMLElement>(".dsg-container");
      if (container) container.scrollLeft = col * 110;
    };
  }, []);

  const undo = useCallback(() => {
    const previous = pastRef.current.pop();
    if (previous === undefined) return;
    futureRef.current.push(rowsRef.current);
    rowsRef.current = previous;
    setRowsData(previous);
    setHistoryVersion((v) => v + 1);
  }, []);

  const redo = useCallback(() => {
    const next = futureRef.current.pop();
    if (next === undefined) return;
    pastRef.current.push(rowsRef.current);
    rowsRef.current = next;
    setRowsData(next);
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

  const columns = useMemo(
    () =>
      headers.map((title, i) => ({
        ...keyColumn(`c${i}`, textColumn),
        title,
        basis: 110,
        grow: 0,
        shrink: 0,
        minWidth: 110,
      })),
    [headers],
  );

  const onChange = useCallback((next: Row[]) => {
    pastRef.current.push(rowsRef.current);
    futureRef.current = [];
    rowsRef.current = next;
    setRowsData(next);
    setHistoryVersion((v) => v + 1);
  }, []);

  useEffect(() => {
    window.__spikeState = {
      lib: "dsg",
      version: "4.11.6",
      license: "MIT",
      cols,
      rows,
      sparse,
      groupedHeaders: false,
      inlineHeaderEditing: false,
      nativeUndoRedo: false,
      getCell: (col, row) => {
        const rowData = rowsRef.current[row];
        const value = rowData?.[`c${col}`];
        return value === null || value === undefined ? "" : String(value);
      },
      getHeader: (col) => headersRef.current[col] ?? "",
      setHeader: (col, title) =>
        setHeaders((prev) => prev.map((value, i) => (i === col ? title : value))),
      getActiveCell: () => [activeRef.current.col, activeRef.current.row],
      getGroups: () => [],
      undo,
      redo,
      canUndo: () => pastRef.current.length > 0,
      canRedo: () => futureRef.current.length > 0,
    };
  }, [cols, redo, rows, sparse, undo, headers.length]);

  void historyVersion;
  const activeCol = activeCell.col;

  return (
    <div style={{ fontFamily: "system-ui, sans-serif", padding: 16 }}>
      <div style={{ display: "flex", gap: 12, alignItems: "center", marginBottom: 8, flexWrap: "wrap" }}>
        <strong>react-datasheet-grid 4.11.6 (MIT)</strong>
        <span data-testid="cell-count">
          {cols} × {rows} cells{sparse ? " (sparse)" : ""}
        </span>
        <span data-testid="active-cell">
          active: {activeCell.col},{activeCell.row}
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
        <span data-testid="groups">Grouped headers: not supported natively</span>
      </div>
      <div data-testid="grid" ref={wrapperRef} style={{ height: 520, width: "100%", border: "1px solid #ccc" }}>
        <DataSheetGrid<Row>
          ref={gridRef}
          value={rowsData}
          columns={columns}
          onChange={onChange}
          height={518}
          rowHeight={28}
          headerRowHeight={32}
          addRowsComponent={false}
          gutterColumn={false}
          onActiveCellChange={({ cell }) => {
            if (cell) setActiveCell({ col: cell.col, row: cell.row });
          }}
        />
      </div>
    </div>
  );
}
