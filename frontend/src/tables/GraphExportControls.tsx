import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import {
  ApiError,
  clearGraphExportDefaults,
  getGraphExportDefaults,
  saveGraphExportDefaults,
  type GraphExportFile,
  type GraphExportFormat,
  type GraphExportParams,
} from "../api/client";

const DEFAULT_EXPORT_PARAMS: GraphExportParams = {
  format: "png",
  width_inches: 8,
  height_inches: 5,
  dpi: 300,
};

const MAX_SIDE_PX = 16_000;
const MAX_PIXELS = 40_000_000;

interface ExportDraft {
  format: GraphExportFormat;
  width_inches: string;
  height_inches: string;
  dpi: string;
}

type ParseResult =
  | { params: GraphExportParams; error: null }
  | { params: null; error: string };

function exportToDraft(params: GraphExportParams): ExportDraft {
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

function parseExportDraft(draft: ExportDraft): ParseResult {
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

function errorText(error: unknown, fallback: string): string {
  return error instanceof ApiError ? error.message : fallback;
}

interface GraphExportControlsProps {
  tableId: number;
  onExport: (params: GraphExportParams) => Promise<GraphExportFile>;
}

export default function GraphExportControls({
  tableId,
  onExport,
}: GraphExportControlsProps) {
  const queryClient = useQueryClient();
  const [draft, setDraft] = useState<ExportDraft>(() =>
    exportToDraft(DEFAULT_EXPORT_PARAMS),
  );
  const [synced, setSynced] = useState(false);
  const [pending, setPending] = useState<"export" | "save" | "reset" | null>(
    null,
  );
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const queryKey = ["graph-export-defaults", tableId] as const;

  const defaultsQuery = useQuery({
    queryKey,
    queryFn: () => getGraphExportDefaults(tableId),
  });

  useEffect(() => {
    if (!synced && defaultsQuery.data) {
      setDraft(exportToDraft(defaultsQuery.data.params));
      setSynced(true);
    }
  }, [defaultsQuery.data, synced]);

  const update = (changes: Partial<ExportDraft>) => {
    setDraft({ ...draft, ...changes });
    setNotice(null);
    setError(null);
  };

  const handleExport = async () => {
    const parsed = parseExportDraft(draft);
    if (parsed.error !== null) {
      setError(parsed.error);
      setNotice(null);
      return;
    }
    setError(null);
    setNotice(null);
    setPending("export");
    try {
      const file = await onExport(parsed.params);
      const url = URL.createObjectURL(file.blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = file.filename;
      link.rel = "noopener";
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 0);
      setNotice(`Downloaded ${file.filename}.`);
    } catch (err) {
      setError(errorText(err, "The graph could not be exported."));
    } finally {
      setPending(null);
    }
  };

  const handleSaveDefaults = async () => {
    const parsed = parseExportDraft(draft);
    if (parsed.error !== null) {
      setError(parsed.error);
      setNotice(null);
      return;
    }
    setError(null);
    setNotice(null);
    setPending("save");
    try {
      const result = await saveGraphExportDefaults(tableId, parsed.params);
      queryClient.setQueryData(queryKey, result);
      setDraft(exportToDraft(result.params));
      setNotice("Export defaults saved for this table.");
    } catch (err) {
      setError(errorText(err, "Export defaults could not be saved."));
    } finally {
      setPending(null);
    }
  };

  const handleResetDefaults = async () => {
    setError(null);
    setNotice(null);
    setPending("reset");
    try {
      const result = await clearGraphExportDefaults(tableId);
      queryClient.setQueryData(queryKey, result);
      setDraft(exportToDraft(result.params));
      setNotice("Custom export defaults cleared; built-in defaults restored.");
    } catch (err) {
      setError(errorText(err, "Export defaults could not be reset."));
    } finally {
      setPending(null);
    }
  };

  const busy = pending !== null;

  return (
    <fieldset className="graph-export-controls">
      <legend>Export</legend>
      {defaultsQuery.isLoading && (
        <p className="muted">Loading export defaults…</p>
      )}
      {defaultsQuery.isError && (
        <p className="error">
          {errorText(
            defaultsQuery.error,
            "Export defaults could not be loaded.",
          )}
        </p>
      )}
      <div className="graph-style-grid">
        <div className="graph-style-field">
          <label htmlFor={`export-${tableId}-format`}>Format</label>
          <select
            id={`export-${tableId}-format`}
            value={draft.format}
            onChange={(event) =>
              update({ format: event.target.value as GraphExportFormat })
            }
          >
            <option value="png">PNG</option>
            <option value="svg">SVG</option>
            <option value="pdf">PDF</option>
          </select>
        </div>
        <div className="graph-style-field">
          <label htmlFor={`export-${tableId}-width`}>Width (inches)</label>
          <input
            id={`export-${tableId}-width`}
            type="number"
            min="1"
            max="50"
            step="0.1"
            value={draft.width_inches}
            onChange={(event) => update({ width_inches: event.target.value })}
          />
        </div>
        <div className="graph-style-field">
          <label htmlFor={`export-${tableId}-height`}>Height (inches)</label>
          <input
            id={`export-${tableId}-height`}
            type="number"
            min="1"
            max="50"
            step="0.1"
            value={draft.height_inches}
            onChange={(event) => update({ height_inches: event.target.value })}
          />
        </div>
        <div className="graph-style-field">
          <label htmlFor={`export-${tableId}-dpi`}>DPI</label>
          <input
            id={`export-${tableId}-dpi`}
            type="number"
            min="72"
            max="600"
            step="1"
            value={draft.dpi}
            onChange={(event) => update({ dpi: event.target.value })}
          />
        </div>
      </div>
      <p className="muted graph-export-hint">
        PNG pixel dimensions follow the DPI setting. SVG and PDF stay vector at the
        selected physical size.
      </p>
      <div className="graph-form-actions graph-export-actions">
        <button type="button" onClick={() => void handleExport()} disabled={busy}>
          {pending === "export" ? "Exporting…" : "Export graph"}
        </button>
        <button
          type="button"
          className="secondary"
          onClick={() => void handleSaveDefaults()}
          disabled={busy}
        >
          {pending === "save" ? "Saving…" : "Save as defaults"}
        </button>
        <button
          type="button"
          className="secondary"
          onClick={() => void handleResetDefaults()}
          disabled={busy}
        >
          {pending === "reset" ? "Resetting…" : "Reset to defaults"}
        </button>
      </div>
      {notice && (
        <p className="muted graph-export-notice" role="status">
          {notice}
        </p>
      )}
      {error && <p className="error">{error}</p>}
    </fieldset>
  );
}
