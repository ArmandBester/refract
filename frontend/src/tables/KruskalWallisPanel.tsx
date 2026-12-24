import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  computeKruskalWallis,
  type KruskalWallisParams,
} from "../api/client";
import KruskalWallisResultView from "./KruskalWallisResultView";
import SaveAnalysisControl from "./SaveAnalysisControl";

const DEFAULT_PARAMS: KruskalWallisParams = {
  alpha: 0.05,
};

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Kruskal-Wallis could not be computed.";
}

export default function KruskalWallisPanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [draftAlpha, setDraftAlpha] = useState("0.05");
  const [applied, setApplied] = useState<KruskalWallisParams>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["kruskal-wallis", tableId, revision, applied],
    queryFn: () => computeKruskalWallis(tableId, applied),
  });

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const alpha = Number(draftAlpha);
    if (!Number.isFinite(alpha) || alpha <= 0 || alpha >= 1) {
      setFormError("Alpha must be between 0 and 1 (exclusive).");
      return;
    }
    setFormError(null);
    setApplied({ alpha });
  };

  return (
    <section className="card descriptive-panel">
      <div className="row">
        <div>
          <h2>Kruskal-Wallis test</h2>
          <p className="muted">
            Rank-based omnibus comparison across Column and Grouped tables using
            the shared replicate-pooling group rules. Reports the tie-corrected
            Kruskal-Wallis statistic, rank epsilon squared, group summaries,
            assumption checks, and a plain-language summary. All-pairs follow-up
            comparisons are in the Dunn post-hoc panel below.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="kruskal-wallis-alpha">Alpha</label>
          <input
            id="kruskal-wallis-alpha"
            type="number"
            min="0.0001"
            max="0.9999"
            step="any"
            value={draftAlpha}
            onChange={(event) => setDraftAlpha(event.target.value)}
          />
        </div>
        <button type="submit">Recalculate</button>
      </form>

      {formError && <p className="error">{formError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {resultQuery.isLoading && <p>Computing Kruskal-Wallis…</p>}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="kruskal-wallis"
            params={resultQuery.data.params}
          />
          <KruskalWallisResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
