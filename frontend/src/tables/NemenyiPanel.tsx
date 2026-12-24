import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  computeNemenyi,
  type NemenyiParams,
} from "../api/client";
import NemenyiResultView from "./NemenyiResultView";
import SaveAnalysisControl from "./SaveAnalysisControl";

const DEFAULT_PARAMS: NemenyiParams = {
  alpha: 0.05,
  confidence_level: 0.95,
};

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Nemenyi comparisons could not be computed.";
}

export default function NemenyiPanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [draftAlpha, setDraftAlpha] = useState("0.05");
  const [draftConfidence, setDraftConfidence] = useState("95");
  const [applied, setApplied] = useState<NemenyiParams>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["nemenyi", tableId, revision, applied],
    queryFn: () => computeNemenyi(tableId, applied),
  });

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const alpha = Number(draftAlpha);
    if (!Number.isFinite(alpha) || alpha <= 0 || alpha >= 1) {
      setFormError("Alpha must be between 0 and 1 (exclusive).");
      return;
    }
    const confidencePercent = Number(draftConfidence);
    if (
      !Number.isFinite(confidencePercent) ||
      confidencePercent <= 0 ||
      confidencePercent >= 100
    ) {
      setFormError("Confidence level must be between 0 and 100 (exclusive).");
      return;
    }
    setFormError(null);
    setApplied({ alpha, confidence_level: confidencePercent / 100 });
  };

  return (
    <section className="card descriptive-panel">
      <div className="row">
        <div>
          <h2>Nemenyi post-hoc comparisons</h2>
          <p className="muted">
            All-pairs comparisons after Friedman's test using within-block ranks
            and the studentized range distribution. Reports q statistics, p-values,
            mean-rank differences, assumption checks, and a plain-language summary.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="nemenyi-alpha">Alpha</label>
          <input
            id="nemenyi-alpha"
            type="number"
            min="0.0001"
            max="0.9999"
            step="any"
            value={draftAlpha}
            onChange={(event) => setDraftAlpha(event.target.value)}
          />
        </div>
        <div>
          <label htmlFor="nemenyi-confidence">Confidence level (%)</label>
          <input
            id="nemenyi-confidence"
            type="number"
            min="0.01"
            max="99.99"
            step="any"
            value={draftConfidence}
            onChange={(event) => setDraftConfidence(event.target.value)}
          />
        </div>
        <button type="submit">Recalculate</button>
      </form>

      {formError && <p className="error">{formError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {resultQuery.isLoading && <p>Computing Nemenyi comparisons…</p>}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="nemenyi"
            params={resultQuery.data.params}
          />
          <NemenyiResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
