import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";

import {
  ApiError,
  importTableFile,
  previewTableImport,
  type ColumnInference,
  type DelimiterChoice,
  type TableKind,
  type TableImportPreview,
} from "../api/client";

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Something went wrong. Please try again.";
}

function fileToBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const result = reader.result as string;
      const comma = result.indexOf(",");
      resolve(comma >= 0 ? result.slice(comma + 1) : result);
    };
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(file);
  });
}

export default function ImportWizard({ projectId }: { projectId: number }) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [fileName, setFileName] = useState("");
  const [contentBase64, setContentBase64] = useState("");
  const [hasHeader, setHasHeader] = useState(true);
  const [delimiter, setDelimiter] = useState<DelimiterChoice>("auto");
  const [name, setName] = useState("");
  const [kind, setKind] = useState<TableKind>("column");
  const [preview, setPreview] = useState<TableImportPreview | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  const queryKey = ["projects", String(projectId), "tables"];

  useEffect(() => {
    if (!contentBase64 || !fileName) return;
    let cancelled = false;
    setPending(true);
    setError(null);
    previewTableImport(projectId, {
      filename: fileName,
      content_base64: contentBase64,
      has_header: hasHeader,
      delimiter,
    })
      .then((result) => {
        if (!cancelled) setPreview(result);
      })
      .catch((err) => {
        if (!cancelled) setError(errorMessage(err));
      })
      .finally(() => {
        if (!cancelled) setPending(false);
      });
    return () => {
      cancelled = true;
    };
  }, [projectId, fileName, contentBase64, hasHeader, delimiter]);

  const onFileChange = async (file: File | undefined) => {
    setError(null);
    setPreview(null);
    if (!file) {
      setFileName("");
      setContentBase64("");
      return;
    }
    if (file.size > 5_000_000) {
      setError("File is larger than 5 MB.");
      return;
    }
    try {
      const base64 = await fileToBase64(file);
      setFileName(file.name);
      setContentBase64(base64);
      if (!name) setName(file.name.replace(/\.[^.]+$/, ""));
    } catch {
      setError("Could not read the selected file.");
    }
  };

  const onConfirm = async (event: FormEvent) => {
    event.preventDefault();
    if (!contentBase64 || !fileName) {
      setError("Choose a file first.");
      return;
    }
    setError(null);
    try {
      const table = await importTableFile(projectId, {
        name,
        kind,
        filename: fileName,
        content_base64: contentBase64,
        has_header: hasHeader,
        delimiter,
      });
      await queryClient.invalidateQueries({ queryKey });
      navigate(`/tables/${table.id}`);
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  return (
    <details className="import-details">
      <summary>Import wizard (CSV / Excel)</summary>
      <form className="stack" onSubmit={onConfirm}>
        <div className="table-form-row">
          <div>
            <label htmlFor="wizard-file">File</label>
            <input
              id="wizard-file"
              type="file"
              accept=".csv,.tsv,.txt,.xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,text/csv,text/tab-separated-values,text/plain"
              onChange={(event) => void onFileChange(event.target.files?.[0])}
            />
            {fileName && <span className="muted">Loaded {fileName}</span>}
          </div>
          <div>
            <label htmlFor="wizard-name">Table name</label>
            <input
              id="wizard-name"
              value={name}
              onChange={(event) => setName(event.target.value)}
              maxLength={200}
              required
            />
          </div>
          <div>
            <label htmlFor="wizard-kind">Kind</label>
            <select
              id="wizard-kind"
              value={kind}
              onChange={(event) => setKind(event.target.value as TableKind)}
            >
              <option value="column">Column</option>
              <option value="xy">XY</option>
              <option value="grouped">Grouped</option>
              <option value="contingency">Contingency</option>
              <option value="survival">Survival</option>
              <option value="parts_of_whole">Parts of whole</option>
              <option value="multiple_variables">Multiple variables</option>
            </select>
          </div>
        </div>
        <div className="table-form-row">
          <div>
            <label htmlFor="wizard-delimiter">Delimiter</label>
            <select
              id="wizard-delimiter"
              value={delimiter}
              onChange={(event) => setDelimiter(event.target.value as DelimiterChoice)}
            >
              <option value="auto">Auto-detect</option>
              <option value=",">Comma</option>
              <option value="\t">Tab</option>
              <option value=";">Semicolon</option>
            </select>
          </div>
          <label className="inline-check">
            <input
              type="checkbox"
              checked={hasHeader}
              onChange={(event) => setHasHeader(event.target.checked)}
            />
            First row is a header
          </label>
          <button type="submit" disabled={pending || !contentBase64}>
            {pending ? "Working…" : "Import table"}
          </button>
        </div>
        {error && <p className="error">{error}</p>}
        {preview && (
          <div className="stack">
            <p className="muted">
              Preview: {preview.rows.length} rows, {preview.titles.length} columns
            </p>
            <table className="import-preview">
              <thead>
                <tr>
                  {preview.titles.map((title, index) => (
                    <th key={index}>{title}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {preview.rows.slice(0, 5).map((row, rowIndex) => (
                  <tr key={rowIndex}>
                    {row.map((cell, cellIndex) => (
                      <td key={cellIndex}>{cell ?? ""}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
            <ul className="muted">
              {preview.inferred.map((column: ColumnInference) => (
                <li key={column.index}>
                  {column.title}: {column.is_numeric ? "numeric" : "text"} (
                  {column.non_null_count} non-empty, {column.distinct_count} distinct)
                </li>
              ))}
            </ul>
          </div>
        )}
      </form>
    </details>
  );
}
