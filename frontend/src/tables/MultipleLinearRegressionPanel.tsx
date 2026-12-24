import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  computeMultipleLinearRegression,
  type MultipleLinearRegressionParams,
} from "../api/client";
import MultipleLinearRegressionResultView from "./MultipleLinearRegressionResultView";
import SaveAnalysisControl from "./SaveAnalysisControl";

const DEFAULT_PARAMS: MultipleLinearRegressionParams = {
  confidence_level: 0.95,
  alpha: 0.05,
};

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Multiple linear regression could not be computed.";
}

export default function MultipleLinearRegressionPanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [draft, setDraft] = useState<{
    confidencePercent: string;
    alpha: string;
  }>({
    confidencePercent: "95",
    alpha: "0.05",
  });
  const [applied, setApplied] =
    useState<MultipleLinearRegressionParams>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["multiple-linear-regression", tableId, revision, applied],
    queryFn: () => computeMultipleLinearRegression(tableId, applied),
  });

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const confidencePercent = Number(draft.confidencePercent);
    if (
      !Number.isFinite(confidencePercent) ||
      confidencePercent <= 0 ||
      confidencePercent >= 100
    ) {
      setFormError("Confidence level must be between 0 and 100 (exclusive).");
      return;
    }
    const alpha = Number(draft.alpha);
    if (!Number.isFinite(alpha) || alpha <= 0 || alpha >= 1) {
      setFormError("Alpha must be between 0 and 1 (exclusive).");
      return;
    }
    setFormError(null);
    setApplied({
      confidence_level: confidencePercent / 100,
      alpha,
    });
  };

  return (
    <section className="card descriptive-panel">
      <div className="row">
        <div>
          <h2>Multiple linear regression</h2>
          <p className="muted">
            Uses every X column as a predictor and fits each Y column separately.
            Rows with missing or non-numeric predictors or Y are excluded listwise
            for each Y column. Results update after each save.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="mlr-confidence">Confidence level (%)</label>
          <input
            id="mlr-confidence"
            type="number"
            min="0.01"
            max="99.99"
            step="any"
            value={draft.confidencePercent}
            onChange={(event) =>
              setDraft({ ...draft, confidencePercent: event.target.value })
            }
          />
        </div>
        <div>
          <label htmlFor="mlr-alpha">Alpha</label>
          <input
            id="mlr-alpha"
            type="number"
            min="0.001"
            max="0.999"
            step="any"
            value={draft.alpha}
            onChange={(event) => setDraft({ ...draft, alpha: event.target.value })}
          />
        </div>
        <button type="submit">Recalculate</button>
      </form>

      {formError && <p className="error">{formError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {resultQuery.isLoading && <p>Computing multiple linear regression…</p>}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="multiple-linear-regression"
            params={resultQuery.data.params}
          />
          <MultipleLinearRegressionResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
