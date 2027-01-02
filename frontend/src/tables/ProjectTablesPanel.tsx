import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import ImportWizard from "./ImportWizard";
import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";

import {
  ApiError,
  createTable,
  deleteTable,
  listTables,
  type TableEntryMode,
  type TableKind,
  type SummarySdKind,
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
  const [entryMode, setEntryMode] = useState<TableEntryMode>("raw");
  const [summarySdKind, setSummarySdKind] = useState<SummarySdKind>("sd");

  const queryKey = ["projects", String(projectId), "tables"];
  const tablesQuery = useQuery({ queryKey, queryFn: () => listTables(projectId) });

  const invalidateTables = async () => {
    await queryClient.invalidateQueries({ queryKey });
  };

  const createMutation = useMutation({
    mutationFn: () =>
      createTable(
        projectId,
        name,
        kind,
        kind === "column" ? entryMode : "raw",
        kind === "column" && entryMode === "summary" ? summarySdKind : null,
      ),
    onSuccess: async (table) => {
      await invalidateTables();
      navigate(`/tables/${table.id}`);
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => deleteTable(id),
    onSuccess: invalidateTables,
  });

  const onCreate = (event: FormEvent) => {
    event.preventDefault();
    createMutation.mutate();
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
              <label htmlFor="table-entry-mode">Entry mode</label>
              <select
                id="table-entry-mode"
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
              <label htmlFor="table-sd-kind">Spread type</label>
              <select
                id="table-sd-kind"
                value={summarySdKind}
                onChange={(event) => setSummarySdKind(event.target.value as SummarySdKind)}
              >
                <option value="sd">Standard deviation</option>
                <option value="sem">Standard error</option>
              </select>
            </div>
          )}
          <button type="submit" disabled={createMutation.isPending}>
            {createMutation.isPending ? "Creating…" : "Create table"}
          </button>
        </div>
        {createMutation.isError && <p className="error">{errorMessage(createMutation.error)}</p>}
      </form>

      <ImportWizard projectId={projectId} />
    </div>
  );
}
