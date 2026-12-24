import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { ApiError, computeTrendTest, type TrendTestParams } from "../api/client";
import SaveAnalysisControl from "./SaveAnalysisControl";
import TrendTestResultView from "./TrendTestResultView";

const DEFAULT_PARAMS: TrendTestParams = {
  alpha: 0.05,
  confidence_level: 0.95,
};

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Trend test could not be computed.";
}

export default function TrendTestPanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [draftAlpha, setDraftAlpha] = useState("0.05");
  const [draftConfidence, setDraftConfidence] = useState("0.95");
  const [applied, setApplied] = useState<TrendTestParams>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["trend-test", tableId, revision, applied],
    queryFn: () => computeTrendTest(tableId, applied),
  });

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const alpha = Number(draftAlpha);
    const confidenceLevel = Number(draftConfidence);
    if (!Number.isFinite(alpha) || alpha <= 0 || alpha >= 1) {
      setFormError("Alpha must be between 0 and 1 (exclusive).");
      return;
    }
    if (
      !Number.isFinite(confidenceLevel) ||
      confidenceLevel <= 0 ||
      confidenceLevel >= 1
    ) {
      setFormError("Confidence level must be between 0 and 1 (exclusive).");
      return;
    }
    setFormError(null);
    setApplied({ alpha, confidence_level: confidenceLevel });
  };

  return (
    <section className="card descriptive-panel">
      <div className="row">
        <div>
          <h2>Post-test for trend</h2>
          <p className="muted">
            Tests for a linear trend across ordered groups after an ordinary
            (equal-variance) one-way ANOVA on Column and Grouped tables using the
            shared replicate-pooling group rules. Groups use equally spaced scores
            in resolved order. Reports slope, confidence interval, R squared,
            deviation from linearity, assumption checks, and a plain-language
            summary.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="trend-test-alpha">Alpha</label>
          <input
            id="trend-test-alpha"
            type="number"
            min="0.0001"
            max="0.9999"
            step="any"
            value={draftAlpha}
            onChange={(event) => setDraftAlpha(event.target.value)}
          />
        </div>
        <div>
          <label htmlFor="trend-test-confidence">Confidence level</label>
          <input
            id="trend-test-confidence"
            type="number"
            min="0.0001"
            max="0.9999"
            step="any"
            value={draftConfidence}
            onChange={(event) => setDraftConfidence(event.target.value)}
          />
        </div>
        <button type="submit">Recalculate</button>
      </form>

      {formError && <p className="error">{formError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {resultQuery.isLoading && <p>Computing trend test…</p>}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="trend-test"
            params={resultQuery.data.params}
          />
          <TrendTestResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
