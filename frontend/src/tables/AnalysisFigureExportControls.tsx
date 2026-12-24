import { useState } from "react";

import { exportAnalysisFigure, type FigurePayload } from "../api/client";
import { ExportParamsFields, ExportStatus } from "./exportControlParts";
import {
  DEFAULT_EXPORT_DRAFT,
  downloadFile,
  errorText,
  parseExportDraft,
  type ExportDraft,
} from "./exportParams";

export default function AnalysisFigureExportControls({
  figure,
  filenameStem,
}: {
  figure: FigurePayload;
  filenameStem: string;
}) {
  const [draft, setDraft] = useState<ExportDraft>(DEFAULT_EXPORT_DRAFT);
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
      <ExportParamsFields draft={draft} onChange={update} />
      <div className="graph-form-actions graph-export-actions">
        <button type="button" onClick={() => void handleExport()} disabled={pending}>
          {pending ? "Exporting…" : "Export figure"}
        </button>
      </div>
      <ExportStatus notice={notice} error={error} />
    </fieldset>
  );
}
