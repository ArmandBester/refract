import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  computeNWayAnovaMeans,
  type ColumnSpec,
  type NWayAnovaMeansParams,
} from "../api/client";
import NAwayAnovaMeansResultView from "./NAwayAnovaMeansResultView";
import SaveAnalysisControl from "./SaveAnalysisControl";

function columnTitle(columns: ColumnSpec[], index: number): string {
  const title = columns[index]?.title.trim();
  return title || `Column ${index + 1}`;
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "N-way ANOVA adjusted means could not be computed.";
}

function marginOptions(factorCount: number): number[][] {
  const options: number[][] = [];
  for (let mask = 1; mask < 1 << factorCount; mask += 1) {
    const option: number[] = [];
    for (let position = 0; position < factorCount; position += 1) {
      if ((mask & (1 << position)) !== 0) option.push(position);
    }
    options.push(option);
  }
  return options.sort((left, right) => {
    if (left.length !== right.length) return left.length - right.length;
    for (let index = 0; index < left.length; index += 1) {
      if (left[index] !== right[index]) return left[index] - right[index];
    }
    return 0;
  });
}

function marginColumnKey(columnIndices: number[]): string {
  return [...columnIndices].sort((left, right) => left - right).join(",");
}

function marginKeyForOption(option: number[], factorIndices: number[]): string {
  return marginColumnKey(option.map((position) => factorIndices[position]));
}

function marginLabel(option: number[], columns: ColumnSpec[], factorIndices: number[]): string {
  return option.map((position) => columnTitle(columns, factorIndices[position])).join(" x ");
}

export default function NAwayAnovaMeansPanel({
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
  const [selectedMarginKeys, setSelectedMarginKeys] = useState<string[]>([]);
  const [draftConfidence, setDraftConfidence] = useState("0.95");
  const [applied, setApplied] = useState<NWayAnovaMeansParams | null>(null);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["n-way-anova-means", tableId, revision, applied],
    queryFn: () => computeNWayAnovaMeans(tableId, applied!),
    enabled: applied !== null,
  });

  const updateFactorIndices = (next: number[]) => {
    setFactorIndices(next);
    setSelectedMarginKeys((current) =>
      current.filter((key) =>
        key
          .split(",")
          .map(Number)
          .every((columnIndex) => next.includes(columnIndex)),
      ),
    );
  };

  const toggleFactor = (index: number) => {
    const next = factorIndices.includes(index)
      ? factorIndices.filter((value) => value !== index)
      : [...factorIndices, index];
    updateFactorIndices(next);
  };

  const moveFactor = (position: number, offset: number) => {
    const target = position + offset;
    if (target < 0 || target >= factorIndices.length) return;
    const next = [...factorIndices];
    [next[position], next[target]] = [next[target], next[position]];
    updateFactorIndices(next);
  };

  const changeResponse = (value: string) => {
    setResponseIndex(value);
    if (value === "") return;
    const response = Number(value);
    updateFactorIndices(factorIndices.filter((index) => index !== response));
  };

  const toggleMargin = (key: string) => {
    setSelectedMarginKeys((current) =>
      current.includes(key) ? current.filter((value) => value !== key) : [...current, key],
    );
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
    const options = marginOptions(factorIndices.length);
    const margins = options.filter((option) =>
      selectedMarginKeys.includes(marginKeyForOption(option, factorIndices)),
    );
    if (margins.length === 0) {
      setFormError("Choose at least one margin (a main effect or interaction).");
      return;
    }
    const confidenceLevel = Number(draftConfidence);
    if (!Number.isFinite(confidenceLevel) || confidenceLevel <= 0 || confidenceLevel >= 1) {
      setFormError("Confidence level must be between 0 and 1 (exclusive).");
      return;
    }
    setFormError(null);
    setApplied({
      response_column: Number(responseIndex),
      factor_columns: factorIndices,
      margins,
      confidence_level: confidenceLevel,
      weights: "proportional",
    });
  };

  const responseColumn = responseIndex === "" ? null : Number(responseIndex);
  const options = factorIndices.length >= 2 ? marginOptions(factorIndices.length) : [];

  return (
    <section className="card descriptive-panel">
      <div className="row">
        <div>
          <h2>N-way ANOVA adjusted means</h2>
          <p className="muted">
            Model-adjusted means with confidence intervals for a Multiple variables table
            after N-way ANOVA. Choose one response column, two to five factor columns, and
            the margins to report. Proportional weights use the observed marginal
            frequencies of the factors not in each margin. Rows with a missing or
            non-numeric response, or a missing factor value, are excluded. Results update
            after each save.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="n-way-anova-means-response">Response column</label>
          <select
            id="n-way-anova-means-response"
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
          <label htmlFor="n-way-anova-means-confidence">Confidence level</label>
          <input
            id="n-way-anova-means-confidence"
            type="number"
            min="0.0001"
            max="0.9999"
            step="any"
            value={draftConfidence}
            onChange={(event) => setDraftConfidence(event.target.value)}
          />
        </div>
        <div>
          <span className="muted">Weights: proportional (fixed)</span>
        </div>
        <button type="submit">
          {applied === null ? "Run adjusted means" : "Recalculate"}
        </button>
      </form>

      <fieldset className="logistic-columns">
        <legend>Factors</legend>
        {columns.map((_column, index) => {
          const disabled = responseColumn === index;
          const atLimit = factorIndices.length >= 5 && !factorIndices.includes(index);
          return (
            <label key={index} className="checkbox-row">
              <input
                type="checkbox"
                checked={factorIndices.includes(index)}
                disabled={disabled || atLimit}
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
            Margins use this factor order. Use the buttons to reorder factors.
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

      {factorIndices.length >= 2 && (
        <fieldset className="logistic-columns">
          <legend>Margins</legend>
          <p className="muted">
            Choose each main effect or interaction to report. Each margin lists factor
            positions in the factor order shown.
          </p>
          {options.map((option) => {
            const key = marginKeyForOption(option, factorIndices);
            return (
              <label key={key} className="checkbox-row">
                <input
                  type="checkbox"
                  checked={selectedMarginKeys.includes(key)}
                  onChange={() => toggleMargin(key)}
                />
                {marginLabel(option, columns, factorIndices)}
              </label>
            );
          })}
        </fieldset>
      )}

      {formError && <p className="error">{formError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {applied !== null && resultQuery.isLoading && (
        <p>Computing model-adjusted means…</p>
      )}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="n-way-anova-means"
            params={resultQuery.data.params}
          />
          <NAwayAnovaMeansResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
