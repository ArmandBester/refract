import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { ApiError, computePca, type ColumnSpec, type PcaParams } from "../api/client";
import PcaResultView from "./PcaResultView";
import SaveAnalysisControl from "./SaveAnalysisControl";

function columnTitle(columns: ColumnSpec[], index: number): string {
  const title = columns[index]?.title.trim();
  return title || `Column ${index + 1}`;
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "PCA could not be computed.";
}

export default function PcaPanel({
  tableId,
  revision,
  columns,
}: {
  tableId: number;
  revision: number;
  columns: ColumnSpec[];
}) {
  const [selectedIndices, setSelectedIndices] = useState<number[]>(() =>
    columns.map((_column, index) => index),
  );
  const [components, setComponents] = useState("2");
  const [parallelAnalysis, setParallelAnalysis] = useState(true);
  const [parallelReplicates, setParallelReplicates] = useState("1000");
  const [parallelPercentile, setParallelPercentile] = useState("95");
  const [seed, setSeed] = useState("0");
  const [applied, setApplied] = useState<PcaParams | null>(null);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["pca", tableId, revision, applied],
    queryFn: () => computePca(tableId, applied!),
    enabled: applied !== null,
  });

  const toggleColumn = (index: number) => {
    setSelectedIndices((current) =>
      current.includes(index)
        ? current.filter((value) => value !== index)
        : [...current, index].sort((a, b) => a - b),
    );
  };

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    if (selectedIndices.length < 2) {
      setFormError("Choose at least two columns.");
      return;
    }
    const componentCount = Number(components);
    if (
      !Number.isInteger(componentCount) ||
      componentCount < 1 ||
      componentCount > selectedIndices.length
    ) {
      setFormError(
        "Components must be a whole number from 1 to the number of selected columns.",
      );
      return;
    }
    const replicates = Number(parallelReplicates);
    if (!Number.isInteger(replicates) || replicates < 1 || replicates > 10000) {
      setFormError("Parallel replicates must be a whole number from 1 to 10000.");
      return;
    }
    const percentile = Number(parallelPercentile);
    if (!Number.isFinite(percentile) || percentile <= 50 || percentile >= 100) {
      setFormError("Parallel percentile must be between 50 and 100 (exclusive).");
      return;
    }
    const seedValue = Number(seed);
    if (
      !Number.isInteger(seedValue) ||
      seedValue < 0 ||
      seedValue > 4294967295
    ) {
      setFormError("Random seed must be a whole number from 0 to 4294967295.");
      return;
    }
    setFormError(null);
    setApplied({
      column_indices: selectedIndices,
      components: componentCount,
      parallel_analysis: parallelAnalysis,
      parallel_replicates: replicates,
      parallel_percentile: percentile,
      seed: seedValue,
    });
  };

  return (
    <section className="card descriptive-panel">
      <div className="row">
        <div>
          <h2>Principal component analysis</h2>
          <p className="muted">
            Choose two or more numeric value columns. Rows with a blank or non-numeric
            selected value are excluded listwise. Columns are centered and scaled by
            their sample standard deviation (correlation PCA). Kaiser and
            parallel-analysis retention are reported side by side. Results update after
            each save.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="pca-components">Components to report</label>
          <input
            id="pca-components"
            type="number"
            min="1"
            step="1"
            value={components}
            onChange={(event) => setComponents(event.target.value)}
          />
        </div>
        <div>
          <label htmlFor="pca-replicates">Parallel replicates</label>
          <input
            id="pca-replicates"
            type="number"
            min="1"
            max="10000"
            step="1"
            value={parallelReplicates}
            onChange={(event) => setParallelReplicates(event.target.value)}
          />
        </div>
        <div>
          <label htmlFor="pca-percentile">Parallel percentile</label>
          <input
            id="pca-percentile"
            type="number"
            min="50.01"
            max="99.99"
            step="any"
            value={parallelPercentile}
            onChange={(event) => setParallelPercentile(event.target.value)}
          />
        </div>
        <div>
          <label htmlFor="pca-seed">Random seed</label>
          <input
            id="pca-seed"
            type="number"
            min="0"
            max="4294967295"
            step="1"
            value={seed}
            onChange={(event) => setSeed(event.target.value)}
          />
        </div>
        <button type="submit">{applied === null ? "Run PCA" : "Recalculate"}</button>
      </form>

      <label className="checkbox-row">
        <input
          type="checkbox"
          checked={parallelAnalysis}
          onChange={(event) => setParallelAnalysis(event.target.checked)}
        />
        Run parallel analysis
      </label>

      <fieldset className="logistic-columns">
        <legend>Variables</legend>
        {columns.map((_column, index) => (
          <label key={index} className="checkbox-row">
            <input
              type="checkbox"
              checked={selectedIndices.includes(index)}
              onChange={() => toggleColumn(index)}
            />
            {columnTitle(columns, index)}
          </label>
        ))}
        {columns.length === 0 && <p className="muted">Add columns to the table first.</p>}
      </fieldset>

      {formError && <p className="error">{formError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {applied !== null && resultQuery.isLoading && <p>Computing PCA…</p>}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="pca"
            params={resultQuery.data.params}
          />
          <PcaResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
