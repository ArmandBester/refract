import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";

import {
  ApiError,
  importTableFile,
  previewTableImport,
  type ColumnInference,
  type ColumnRole,
  type ColumnSpec,
  type DelimiterChoice,
  type SummarySdKind,
  type TableEntryMode,
  type TableKind,
  type TableImportPreview,
} from "../api/client";

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Something went wrong. Please try again.";
}

function defaultColumnRole(kind: TableKind, index: number): ColumnRole {
  if (kind === "parts_of_whole") return index === 0 ? "label" : "value";
  if (kind === "xy") return index === 0 ? "x" : "y";
  if (kind === "contingency") return index === 0 ? "label" : "value";
  if (kind === "survival") {
    if (index === 0) return "time";
    if (index === 1) return "event";
    if (index === 2) return "group";
    return "covariate";
  }
  return "value";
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
  const [entryMode, setEntryMode] = useState<TableEntryMode>("raw");
  const [summarySdKind, setSummarySdKind] = useState<SummarySdKind>("sd");
  const [preview, setPreview] = useState<TableImportPreview | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const [columnTitles, setColumnTitles] = useState<string[]>([]);
  const [columnRoles, setColumnRoles] = useState<ColumnRole[]>([]);

  const queryKey = ["projects", String(projectId), "tables"];

  useEffect(() => {
    if (!preview) {
      setColumnTitles([]);
      setColumnRoles([]);
      return;
    }
    setColumnTitles(preview.titles);
    setColumnRoles(preview.titles.map((_, index) => defaultColumnRole(kind, index)));
  }, [preview, kind]);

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
      const columns: ColumnSpec[] = columnTitles.map((title, index) => ({
        title: title.trim() || preview?.titles[index] || `Column ${index + 1}`,
        role: columnRoles[index] || defaultColumnRole(kind, index),
        group: null,
      }));
      const table = await importTableFile(projectId, {
        name,
        kind,
        entry_mode: kind === "column" ? entryMode : "raw",
        summary_sd_kind: kind === "column" && entryMode === "summary" ? summarySdKind : null,
        filename: fileName,
        content_base64: contentBase64,
        has_header: hasHeader,
        delimiter,
        columns,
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
              onChange={(event) => {
                setKind(event.target.value as TableKind);
                setEntryMode("raw");
              }}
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
          {kind === "column" && (
            <div>
              <label htmlFor="wizard-entry-mode">Entry mode</label>
              <select
                id="wizard-entry-mode"
                value={entryMode}
                onChange={(event) => setEntryMode(event.target.value as TableEntryMode)}
              >
                <option value="raw">Raw values</option>
                <option value="summary">Mean, SD (or SEM), N</option>
              </select>
            </div>
          )}
          {kind === "column" && entryMode === "summary" && (
            <div>
              <label htmlFor="wizard-sd-kind">Spread type</label>
              <select
                id="wizard-sd-kind"
                value={summarySdKind}
                onChange={(event) => setSummarySdKind(event.target.value as SummarySdKind)}
              >
                <option value="sd">Standard deviation</option>
                <option value="sem">Standard error</option>
              </select>
            </div>
          )}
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
            <table className="import-preview">
              <thead>
                <tr>
                  <th>Column</th>
                  <th>Title override</th>
                  <th>Role override</th>
                  <th>Inferred type</th>
                </tr>
              </thead>
              <tbody>
                {preview.inferred.map((column: ColumnInference) => (
                  <tr key={column.index}>
                    <td>{column.title}</td>
                    <td>
                      <input
                        value={columnTitles[column.index] ?? ""}
                        onChange={(event) => {
                          const next = [...columnTitles];
                          next[column.index] = event.target.value;
                          setColumnTitles(next);
                        }}
                      />
                    </td>
                    <td>
                      <select
                        value={columnRoles[column.index] ?? defaultColumnRole(kind, column.index)}
                        onChange={(event) => {
                          const next = [...columnRoles];
                          next[column.index] = event.target.value as ColumnRole;
                          setColumnRoles(next);
                        }}
                      >
                        <option value="value">value</option>
                        <option value="x">x</option>
                        <option value="y">y</option>
                        <option value="label">label</option>
                        <option value="time">time</option>
                        <option value="event">event</option>
                        <option value="group">group</option>
                        <option value="covariate">covariate</option>
                      </select>
                    </td>
                    <td>{column.is_numeric ? "numeric" : "text"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </form>
    </details>
  );
}
