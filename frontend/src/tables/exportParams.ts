import {
  ApiError,
  type GraphExportFile,
  type GraphExportFormat,
  type GraphExportParams,
} from "../api/client";

export const DEFAULT_EXPORT_PARAMS: GraphExportParams = {
  format: "png",
  width_inches: 8,
  height_inches: 5,
  dpi: 300,
};

const MAX_SIDE_PX = 16_000;
const MAX_PIXELS = 40_000_000;

export interface ExportDraft {
  format: GraphExportFormat;
  width_inches: string;
  height_inches: string;
  dpi: string;
}

export type ParseResult =
  | { params: GraphExportParams; error: null }
  | { params: null; error: string };

export function exportToDraft(params: GraphExportParams): ExportDraft {
  return {
    format: params.format,
    width_inches: String(params.width_inches),
    height_inches: String(params.height_inches),
    dpi: String(params.dpi),
  };
}

function parseNumber(value: string, min: number, max: number): number | null {
  if (value.trim() === "") return null;
  const parsed = Number(value);
  if (!Number.isFinite(parsed) || parsed < min || parsed > max) return null;
  return parsed;
}

export function parseExportDraft(draft: ExportDraft): ParseResult {
  if (
    draft.format !== "png" &&
    draft.format !== "svg" &&
    draft.format !== "pdf"
  ) {
    return { params: null, error: "Choose PNG, SVG, or PDF." };
  }
  const width = parseNumber(draft.width_inches, 1, 50);
  if (width === null) {
    return {
      params: null,
      error: "Width must be between 1 and 50 inches.",
    };
  }
  const height = parseNumber(draft.height_inches, 1, 50);
  if (height === null) {
    return {
      params: null,
      error: "Height must be between 1 and 50 inches.",
    };
  }
  const dpi = parseNumber(draft.dpi, 72, 600);
  if (dpi === null || !Number.isInteger(dpi)) {
    return {
      params: null,
      error: "DPI must be a whole number between 72 and 600.",
    };
  }
  const widthPx = width * dpi;
  const heightPx = height * dpi;
  if (widthPx > MAX_SIDE_PX || heightPx > MAX_SIDE_PX) {
    return {
      params: null,
      error: `Export dimensions must not exceed ${MAX_SIDE_PX} pixels per side.`,
    };
  }
  if (widthPx * heightPx > MAX_PIXELS) {
    return {
      params: null,
      error: `Export pixel count must not exceed ${MAX_PIXELS.toLocaleString("en-US")} pixels.`,
    };
  }
  return {
    params: { format: draft.format, width_inches: width, height_inches: height, dpi },
    error: null,
  };
}

export function errorText(error: unknown, fallback: string): string {
  return error instanceof ApiError ? error.message : fallback;
}

export function downloadFile(file: GraphExportFile): void {
  const url = URL.createObjectURL(file.blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = file.filename;
  link.rel = "noopener";
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 0);
}
