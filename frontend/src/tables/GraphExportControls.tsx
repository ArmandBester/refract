import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import {
  clearGraphExportDefaults,
  getGraphExportDefaults,
  saveGraphExportDefaults,
  type GraphExportFile,
  type GraphExportParams,
} from "../api/client";
import { ExportParamsFields, ExportStatus } from "./exportControlParts";
import {
  DEFAULT_EXPORT_DRAFT,
  downloadFile,
  errorText,
  exportToDraft,
  parseExportDraft,
  type ExportDraft,
} from "./exportParams";

interface GraphExportControlsProps {
  tableId: number;
  figure?: "bubble" | "influence_plot";
  onExport: (params: GraphExportParams) => Promise<GraphExportFile>;
}

export default function GraphExportControls({
  tableId,
  figure = "bubble",
  onExport,
}: GraphExportControlsProps) {
  const queryClient = useQueryClient();
  const [draft, setDraft] = useState<ExportDraft>(DEFAULT_EXPORT_DRAFT);
  const [synced, setSynced] = useState(false);
  const [pending, setPending] = useState<"export" | "save" | "reset" | null>(
    null,
  );
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const queryKey = ["graph-export-defaults", tableId, figure] as const;

  const defaultsQuery = useQuery({
    queryKey,
    queryFn: () => getGraphExportDefaults(tableId, figure),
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
      const result = await saveGraphExportDefaults(tableId, parsed.params, figure);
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
      const result = await clearGraphExportDefaults(tableId, figure);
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
      <ExportParamsFields draft={draft} onChange={update} />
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
      <ExportStatus notice={notice} error={error} />
    </fieldset>
  );
}
