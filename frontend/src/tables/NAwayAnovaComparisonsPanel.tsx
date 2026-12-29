import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  computeNWayAnovaComparisons,
  type ColumnSpec,
  type NWayAnovaComparisonRequest,
  type NWayAnovaComparisonsParams,
} from "../api/client";
import NAwayAnovaComparisonsResultView from "./NAwayAnovaComparisonsResultView";
import SaveAnalysisControl from "./SaveAnalysisControl";

function columnTitle(columns: ColumnSpec[], index: number): string {
  const title = columns[index]?.title.trim();
  return title || `Column ${index + 1}`;
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "N-way ANOVA comparisons could not be computed.";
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

export default function NAwayAnovaComparisonsPanel({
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
  const [simpleSelections, setSimpleSelections] = useState<Record<number, number[]>>({});
  const [draftConfidence, setDraftConfidence] = useState("0.95");
  const [applied, setApplied] = useState<NWayAnovaComparisonsParams | null>(null);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["n-way-anova-comparisons", tableId, revision, applied],
    queryFn: () => computeNWayAnovaComparisons(tableId, applied!),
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
    setSimpleSelections((current) => {
      const cleaned: Record<number, number[]> = {};
      for (const [key, byColumns] of Object.entries(current)) {
        const compareColumn = Number(key);
        if (!next.includes(compareColumn)) continue;
        const kept = byColumns
          .filter((columnIndex) => next.includes(columnIndex) && columnIndex !== compareColumn)
          .sort((left, right) => left - right);
        if (kept.length > 0) cleaned[compareColumn] = kept;
      }
      return cleaned;
    });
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

  const toggleSimpleBy = (compareColumn: number, byColumn: number) => {
    setSimpleSelections((current) => {
      const existing = current[compareColumn] ?? [];
      const next = existing.includes(byColumn)
        ? existing.filter((columnIndex) => columnIndex !== byColumn)
        : [...existing, byColumn].sort((left, right) => left - right);
      const copy = { ...current };
      if (next.length === 0) delete copy[compareColumn];
      else copy[compareColumn] = next;
      return copy;
    });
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
    const requests: NWayAnovaComparisonRequest[] = options
      .filter((option) => selectedMarginKeys.includes(marginKeyForOption(option, factorIndices)))
      .map((option) => ({ margin: option, by: [] }));
    for (let position = 0; position < factorIndices.length; position += 1) {
      const compareColumn = factorIndices[position];
      const byColumns = simpleSelections[compareColumn] ?? [];
      const byPositions = byColumns
        .map((columnIndex) => factorIndices.indexOf(columnIndex))
        .filter((byPosition) => byPosition >= 0)
        .sort((left, right) => left - right);
      if (byPositions.length > 0) {
        requests.push({ margin: [position], by: byPositions });
      }
    }
    if (requests.length === 0) {
      setFormError("Choose at least one pairwise comparison or simple effect.");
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
      requests,
      confidence_level: confidenceLevel,
      weights: "proportional",
      adjustment: "holm",
    });
  };

  const responseColumn = responseIndex === "" ? null : Number(responseIndex);
  const options = factorIndices.length >= 2 ? marginOptions(factorIndices.length) : [];

  return (
    <section className="card descriptive-panel">
      <div className="row">
        <div>
          <h2>N-way ANOVA comparisons</h2>
          <p className="muted">
            Pairwise and simple-effect comparisons after N-way ANOVA on a Multiple
            variables table. Choose one response column, two to five factor columns,
            pairwise margins, and simple effects. Holm adjusted p-values are computed
            within each by group; confidence intervals are plain. Rows with a missing
            or non-numeric response, or a missing factor value, are excluded. Results
            update after each save.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="n-way-anova-comparisons-response">Response column</label>
          <select
            id="n-way-anova-comparisons-response"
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
          <label htmlFor="n-way-anova-comparisons-confidence">Confidence level</label>
          <input
            id="n-way-anova-comparisons-confidence"
            type="number"
            min="0.0001"
            max="0.9999"
            step="any"
            value={draftConfidence}
            onChange={(event) => setDraftConfidence(event.target.value)}
          />
        </div>
        <div>
          <span className="muted">Weights: proportional (fixed); adjustment: Holm (fixed)</span>
        </div>
        <button type="submit">
          {applied === null ? "Run comparisons" : "Recalculate"}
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
            Comparison requests use this factor order. Use the buttons to reorder factors.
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
          <legend>Pairwise comparisons</legend>
          <p className="muted">
            Choose each margin to compare all of its level combinations. Each margin
            lists factor positions in the factor order shown.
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

      {factorIndices.length >= 2 && (
        <fieldset className="logistic-columns">
          <legend>Simple effects</legend>
          <p className="muted">
            For each compared factor, choose one or more by factors. Each selected pair
            adds pairwise comparisons of the compared factor levels within each by
            group.
          </p>
          {factorIndices.map((compareColumn, comparePosition) => (
            <div key={compareColumn} className="row">
              <span>Compare {columnTitle(columns, compareColumn)} within:</span>
              {factorIndices.map((byColumn, byPosition) =>
                byPosition === comparePosition ? null : (
                  <label key={byColumn} className="checkbox-row">
                    <input
                      type="checkbox"
                      checked={(simpleSelections[compareColumn] ?? []).includes(byColumn)}
                      onChange={() => toggleSimpleBy(compareColumn, byColumn)}
                    />
                    {columnTitle(columns, byColumn)}
                  </label>
                ),
              )}
            </div>
          ))}
        </fieldset>
      )}

      {formError && <p className="error">{formError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {applied !== null && resultQuery.isLoading && <p>Computing comparisons…</p>}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="n-way-anova-comparisons"
            params={resultQuery.data.params}
          />
          <NAwayAnovaComparisonsResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
