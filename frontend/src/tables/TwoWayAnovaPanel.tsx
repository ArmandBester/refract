import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  computeTwoWayAnova,
  type TwoWayAnovaParams,
} from "../api/client";
import SaveAnalysisControl from "./SaveAnalysisControl";
import TwoWayAnovaResultView from "./TwoWayAnovaResultView";

const DEFAULT_PARAMS: TwoWayAnovaParams = {
  alpha: 0.05,
};

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Two-way ANOVA could not be computed.";
}

export default function TwoWayAnovaPanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [draftAlpha, setDraftAlpha] = useState("0.05");
  const [applied, setApplied] = useState<TwoWayAnovaParams>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["two-way-anova", tableId, revision, applied],
    queryFn: () => computeTwoWayAnova(tableId, applied),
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
          <h2>Two-way ANOVA</h2>
          <p className="muted">
            Ordinary two-way ANOVA for Grouped tables. Group headers are Factor A
            levels and matching subcolumn titles are Factor B levels. Rows are
            replicates.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="two-way-anova-alpha">Alpha</label>
          <input
            id="two-way-anova-alpha"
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
      {resultQuery.isLoading && <p>Computing two-way ANOVA…</p>}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="two-way-anova"
            params={resultQuery.data.params}
          />
          <TwoWayAnovaResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
