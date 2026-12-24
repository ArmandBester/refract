import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { ApiError, computeGamesHowell, type GamesHowellParams } from "../api/client";
import GamesHowellResultView from "./GamesHowellResultView";
import SaveAnalysisControl from "./SaveAnalysisControl";

const DEFAULT_PARAMS: GamesHowellParams = {
  alpha: 0.05,
  confidence_level: 0.95,
};

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Games-Howell could not be computed.";
}

export default function GamesHowellPanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [draftAlpha, setDraftAlpha] = useState("0.05");
  const [draftConfidence, setDraftConfidence] = useState("0.95");
  const [applied, setApplied] = useState<GamesHowellParams>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["games-howell", tableId, revision, applied],
    queryFn: () => computeGamesHowell(tableId, applied),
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
          <h2>Games-Howell post-hoc comparisons</h2>
          <p className="muted">
            All-pairs mean comparisons with unequal sample sizes and unequal
            variances across Column and Grouped tables using the shared
            replicate-pooling group rules. Reports unpooled Welch standard
            errors, pair-specific Welch-Satterthwaite degrees of freedom,
            studentized range p-values, simultaneous confidence intervals,
            assumption checks, and a plain-language summary.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="games-howell-alpha">Alpha</label>
          <input
            id="games-howell-alpha"
            type="number"
            min="0.0001"
            max="0.9999"
            step="any"
            value={draftAlpha}
            onChange={(event) => setDraftAlpha(event.target.value)}
          />
        </div>
        <div>
          <label htmlFor="games-howell-confidence">Confidence level</label>
          <input
            id="games-howell-confidence"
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
      {resultQuery.isLoading && <p>Computing Games-Howell…</p>}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="games-howell"
            params={resultQuery.data.params}
          />
          <GamesHowellResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
