import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  computeLogisticRegression,
  type ColumnSpec,
  type LogisticRegressionParams,
  type LogisticRegressionReferenceLevel,
} from "../api/client";
import LogisticRegressionResultView from "./LogisticRegressionResultView";
import SaveAnalysisControl from "./SaveAnalysisControl";

function columnTitle(columns: ColumnSpec[], index: number): string {
  const title = columns[index]?.title.trim();
  return title || `Column ${index + 1}`;
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Logistic regression could not be computed.";
}

export default function LogisticRegressionPanel({
  tableId,
  revision,
  columns,
}: {
  tableId: number;
  revision: number;
  columns: ColumnSpec[];
}) {
  const [outcomeIndex, setOutcomeIndex] = useState<string>("");
  const [predictorIndices, setPredictorIndices] = useState<number[]>([]);
  const [referenceDrafts, setReferenceDrafts] = useState<Record<number, string>>({});
  const [confidencePercent, setConfidencePercent] = useState("95");
  const [alpha, setAlpha] = useState("0.05");
  const [applied, setApplied] = useState<LogisticRegressionParams | null>(null);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["logistic-regression", tableId, revision, applied],
    queryFn: () => computeLogisticRegression(tableId, applied!),
    enabled: applied !== null,
  });

  const togglePredictor = (index: number) => {
    setPredictorIndices((current) =>
      current.includes(index)
        ? current.filter((value) => value !== index)
        : [...current, index].sort((a, b) => a - b),
    );
  };

  const changeOutcome = (value: string) => {
    setOutcomeIndex(value);
    if (value === "") return;
    const outcome = Number(value);
    setPredictorIndices((current) => current.filter((index) => index !== outcome));
  };

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    if (outcomeIndex === "") {
      setFormError("Choose an outcome column.");
      return;
    }
    if (predictorIndices.length === 0) {
      setFormError("Choose at least one predictor column.");
      return;
    }
    const outcomeColumn = Number(outcomeIndex);
    if (predictorIndices.includes(outcomeColumn)) {
      setFormError("The outcome column cannot also be a predictor.");
      return;
    }
    const confidence = Number(confidencePercent);
    if (!Number.isFinite(confidence) || confidence <= 0 || confidence >= 100) {
      setFormError("Confidence level must be between 0 and 100 (exclusive).");
      return;
    }
    const alphaValue = Number(alpha);
    if (!Number.isFinite(alphaValue) || alphaValue <= 0 || alphaValue >= 1) {
      setFormError("Alpha must be between 0 and 1 (exclusive).");
      return;
    }
    const usedIndices = [outcomeColumn, ...predictorIndices];
    const referenceLevels: LogisticRegressionReferenceLevel[] = [];
    for (const index of usedIndices) {
      const level = (referenceDrafts[index] ?? "").trim();
      if (level !== "") {
        referenceLevels.push({ column_index: index, level });
      }
    }
    setFormError(null);
    setApplied({
      outcome_column: outcomeColumn,
      predictor_columns: predictorIndices,
      reference_levels: referenceLevels,
      confidence_level: confidence / 100,
      alpha: alphaValue,
    });
  };

  const usedIndices =
    outcomeIndex === "" ? [] : [Number(outcomeIndex), ...predictorIndices];

  return (
    <section className="card descriptive-panel">
      <div className="row">
        <div>
          <h2>Logistic regression</h2>
          <p className="muted">
            Choose one binary outcome column and one or more predictor columns.
            Columns where every non-missing value is a number are coded as numeric.
            Other columns are coded as categorical. Enter an explicit reference level
            for each categorical column, including the outcome. Leave the reference
            level blank for numeric columns. Rows with missing values are excluded
            listwise. Results update after each save.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="logistic-outcome">Outcome column</label>
          <select
            id="logistic-outcome"
            value={outcomeIndex}
            onChange={(event) => changeOutcome(event.target.value)}
          >
            <option value="">Choose outcome…</option>
            {columns.map((_column, index) => (
              <option key={index} value={String(index)}>
                {columnTitle(columns, index)}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="logistic-confidence">Confidence level (%)</label>
          <input
            id="logistic-confidence"
            type="number"
            min="0.01"
            max="99.99"
            step="any"
            value={confidencePercent}
            onChange={(event) => setConfidencePercent(event.target.value)}
          />
        </div>
        <div>
          <label htmlFor="logistic-alpha">Alpha</label>
          <input
            id="logistic-alpha"
            type="number"
            min="0.001"
            max="0.999"
            step="any"
            value={alpha}
            onChange={(event) => setAlpha(event.target.value)}
          />
        </div>
        <button type="submit">
          {applied === null ? "Run logistic regression" : "Recalculate"}
        </button>
      </form>

      <fieldset className="logistic-columns">
        <legend>Predictor columns</legend>
        {columns.map((_column, index) => {
          const outcome = outcomeIndex === "" ? null : Number(outcomeIndex);
          const disabled = outcome === index;
          return (
            <label key={index} className="checkbox-row">
              <input
                type="checkbox"
                checked={predictorIndices.includes(index)}
                disabled={disabled}
                onChange={() => togglePredictor(index)}
              />
              {columnTitle(columns, index)}
              {disabled && <span className="muted"> (outcome)</span>}
            </label>
          );
        })}
        {columns.length === 0 && <p className="muted">Add columns to the table first.</p>}
      </fieldset>

      {usedIndices.length > 0 && (
        <fieldset className="logistic-reference-levels">
          <legend>Reference levels</legend>
          <p className="muted">
            Required for categorical columns. Enter the level to use as the reference.
            For the outcome, the other level is the event. Leave blank for numeric
            columns.
          </p>
          {usedIndices.map((index) => (
            <label key={index} htmlFor={`logistic-reference-${index}`}>
              {index === Number(outcomeIndex) ? "Outcome" : "Predictor"}:{" "}
              {columnTitle(columns, index)} reference level
              <input
                id={`logistic-reference-${index}`}
                type="text"
                value={referenceDrafts[index] ?? ""}
                placeholder="Blank for numeric columns"
                onChange={(event) =>
                  setReferenceDrafts({
                    ...referenceDrafts,
                    [index]: event.target.value,
                  })
                }
              />
            </label>
          ))}
        </fieldset>
      )}

      {formError && <p className="error">{formError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {applied !== null && resultQuery.isLoading && (
        <p>Computing logistic regression…</p>
      )}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="logistic-regression"
            params={resultQuery.data.params}
          />
          <LogisticRegressionResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
