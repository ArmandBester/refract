import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import {
  clearGraphExportDefaults,
  getGraphExportDefaults,
  saveGraphExportDefaults,
  type GraphExportFile,
  type GraphExportFormat,
  type GraphExportParams,
} from "../api/client";
import {
  DEFAULT_EXPORT_PARAMS,
  downloadFile,
  errorText,
  exportToDraft,
  parseExportDraft,
  type ExportDraft,
} from "./exportParams";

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
      downloadFile(file);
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
