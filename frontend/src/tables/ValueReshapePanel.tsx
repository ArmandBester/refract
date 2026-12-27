import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";

import {
  ApiError,
  createTableLongToWide,
  createTableWideToLong,
  type ColumnSpec,
  type TableData,
  type TableLongToWideParams,
  type TableWideToLongParams,
} from "../api/client";

type Mode = "wide_to_long" | "long_to_wide";

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "The reshaped table could not be created.";
}

function columnLabel(column: ColumnSpec, index: number): string {
  return column.title.trim() || `Column ${index + 1}`;
}

function toggleIndex(indices: number[], index: number): number[] {
  return indices.includes(index)
    ? indices.filter((value) => value !== index)
    : [...indices, index].sort((a, b) => a - b);
}

export default function ValueReshapePanel({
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
  const [mode, setMode] = useState<Mode>("wide_to_long");
  const [wideName, setWideName] = useState(`${tableName} long`);
  const [longName, setLongName] = useState(`${tableName} wide`);
  const [wideKeyColumns, setWideKeyColumns] = useState<number[]>([]);
  const [labels, setLabels] = useState<string[]>(() =>
    columns.map((column, index) => columnLabel(column, index)),
  );
  const [measureTitle, setMeasureTitle] = useState("Measure");
  const [readingTitle, setReadingTitle] = useState("Value");
  const [longKeyColumns, setLongKeyColumns] = useState<number[]>(() => {
    const nameIndex = columns.length > 1 ? 1 : 0;
    const valueIndex = columns.length > 1 ? columns.length - 1 : 0;
    return columns
      .map((_, index) => index)
      .filter((index) => index !== nameIndex && index !== valueIndex);
  });
  const [longNameIndex, setLongNameIndex] = useState(columns.length > 1 ? 1 : 0);
  const [longValueIndex, setLongValueIndex] = useState(
    columns.length > 1 ? columns.length - 1 : 0,
  );
  const [formError, setFormError] = useState<string | null>(null);
  const [createdTable, setCreatedTable] = useState<TableData | null>(null);

  const finish = async (table: TableData) => {
    setCreatedTable(table);
    await queryClient.invalidateQueries({
      queryKey: ["projects", String(projectId), "tables"],
    });
  };

  const wideMutation = useMutation({
    mutationFn: (params: TableWideToLongParams) => createTableWideToLong(tableId, params),
    onSuccess: finish,
  });
  const longMutation = useMutation({
    mutationFn: (params: TableLongToWideParams) => createTableLongToWide(tableId, params),
    onSuccess: finish,
  });
  const pending = wideMutation.isPending || longMutation.isPending;
  const mutationError = wideMutation.error ?? longMutation.error;

  const updateLabel = (index: number, value: string) => {
    setLabels((current) =>
      current.map((label, position) => (position === index ? value : label)),
    );
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    setCreatedTable(null);
    if (mode === "wide_to_long") {
      const name = wideName.trim();
      if (!name) {
        setFormError("Enter a name for the new table.");
        return;
      }
      if (!measureTitle.trim() || !readingTitle.trim()) {
        setFormError("Enter the name column title and the value column title.");
        return;
      }
      const valueColumns: TableWideToLongParams["value_columns"] = [];
      for (const [index, label] of labels.entries()) {
        if (wideKeyColumns.includes(index)) continue;
        const trimmed = label.trim();
        if (!trimmed) {
          setFormError(`Enter a label for column ${index + 1}.`);
          return;
        }
        valueColumns.push({ source_column_index: index, label: trimmed });
      }
      if (valueColumns.length === 0) {
        setFormError("Keep at least one column as a value column.");
        return;
      }
      setFormError(null);
      wideMutation.mutate({
        name,
        key_column_indices: wideKeyColumns,
        value_columns: valueColumns,
        name_column_title: measureTitle.trim(),
        value_column_title: readingTitle.trim(),
      });
      return;
    }
    const name = longName.trim();
    if (!name) {
      setFormError("Enter a name for the new table.");
      return;
    }
    if (longNameIndex === longValueIndex) {
      setFormError("Choose different columns for the name column and the value column.");
      return;
    }
    setFormError(null);
    longMutation.mutate({
      name,
      key_column_indices: longKeyColumns.filter(
        (index) => index !== longNameIndex && index !== longValueIndex,
      ),
      name_column_index: longNameIndex,
      value_column_index: longValueIndex,
    });
  };

  const nameValue = mode === "wide_to_long" ? wideName : longName;

  return (
    <section className="card descriptive-panel">
      <div>
        <h2>Reshape values</h2>
        <p className="muted">
          Change the table layout without changing the data. Wide-to-long stacks
          value columns into rows of a Multiple variables table. Long-to-wide turns
          name values into grouped columns of a Grouped table. A new table is
          created in this project, and the source table is unchanged.
        </p>
      </div>

      <form className="stack descriptive-controls" onSubmit={submit}>
        <div className="table-form-row">
          <div>
            <label htmlFor="value-reshape-mode">Layout change</label>
            <select
              id="value-reshape-mode"
              value={mode}
              onChange={(event) => {
                setMode(event.target.value as Mode);
                setCreatedTable(null);
                setFormError(null);
              }}
            >
              <option value="wide_to_long">Wide to long (Multiple variables)</option>
              <option value="long_to_wide">Long to wide (Grouped)</option>
            </select>
          </div>
          <div>
            <label htmlFor="value-reshape-name">New table name</label>
            <input
              id="value-reshape-name"
              value={nameValue}
              maxLength={200}
              onChange={(event) =>
                mode === "wide_to_long"
                  ? setWideName(event.target.value)
                  : setLongName(event.target.value)
              }
            />
          </div>
        </div>

        {mode === "wide_to_long" ? (
          <>
            <div className="table-form-row">
              <div>
                <label htmlFor="wide-name-title">Name column title</label>
                <input
                  id="wide-name-title"
                  value={measureTitle}
                  maxLength={200}
                  onChange={(event) => setMeasureTitle(event.target.value)}
                />
              </div>
              <div>
                <label htmlFor="wide-value-title">Value column title</label>
                <input
                  id="wide-value-title"
                  value={readingTitle}
                  maxLength={200}
                  onChange={(event) => setReadingTitle(event.target.value)}
                />
              </div>
            </div>
            <fieldset className="logistic-columns">
              <legend>Columns ({columns.length})</legend>
              {columns.map((column, index) => (
                <div key={index} className="table-form-row">
                  <div>
                    <label htmlFor={`wide-key-${index}`}>
                      <input
                        id={`wide-key-${index}`}
                        type="checkbox"
                        checked={wideKeyColumns.includes(index)}
                        onChange={() =>
                          setWideKeyColumns((current) => toggleIndex(current, index))
                        }
                      />{" "}
                      Keep {columnLabel(column, index)} as a key column
                    </label>
                  </div>
                  <div>
                    <label htmlFor={`wide-label-${index}`}>
                      Value label for {columnLabel(column, index)}
                    </label>
                    <input
                      id={`wide-label-${index}`}
                      value={labels[index] ?? ""}
                      maxLength={200}
                      disabled={wideKeyColumns.includes(index)}
                      onChange={(event) => updateLabel(index, event.target.value)}
                    />
                  </div>
                </div>
              ))}
            </fieldset>
          </>
        ) : (
          <>
            <div className="table-form-row">
              <div>
                <label htmlFor="long-name-column">Name column</label>
                <select
                  id="long-name-column"
                  value={longNameIndex}
                  onChange={(event) => setLongNameIndex(Number(event.target.value))}
                >
                  {columns.map((column, index) => (
                    <option key={index} value={index}>
                      {columnLabel(column, index)}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor="long-value-column">Value column</label>
                <select
                  id="long-value-column"
                  value={longValueIndex}
                  onChange={(event) => setLongValueIndex(Number(event.target.value))}
                >
                  {columns.map((column, index) => (
                    <option key={index} value={index}>
                      {columnLabel(column, index)}
                    </option>
                  ))}
                </select>
              </div>
            </div>
            <fieldset className="logistic-columns">
              <legend>Key columns ({columns.length})</legend>
              {columns.map((column, index) => (
                <div key={index}>
                  <label htmlFor={`long-key-${index}`}>
                    <input
                      id={`long-key-${index}`}
                      type="checkbox"
                      checked={
                        longKeyColumns.includes(index) &&
                        index !== longNameIndex &&
                        index !== longValueIndex
                      }
                      disabled={index === longNameIndex || index === longValueIndex}
                      onChange={() =>
                        setLongKeyColumns((current) => toggleIndex(current, index))
                      }
                    />{" "}
                    {columnLabel(column, index)}
                  </label>
                </div>
              ))}
            </fieldset>
          </>
        )}

        {formError && <p className="error">{formError}</p>}
        {mutationError && <p className="error">{errorMessage(mutationError)}</p>}
        {createdTable && (
          <p className="muted">
            Created{" "}
            <Link to={`/tables/${createdTable.id}`}>{createdTable.name}</Link> (
            {createdTable.rows.length} rows × {createdTable.columns.length} columns).
          </p>
        )}

        <div>
          <button type="submit" disabled={pending}>
            {pending ? "Creating…" : "Reshape values"}
          </button>
        </div>
      </form>
    </section>
  );
}
