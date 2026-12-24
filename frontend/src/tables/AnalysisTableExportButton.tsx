import { useState } from "react";

import {
  exportAnalysisTable,
  type AnalysisTableValue,
} from "../api/client";
import { downloadFile, errorText } from "./exportParams";

export default function AnalysisTableExportButton({
  filenameStem,
  columns,
  rows,
  label = "Export CSV",
}: {
  filenameStem: string;
  columns: string[];
  rows: AnalysisTableValue[][];
  label?: string;
}) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const handleExport = async () => {
    setError(null);
    setNotice(null);
    setPending(true);
    try {
      const file = await exportAnalysisTable({
        filename_stem: filenameStem,
        columns,
        rows,
      });
      downloadFile(file);
      setNotice(`Downloaded ${file.filename}.`);
    } catch (err) {
      setError(errorText(err, "The table could not be exported."));
    } finally {
      setPending(false);
    }
  };

  return (
    <div className="table-export-actions">
      <button
        type="button"
        className="secondary"
        onClick={() => void handleExport()}
        disabled={pending}
      >
        {pending ? "Exporting…" : label}
      </button>
      {notice && (
        <p className="muted graph-export-notice" role="status">
          {notice}
        </p>
      )}
      {error && <p className="error">{error}</p>}
    </div>
  );
}
