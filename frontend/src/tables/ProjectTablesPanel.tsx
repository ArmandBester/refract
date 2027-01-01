import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import ImportWizard from "./ImportWizard";
import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";

import {
  ApiError,
  createTable,
  deleteTable,
  importTable,
  listTables,
  type DelimiterChoice,
  type TableKind,
} from "../api/client";

const KIND_LABELS: Record<TableKind, string> = {
  column: "Column",
  xy: "XY",
  grouped: "Grouped",
  contingency: "Contingency",
  survival: "Survival",
  parts_of_whole: "Parts of whole",
  multiple_variables: "Multiple variables",
};

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Something went wrong. Please try again.";
}

export default function ProjectTablesPanel({ projectId }: { projectId: number }) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const [kind, setKind] = useState<TableKind>("column");
  const [fileName, setFileName] = useState("");
  const [csvText, setCsvText] = useState("");
  const [importName, setImportName] = useState("");
  const [importKind, setImportKind] = useState<TableKind>("column");
  const [hasHeader, setHasHeader] = useState(true);
  const [delimiter, setDelimiter] = useState<DelimiterChoice>("auto");
  const [fileError, setFileError] = useState<string | null>(null);

  const queryKey = ["projects", String(projectId), "tables"];
  const tablesQuery = useQuery({ queryKey, queryFn: () => listTables(projectId) });

  const invalidateTables = async () => {
    await queryClient.invalidateQueries({ queryKey });
  };

  const createMutation = useMutation({
    mutationFn: () => createTable(projectId, name, kind),
    onSuccess: async (table) => {
      await invalidateTables();
      navigate(`/tables/${table.id}`);
    },
  });

  const importMutation = useMutation({
    mutationFn: () =>
      importTable(projectId, {
        name: importName,
        kind: importKind,
        csv_text: csvText,
        has_header: hasHeader,
        delimiter,
      }),
    onSuccess: async (table) => {
      await invalidateTables();
      navigate(`/tables/${table.id}`);
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => deleteTable(id),
    onSuccess: invalidateTables,
  });

  const onFileChange = async (file: File | undefined) => {
    setFileError(null);
    if (!file) {
      setFileName("");
      setCsvText("");
      return;
    }
    if (file.size > 5_000_000) {
      setFileError("File is larger than 5 MB.");
      setFileName("");
      setCsvText("");
      return;
    }
    try {
      const text = await file.text();
      setCsvText(text);
      setFileName(file.name);
      if (!importName) setImportName(file.name.replace(/\.[^.]+$/, ""));
    } catch {
      setFileError("Could not read the selected file.");
    }
  };

  const onCreate = (event: FormEvent) => {
    event.preventDefault();
    createMutation.mutate();
  };

  const onImport = (event: FormEvent) => {
    event.preventDefault();
    if (!csvText) {
      setFileError("Choose a CSV or TSV file first.");
      return;
    }
    importMutation.mutate();
  };

  return (
    <div className="card stack">
      <h2>Tables</h2>
      {tablesQuery.isLoading && <p className="muted">Loading tables…</p>}
      {tablesQuery.isError && <p className="error">{errorMessage(tablesQuery.error)}</p>}
      {tablesQuery.data && tablesQuery.data.length === 0 && (
        <p className="muted">No tables yet.</p>
      )}
      {tablesQuery.data?.map((table) => (
        <div className="row table-list-row" key={table.id}>
          <span>
            <Link to={`/tables/${table.id}`}>{table.name}</Link>{" "}
            <span className="muted">
              ({KIND_LABELS[table.kind]}, {table.row_count} rows × {table.column_count} columns)
            </span>
          </span>
          <button
            type="button"
            className="secondary"
            disabled={deleteMutation.isPending}
            onClick={() => {
              if (window.confirm(`Delete table "${table.name}"?`)) {
                deleteMutation.mutate(table.id);
              }
            }}
          >
            Delete
          </button>
        </div>
      ))}
      {deleteMutation.isError && <p className="error">{errorMessage(deleteMutation.error)}</p>}

      <form className="stack" onSubmit={onCreate}>
        <h3>New table</h3>
        <div className="table-form-row">
          <div>
            <label htmlFor="table-name">Table name</label>
            <input
              id="table-name"
              value={name}
              onChange={(event) => setName(event.target.value)}
              maxLength={200}
              required
            />
          </div>
          <div>
            <label htmlFor="table-kind">Kind</label>
            <select
              id="table-kind"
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
          <button type="submit" disabled={createMutation.isPending}>
            {createMutation.isPending ? "Creating…" : "Create table"}
          </button>
        </div>
        {createMutation.isError && <p className="error">{errorMessage(createMutation.error)}</p>}
      </form>

      <details className="import-details">
        <summary>Import from CSV or TSV</summary>
        <form className="stack" onSubmit={onImport}>
          <div className="table-form-row">
            <div>
              <label htmlFor="csv-file">File</label>
              <input
                id="csv-file"
                type="file"
                accept=".csv,.tsv,.txt,text/csv,text/tab-separated-values,text/plain"
                onChange={(event) => void onFileChange(event.target.files?.[0])}
              />
              {fileName && <span className="muted">Loaded {fileName}</span>}
            </div>
            <div>
              <label htmlFor="import-name">Table name</label>
              <input
                id="import-name"
                value={importName}
                onChange={(event) => setImportName(event.target.value)}
                maxLength={200}
                required
              />
            </div>
            <div>
              <label htmlFor="import-kind">Kind</label>
              <select
                id="import-kind"
                value={importKind}
                onChange={(event) => setImportKind(event.target.value as TableKind)}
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
              <label htmlFor="import-delimiter">Delimiter</label>
              <select
                id="import-delimiter"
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
            <button type="submit" disabled={importMutation.isPending}>
              {importMutation.isPending ? "Importing…" : "Import table"}
            </button>
          </div>
          {fileError && <p className="error">{fileError}</p>}
          {importMutation.isError && (
            <p className="error">{errorMessage(importMutation.error)}</p>
          )}
        </form>
      </details>

      <ImportWizard projectId={projectId} />
    </div>
  );
}
