import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { ApiError, computeTamhaneT2, type TamhaneT2Params } from "../api/client";
import SaveAnalysisControl from "./SaveAnalysisControl";
import TamhaneT2ResultView from "./TamhaneT2ResultView";

const DEFAULT_PARAMS: TamhaneT2Params = {
  alpha: 0.05,
  confidence_level: 0.95,
};

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Tamhane T2 could not be computed.";
}

export default function TamhaneT2Panel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [draftAlpha, setDraftAlpha] = useState("0.05");
  const [draftConfidence, setDraftConfidence] = useState("0.95");
  const [applied, setApplied] = useState<TamhaneT2Params>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["tamhane-t2", tableId, revision, applied],
    queryFn: () => computeTamhaneT2(tableId, applied),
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
          <h2>Tamhane T2 post-hoc comparisons</h2>
          <p className="muted">
            All-pairs mean comparisons with unequal sample sizes and unequal
            variances across Column and Grouped tables using the shared
            replicate-pooling group rules. Reports unpooled Welch standard
            errors, pair-specific Welch-Satterthwaite degrees of freedom,
            Dunn-Sidak adjusted p-values, pairwise confidence intervals,
            assumption checks, and a plain-language summary.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="tamhane-t2-alpha">Alpha</label>
          <input
            id="tamhane-t2-alpha"
            type="number"
            min="0.0001"
            max="0.9999"
            step="any"
            value={draftAlpha}
            onChange={(event) => setDraftAlpha(event.target.value)}
          />
        </div>
        <div>
          <label htmlFor="tamhane-t2-confidence">Confidence level</label>
          <input
            id="tamhane-t2-confidence"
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
      {resultQuery.isLoading && <p>Computing Tamhane T2…</p>}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="tamhane-t2"
            params={resultQuery.data.params}
          />
          <TamhaneT2ResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
