import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";

import {
  ApiError,
  createTableSubset,
  type ColumnSpec,
  type TableData,
  type TableSubsetOperator,
  type TableSubsetParams,
} from "../api/client";

type ConditionDraft = {
  columnIndex: string;
  operator: TableSubsetOperator;
  value: string;
};

const OPERATORS: { value: TableSubsetOperator; label: string }[] = [
  { value: "equals", label: "equals" },
  { value: "not_equals", label: "does not equal" },
  { value: "less_than", label: "less than" },
  { value: "less_than_or_equal", label: "less than or equal" },
  { value: "greater_than", label: "greater than" },
  { value: "greater_than_or_equal", label: "greater than or equal" },
  { value: "contains", label: "contains" },
];

function columnTitle(columns: ColumnSpec[], index: number): string {
  const title = columns[index]?.title.trim();
  return title || `Column ${index + 1}`;
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "The subset table could not be created.";
}

export default function SubsetPanel({
  tableId,
  projectId,
  tableName,
  columns,
  rowCount,
}: {
  tableId: number;
  projectId: number;
  tableName: string;
  columns: ColumnSpec[];
  rowCount: number;
}) {
  const queryClient = useQueryClient();
  const [name, setName] = useState(`${tableName} subset`);
  const [selectedColumns, setSelectedColumns] = useState<number[]>(() =>
    columns.map((_column, index) => index),
  );
  const [rowMode, setRowMode] = useState<"all" | "range" | "indices">("all");
  const [rowStart, setRowStart] = useState("1");
  const [rowEnd, setRowEnd] = useState(String(rowCount));
  const [rowIndicesText, setRowIndicesText] = useState("");
  const [conditions, setConditions] = useState<ConditionDraft[]>([]);
  const [formError, setFormError] = useState<string | null>(null);
  const [createdTable, setCreatedTable] = useState<TableData | null>(null);

  const mutation = useMutation({
    mutationFn: (params: TableSubsetParams) => createTableSubset(tableId, params),
    onSuccess: async (table) => {
      setCreatedTable(table);
      await queryClient.invalidateQueries({
        queryKey: ["projects", String(projectId), "tables"],
      });
    },
  });

  const toggleColumn = (index: number) => {
    setSelectedColumns((current) =>
      current.includes(index)
        ? current.filter((value) => value !== index)
        : [...current, index].sort((a, b) => a - b),
    );
  };

  const updateCondition = (index: number, patch: Partial<ConditionDraft>) => {
    setConditions((current) =>
      current.map((condition, position) =>
        position === index ? { ...condition, ...patch } : condition,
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
    const columnIndices = selectedColumns.filter(
      (index) => index >= 0 && index < columns.length,
    );
    if (columnIndices.length === 0) {
      setFormError("Choose at least one column.");
      return;
    }
    let rowSelection: TableSubsetParams["row_selection"];
    if (rowMode === "all") {
      rowSelection = { mode: "all" };
    } else if (rowMode === "range") {
      const start = Number(rowStart);
      const end = Number(rowEnd);
      if (
        !Number.isInteger(start) ||
        !Number.isInteger(end) ||
        start < 1 ||
        end < 1 ||
        start > rowCount ||
        end > rowCount ||
        start > end
      ) {
        setFormError(`Enter a valid row range between 1 and ${rowCount}.`);
        return;
      }
      rowSelection = { mode: "range", row_start: start - 1, row_end: end };
    } else {
      const parts = rowIndicesText
        .split(",")
        .map((part) => part.trim())
        .filter((part) => part !== "");
      if (parts.length === 0) {
        setFormError("Enter at least one row number.");
        return;
      }
      const rows: number[] = [];
      for (const part of parts) {
        const value = Number(part);
        if (!Number.isInteger(value) || value < 1 || value > rowCount) {
          setFormError(`Row numbers must be whole numbers between 1 and ${rowCount}.`);
          return;
        }
        if (rows.includes(value - 1)) {
          setFormError("Row numbers cannot repeat.");
          return;
        }
        rows.push(value - 1);
      }
      rowSelection = { mode: "indices", row_indices: rows };
    }
    const submittedConditions: TableSubsetParams["conditions"] = [];
    for (const condition of conditions) {
      if (condition.columnIndex === "") {
        setFormError("Choose a column for every condition.");
        return;
      }
      const value = condition.value.trim();
      if (value === "") {
        setFormError("Enter a value for every condition.");
        return;
      }
      submittedConditions.push({
        column_index: Number(condition.columnIndex),
        operator: condition.operator,
        value,
      });
    }
    setFormError(null);
    mutation.mutate({
      name: trimmedName,
      column_indices: columnIndices,
      row_selection: rowSelection,
      conditions: submittedConditions,
    });
  };

  const selectedCount = selectedColumns.filter(
    (index) => index >= 0 && index < columns.length,
  ).length;

  return (
    <section className="card descriptive-panel">
      <div className="row">
        <div>
          <h2>Create subset table</h2>
          <p className="muted">
            Select columns, rows, and optional conditions. All conditions must match.
            Missing cells do not match a condition. A new table is created in this
            project, and the source table is unchanged.
          </p>
        </div>
        {mutation.isPending && <span className="muted">Creating…</span>}
      </div>

      <form className="stack descriptive-controls" onSubmit={submit}>
        <div className="table-form-row">
          <div>
            <label htmlFor="subset-name">New table name</label>
            <input
              id="subset-name"
              value={name}
              maxLength={200}
              onChange={(event) => setName(event.target.value)}
            />
          </div>
          <div>
            <label htmlFor="subset-row-mode">Rows</label>
            <select
              id="subset-row-mode"
              value={rowMode}
              onChange={(event) =>
                setRowMode(event.target.value as "all" | "range" | "indices")
              }
            >
              <option value="all">All rows</option>
              <option value="range">Row range</option>
              <option value="indices">Selected row numbers</option>
            </select>
          </div>
          {rowMode === "range" && (
            <>
              <div>
                <label htmlFor="subset-row-start">From row (1-based)</label>
                <input
                  id="subset-row-start"
                  type="number"
                  min="1"
                  max={Math.max(rowCount, 1)}
                  value={rowStart}
                  onChange={(event) => setRowStart(event.target.value)}
                />
              </div>
              <div>
                <label htmlFor="subset-row-end">To row (inclusive)</label>
                <input
                  id="subset-row-end"
                  type="number"
                  min="1"
                  max={Math.max(rowCount, 1)}
                  value={rowEnd}
                  onChange={(event) => setRowEnd(event.target.value)}
                />
              </div>
            </>
          )}
          {rowMode === "indices" && (
            <div>
              <label htmlFor="subset-row-indices">Row numbers (1-based, comma-separated)</label>
              <input
                id="subset-row-indices"
                value={rowIndicesText}
                placeholder="1, 3, 5"
                onChange={(event) => setRowIndicesText(event.target.value)}
              />
            </div>
          )}
        </div>

        <fieldset className="logistic-columns">
          <legend>Columns to keep ({selectedCount} of {columns.length})</legend>
          {columns.map((_column, index) => (
            <label key={index} className="checkbox-row">
              <input
                type="checkbox"
                checked={selectedColumns.includes(index)}
                onChange={() => toggleColumn(index)}
              />
              {columnTitle(columns, index)}
            </label>
          ))}
        </fieldset>

        <fieldset className="logistic-columns">
          <legend>Conditions</legend>
          {conditions.map((condition, index) => (
            <div key={index} className="table-form-row">
              <div>
                <label htmlFor={`subset-condition-column-${index}`}>Column</label>
                <select
                  id={`subset-condition-column-${index}`}
                  value={condition.columnIndex}
                  onChange={(event) =>
                    updateCondition(index, { columnIndex: event.target.value })
                  }
                >
                  <option value="">Choose column…</option>
                  {columns.map((_column, columnIndex) => (
                    <option key={columnIndex} value={String(columnIndex)}>
                      {columnTitle(columns, columnIndex)}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor={`subset-condition-operator-${index}`}>Operator</label>
                <select
                  id={`subset-condition-operator-${index}`}
                  value={condition.operator}
                  onChange={(event) =>
                    updateCondition(index, {
                      operator: event.target.value as TableSubsetOperator,
                    })
                  }
                >
                  {OPERATORS.map((operator) => (
                    <option key={operator.value} value={operator.value}>
                      {operator.label}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor={`subset-condition-value-${index}`}>Value</label>
                <input
                  id={`subset-condition-value-${index}`}
                  value={condition.value}
                  onChange={(event) =>
                    updateCondition(index, { value: event.target.value })
                  }
                />
              </div>
              <button
                type="button"
                className="secondary"
                onClick={() =>
                  setConditions((current) =>
                    current.filter((_condition, position) => position !== index),
                  )
                }
              >
                Remove
              </button>
            </div>
          ))}
          <button
            type="button"
            className="secondary"
            onClick={() =>
              setConditions((current) => [
                ...current,
                { columnIndex: "", operator: "equals", value: "" },
              ])
            }
          >
            + Condition
          </button>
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
            {mutation.isPending ? "Creating…" : "Create subset table"}
          </button>
        </div>
      </form>
    </section>
  );
}
