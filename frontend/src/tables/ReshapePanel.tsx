import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";

import {
  ApiError,
  createTableReshape,
  type ColumnRole,
  type ColumnSpec,
  type TableData,
  type TableKind,
  type TableReshapeParams,
} from "../api/client";

const KINDS: { value: TableKind; label: string }[] = [
  { value: "column", label: "Column" },
  { value: "xy", label: "XY" },
  { value: "grouped", label: "Grouped" },
  { value: "contingency", label: "Contingency" },
  { value: "survival", label: "Survival" },
  { value: "parts_of_whole", label: "Parts of whole" },
  { value: "multiple_variables", label: "Multiple variables" },
];

const ROLES: ColumnRole[] = [
  "value",
  "x",
  "y",
  "label",
  "time",
  "event",
  "group",
  "covariate",
];

type ColumnDraft = {
  title: string;
  role: ColumnRole;
  group: string;
};

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "The reshaped table could not be created.";
}

export default function ReshapePanel({
  tableId,
  projectId,
  tableName,
  columns,
}: {
  tableId: number;
  projectId: number;
  tableName: string;
  columns: ColumnSpec[];
}) {
  const queryClient = useQueryClient();
  const [name, setName] = useState(`${tableName} reshaped`);
  const [targetKind, setTargetKind] = useState<TableKind>("column");
  const [drafts, setDrafts] = useState<ColumnDraft[]>(() =>
    columns.map((column, index) => ({
      title: column.title.trim() || `Column ${index + 1}`,
      role: column.role,
      group: column.group ?? "",
    })),
  );
  const [formError, setFormError] = useState<string | null>(null);
  const [createdTable, setCreatedTable] = useState<TableData | null>(null);

  const mutation = useMutation({
    mutationFn: (params: TableReshapeParams) => createTableReshape(tableId, params),
    onSuccess: async (table) => {
      setCreatedTable(table);
      await queryClient.invalidateQueries({
        queryKey: ["projects", String(projectId), "tables"],
      });
    },
  });

  const updateDraft = (index: number, patch: Partial<ColumnDraft>) => {
    setDrafts((current) =>
      current.map((draft, position) =>
        position === index ? { ...draft, ...patch } : draft,
      ),
    );
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    setCreatedTable(null);
    const trimmedName = name.trim();
    if (!trimmedName) {
      setFormError("Enter a name for the new table.");
      return;
    }
    const mapped: TableReshapeParams["columns"] = [];
    for (const [index, draft] of drafts.entries()) {
      const title = draft.title.trim();
      if (!title) {
        setFormError(`Enter a title for source column ${index + 1}.`);
        return;
      }
      const group = draft.group.trim();
      mapped.push({
        source_column_index: index,
        title,
        role: draft.role,
        group: group === "" ? null : group,
      });
    }
    setFormError(null);
    mutation.mutate({ name: trimmedName, target_kind: targetKind, columns: mapped });
  };

  return (
    <section className="card descriptive-panel">
      <div>
        <h2>Reshape into another table kind</h2>
        <p className="muted">
          Choose a new table kind and set the title, role, and group for each column.
          Rows and cells are copied as they are. A new table is created in this
          project, and the source table is unchanged.
        </p>
      </div>

      <form className="stack descriptive-controls" onSubmit={submit}>
        <div className="table-form-row">
          <div>
            <label htmlFor="reshape-name">New table name</label>
            <input
              id="reshape-name"
              value={name}
              maxLength={200}
              onChange={(event) => setName(event.target.value)}
            />
          </div>
          <div>
            <label htmlFor="reshape-kind">New table kind</label>
            <select
              id="reshape-kind"
              value={targetKind}
              onChange={(event) => setTargetKind(event.target.value as TableKind)}
            >
              {KINDS.map((kind) => (
                <option key={kind.value} value={kind.value}>
                  {kind.label}
                </option>
              ))}
            </select>
          </div>
        </div>

        <fieldset className="logistic-columns">
          <legend>Columns ({columns.length})</legend>
          {drafts.map((draft, index) => (
            <div key={index} className="table-form-row">
              <div>
                <label htmlFor={`reshape-title-${index}`}>
                  Source column {index + 1} title
                </label>
                <input
                  id={`reshape-title-${index}`}
                  value={draft.title}
                  maxLength={200}
                  onChange={(event) => updateDraft(index, { title: event.target.value })}
                />
              </div>
              <div>
                <label htmlFor={`reshape-role-${index}`}>Role</label>
                <select
                  id={`reshape-role-${index}`}
                  value={draft.role}
                  onChange={(event) =>
                    updateDraft(index, { role: event.target.value as ColumnRole })
                  }
                >
                  {ROLES.map((role) => (
                    <option key={role} value={role}>
                      {role}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor={`reshape-group-${index}`}>Group (optional)</label>
                <input
                  id={`reshape-group-${index}`}
                  value={draft.group}
                  maxLength={200}
                  onChange={(event) => updateDraft(index, { group: event.target.value })}
                />
              </div>
            </div>
          ))}
        </fieldset>

        {formError && <p className="error">{formError}</p>}
        {mutation.isError && <p className="error">{errorMessage(mutation.error)}</p>}
        {createdTable && (
          <p className="muted">
            Created{" "}
            <Link to={`/tables/${createdTable.id}`}>{createdTable.name}</Link> (
            {createdTable.rows.length} rows × {createdTable.columns.length} columns).
          </p>
        )}

        <div>
          <button type="submit" disabled={mutation.isPending}>
            {mutation.isPending ? "Creating…" : "Create reshaped table"}
          </button>
        </div>
      </form>
    </section>
  );
}
