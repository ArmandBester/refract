export interface SpikeConfig {
  cols: number;
  rows: number;
  sparse: boolean;
  groupsEnabled: boolean;
}

export interface SpikeMetrics {
  readyMs?: number;
  totalCells: number;
  visibleCells?: number;
}

export interface SpikeState {
  lib: "glide" | "dsg";
  version: string;
  license: string;
  cols: number;
  rows: number;
  sparse: boolean;
  groupedHeaders: boolean;
  inlineHeaderEditing: boolean;
  nativeUndoRedo: boolean;
  getCell(col: number, row: number): string;
  getHeader(col: number): string;
  setHeader(col: number, title: string): void;
  getActiveCell(): [number, number] | null;
  getGroups(): string[];
  undo(): void;
  redo(): void;
  canUndo(): boolean;
  canRedo(): boolean;
}

declare global {
  interface Window {
    __spikeReady?: boolean;
    __spikeState?: SpikeState;
    __spikeMetrics?: SpikeMetrics;
    __spikeScrollTo?: (col: number) => void;
  }
}

function clampInt(raw: string | null, fallback: number, max: number): number {
  const parsed = raw === null ? Number.NaN : Number.parseInt(raw, 10);
  if (!Number.isFinite(parsed) || parsed < 1) return fallback;
  return Math.min(parsed, max);
}

export function parseConfig(): SpikeConfig {
  const params = new URLSearchParams(window.location.search);
  const cols = clampInt(params.get("cols"), 12, 5000);
  const rows = clampInt(params.get("rows"), 20, 5000);
  const sparse = params.get("sparse") === "1";
  const groupsEnabled = params.get("groups") !== "0" && cols <= 100;
  return { cols, rows, sparse, groupsEnabled };
}

export function defaultCell(col: number, row: number): string {
  return String((row + 1) * 1000 + col + 1);
}

export function cellKey(col: number, row: number): string {
  return `${col},${row}`;
}

export function initialHeader(col: number): string {
  return `Col ${col + 1}`;
}

export function groupForKey(col: number): string {
  return `Replicate ${Math.floor(col / 3) + 1}`;
}

export function markReady(startTime: number, totalCells: number, patch: Partial<SpikeMetrics> = {}) {
  requestAnimationFrame(() => {
    requestAnimationFrame(() => {
      window.__spikeMetrics = {
        ...window.__spikeMetrics,
        readyMs: performance.now() - startTime,
        totalCells,
        ...patch,
      };
      window.__spikeReady = true;
    });
  });
}
