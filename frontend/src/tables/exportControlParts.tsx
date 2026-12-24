import { useId } from "react";

import type { GraphExportFormat } from "../api/client";
import type { ExportDraft } from "./exportParams";

export function ExportParamsFields({
  draft,
  onChange,
}: {
  draft: ExportDraft;
  onChange: (changes: Partial<ExportDraft>) => void;
}) {
  const idPrefix = useId();
  return (
    <>
      <div className="graph-style-grid">
        <div className="graph-style-field">
          <label htmlFor={`${idPrefix}-format`}>Format</label>
          <select
            id={`${idPrefix}-format`}
            value={draft.format}
            onChange={(event) =>
              onChange({ format: event.target.value as GraphExportFormat })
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
            onChange={(event) => onChange({ width_inches: event.target.value })}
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
            onChange={(event) => onChange({ height_inches: event.target.value })}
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
            onChange={(event) => onChange({ dpi: event.target.value })}
          />
        </div>
      </div>
      <p className="muted graph-export-hint">
        PNG pixel dimensions follow the DPI setting. SVG and PDF stay vector at the
        selected physical size.
      </p>
    </>
  );
}

export function ExportStatus({
  notice,
  error,
}: {
  notice: string | null;
  error: string | null;
}) {
  return (
    <>
      {notice && (
        <p className="muted graph-export-notice" role="status">
          {notice}
        </p>
      )}
      {error && <p className="error">{error}</p>}
    </>
  );
}
