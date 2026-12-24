import { useId, useState } from "react";

import {
  exportAnalysisFigure,
  type FigurePayload,
  type GraphExportFormat,
} from "../api/client";
import {
  DEFAULT_EXPORT_PARAMS,
  downloadFile,
  errorText,
  exportToDraft,
  parseExportDraft,
  type ExportDraft,
} from "./exportParams";

export default function AnalysisFigureExportControls({
  figure,
  filenameStem,
  label = "Export figure",
}: {
  figure: FigurePayload;
  filenameStem: string;
  label?: string;
}) {
  const idPrefix = useId();
  const [draft, setDraft] = useState<ExportDraft>(() =>
    exportToDraft(DEFAULT_EXPORT_PARAMS),
  );
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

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
    setPending(true);
    try {
      const file = await exportAnalysisFigure(figure, filenameStem, parsed.params);
      downloadFile(file);
      setNotice(`Downloaded ${file.filename}.`);
    } catch (err) {
      setError(errorText(err, "The figure could not be exported."));
    } finally {
      setPending(false);
    }
  };

  return (
    <fieldset className="graph-export-controls">
      <legend>Export figure</legend>
      <div className="graph-style-grid">
        <div className="graph-style-field">
          <label htmlFor={`${idPrefix}-format`}>Format</label>
          <select
            id={`${idPrefix}-format`}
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
          <label htmlFor={`${idPrefix}-width`}>Width (inches)</label>
          <input
            id={`${idPrefix}-width`}
            type="number"
            min="1"
            max="50"
            step="0.1"
            value={draft.width_inches}
            onChange={(event) => update({ width_inches: event.target.value })}
          />
        </div>
        <div className="graph-style-field">
          <label htmlFor={`${idPrefix}-height`}>Height (inches)</label>
          <input
            id={`${idPrefix}-height`}
            type="number"
            min="1"
            max="50"
            step="0.1"
            value={draft.height_inches}
            onChange={(event) => update({ height_inches: event.target.value })}
          />
        </div>
        <div className="graph-style-field">
          <label htmlFor={`${idPrefix}-dpi`}>DPI</label>
          <input
            id={`${idPrefix}-dpi`}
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
        <button type="button" onClick={() => void handleExport()} disabled={pending}>
          {pending ? "Exporting…" : label}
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
