import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  computeNWayAnova,
  type ColumnSpec,
  type NWayAnovaParams,
} from "../api/client";
import NAwayAnovaResultView from "./NAwayAnovaResultView";
import SaveAnalysisControl from "./SaveAnalysisControl";

function columnTitle(columns: ColumnSpec[], index: number): string {
  const title = columns[index]?.title.trim();
  return title || `Column ${index + 1}`;
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "N-way ANOVA could not be computed.";
}

export default function NAwayAnovaPanel({
  tableId,
  revision,
  columns,
}: {
  tableId: number;
  revision: number;
  columns: ColumnSpec[];
}) {
  const [responseIndex, setResponseIndex] = useState<string>("");
  const [factorIndices, setFactorIndices] = useState<number[]>([]);
  const [draftAlpha, setDraftAlpha] = useState("0.05");
  const [applied, setApplied] = useState<NWayAnovaParams | null>(null);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["n-way-anova", tableId, revision, applied],
    queryFn: () => computeNWayAnova(tableId, applied!),
    enabled: applied !== null,
  });

  const toggleFactor = (index: number) => {
    setFactorIndices((current) =>
      current.includes(index)
        ? current.filter((value) => value !== index)
        : [...current, index],
    );
  };

  const moveFactor = (position: number, offset: number) => {
    setFactorIndices((current) => {
      const target = position + offset;
      if (target < 0 || target >= current.length) return current;
      const next = [...current];
      [next[position], next[target]] = [next[target], next[position]];
      return next;
    });
  };

  const changeResponse = (value: string) => {
    setResponseIndex(value);
    if (value === "") return;
    const response = Number(value);
    setFactorIndices((current) => current.filter((index) => index !== response));
  };

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    if (responseIndex === "") {
      setFormError("Choose a response column.");
      return;
    }
    if (factorIndices.length < 2 || factorIndices.length > 5) {
      setFormError("Choose between 2 and 5 factor columns.");
      return;
    }
    const alpha = Number(draftAlpha);
    if (!Number.isFinite(alpha) || alpha <= 0 || alpha >= 1) {
      setFormError("Alpha must be between 0 and 1 (exclusive).");
      return;
    }
    setFormError(null);
    setApplied({
      response_column: Number(responseIndex),
      factor_columns: factorIndices,
      alpha,
    });
  };

  const responseColumn = responseIndex === "" ? null : Number(responseIndex);

  return (
    <section className="card descriptive-panel">
      <div className="row">
        <div>
          <h2>N-way ANOVA</h2>
          <p className="muted">
            Ordinary between-subjects factorial ANOVA for Multiple variables tables.
            Choose one numeric response column and two to five factor columns. All
            interactions use Type I sequential sums of squares in the factor order shown.
            Rows with a missing or non-numeric response, or a missing factor value, are
            excluded. Results update after each save.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="n-way-anova-response">Response column</label>
          <select
            id="n-way-anova-response"
            value={responseIndex}
            onChange={(event) => changeResponse(event.target.value)}
          >
            <option value="">Choose response…</option>
            {columns.map((_column, index) => (
              <option key={index} value={String(index)}>
                {columnTitle(columns, index)}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="n-way-anova-alpha">Alpha</label>
          <input
            id="n-way-anova-alpha"
            type="number"
            min="0.0001"
            max="0.9999"
            step="any"
            value={draftAlpha}
            onChange={(event) => setDraftAlpha(event.target.value)}
          />
        </div>
        <button type="submit">
          {applied === null ? "Run N-way ANOVA" : "Recalculate"}
        </button>
      </form>

      <fieldset className="logistic-columns">
        <legend>Factors</legend>
        {columns.map((_column, index) => {
          const disabled = responseColumn === index;
          return (
            <label key={index} className="checkbox-row">
              <input
                type="checkbox"
                checked={factorIndices.includes(index)}
                disabled={disabled}
                onChange={() => toggleFactor(index)}
              />
              {columnTitle(columns, index)}
              {disabled && <span className="muted"> (response)</span>}
            </label>
          );
        })}
        {columns.length === 0 && <p className="muted">Add columns to the table first.</p>}
      </fieldset>

      {factorIndices.length > 0 && (
        <fieldset className="logistic-reference-levels">
          <legend>Factor order</legend>
          <p className="muted">
            Type I sums of squares enter terms in this order. Use the buttons to reorder
            factors.
          </p>
          {factorIndices.map((index, position) => (
            <div key={index} className="row">
              <span>
                {position + 1}. {columnTitle(columns, index)}
              </span>
              <button
                type="button"
                disabled={position === 0}
                onClick={() => moveFactor(position, -1)}
              >
                Move earlier
              </button>
              <button
                type="button"
                disabled={position === factorIndices.length - 1}
                onClick={() => moveFactor(position, 1)}
              >
                Move later
              </button>
            </div>
          ))}
        </fieldset>
      )}

      {formError && <p className="error">{formError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {applied !== null && resultQuery.isLoading && <p>Computing N-way ANOVA…</p>}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="n-way-anova"
            params={resultQuery.data.params}
          />
          <NAwayAnovaResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
