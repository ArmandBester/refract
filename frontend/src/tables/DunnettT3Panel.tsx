import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { ApiError, computeDunnettT3, type DunnettT3Params } from "../api/client";
import DunnettT3ResultView from "./DunnettT3ResultView";
import SaveAnalysisControl from "./SaveAnalysisControl";

const DEFAULT_PARAMS: DunnettT3Params = {
  alpha: 0.05,
  confidence_level: 0.95,
};

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Dunnett T3 could not be computed.";
}

export default function DunnettT3Panel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [draftAlpha, setDraftAlpha] = useState("0.05");
  const [draftConfidence, setDraftConfidence] = useState("0.95");
  const [applied, setApplied] = useState<DunnettT3Params>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["dunnett-t3", tableId, revision, applied],
    queryFn: () => computeDunnettT3(tableId, applied),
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
          <h2>Dunnett T3 post-hoc comparisons</h2>
          <p className="muted">
            All-pairs mean comparisons with unequal sample sizes and unequal
            variances across Column and Grouped tables using the shared
            replicate-pooling group rules. Reports unpooled Welch standard
            errors, pair-specific Welch-Satterthwaite degrees of freedom,
            studentized maximum modulus p-values, simultaneous confidence intervals,
            assumption checks, and a plain-language summary.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="dunnett-t3-alpha">Alpha</label>
          <input
            id="dunnett-t3-alpha"
            type="number"
            min="0.0001"
            max="0.9999"
            step="any"
            value={draftAlpha}
            onChange={(event) => setDraftAlpha(event.target.value)}
          />
        </div>
        <div>
          <label htmlFor="dunnett-t3-confidence">Confidence level</label>
          <input
            id="dunnett-t3-confidence"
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
      {resultQuery.isLoading && <p>Computing Dunnett T3…</p>}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="dunnett-t3"
            params={resultQuery.data.params}
          />
          <DunnettT3ResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
