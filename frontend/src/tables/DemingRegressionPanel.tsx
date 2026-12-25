import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  computeDemingRegression,
  type DemingRegressionParams,
} from "../api/client";
import DemingRegressionResultView from "./DemingRegressionResultView";
import SaveAnalysisControl from "./SaveAnalysisControl";

const DEFAULT_PARAMS: DemingRegressionParams = {
  confidence_level: 0.95,
  alpha: 0.05,
  error_variance_ratio: 1.0,
};

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Deming regression could not be computed.";
}

export default function DemingRegressionPanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [draft, setDraft] = useState<{
    confidencePercent: string;
    alpha: string;
    errorVarianceRatio: string;
  }>({
    confidencePercent: "95",
    alpha: "0.05",
    errorVarianceRatio: "1",
  });
  const [applied, setApplied] = useState<DemingRegressionParams>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["deming-regression", tableId, revision, applied],
    queryFn: () => computeDemingRegression(tableId, applied),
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
    const errorVarianceRatio = Number(draft.errorVarianceRatio);
    if (!Number.isFinite(errorVarianceRatio) || errorVarianceRatio <= 0) {
      setFormError("Error variance ratio must be greater than 0.");
      return;
    }
    setFormError(null);
    setApplied({
      confidence_level: confidencePercent / 100,
      alpha,
      error_variance_ratio: errorVarianceRatio,
    });
  };

  return (
    <section className="card descriptive-panel">
      <div className="row">
        <div>
          <h2>Deming regression</h2>
          <p className="muted">
            Unweighted Deming regression for XY tables with exactly one X and one Y
            column. The error variance ratio is the Y error variance divided by the X
            error variance. Confidence intervals use the jackknife. Results update after
            each save.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="deming-confidence">Confidence level (%)</label>
          <input
            id="deming-confidence"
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
          <label htmlFor="deming-alpha">Alpha</label>
          <input
            id="deming-alpha"
            type="number"
            min="0.001"
            max="0.999"
            step="any"
            value={draft.alpha}
            onChange={(event) => setDraft({ ...draft, alpha: event.target.value })}
          />
        </div>
        <div>
          <label htmlFor="deming-lambda">Error variance ratio (Y / X)</label>
          <input
            id="deming-lambda"
            type="number"
            min="0.000001"
            step="any"
            value={draft.errorVarianceRatio}
            onChange={(event) =>
              setDraft({ ...draft, errorVarianceRatio: event.target.value })
            }
          />
        </div>
        <button type="submit">Recalculate</button>
      </form>

      {formError && <p className="error">{formError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {resultQuery.isLoading && <p>Computing Deming regression…</p>}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="deming-regression"
            params={resultQuery.data.params}
          />
          <DemingRegressionResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
