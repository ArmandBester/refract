import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  computeCompareSlopesIntercepts,
  type CompareSlopesInterceptsParams,
} from "../api/client";
import CompareSlopesInterceptsResultView from "./CompareSlopesInterceptsResultView";
import SaveAnalysisControl from "./SaveAnalysisControl";

const DEFAULT_PARAMS: CompareSlopesInterceptsParams = { alpha: 0.05 };

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "The slope and intercept comparison could not be computed.";
}

export default function CompareSlopesInterceptsPanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [draftAlpha, setDraftAlpha] = useState("0.05");
  const [applied, setApplied] = useState<CompareSlopesInterceptsParams>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["compare-slopes-intercepts", tableId, revision, applied],
    queryFn: () => computeCompareSlopesIntercepts(tableId, applied),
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
          <h2>Compare slopes and intercepts</h2>
          <p className="muted">
            Compare two straight lines on an XY table with exactly one X and two Y
            columns. Extra sum-of-squares F tests compare the slopes first and the
            intercepts second. The intercept test assumes equal slopes. Results update
            after each save.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="compare-lines-alpha">Alpha</label>
          <input
            id="compare-lines-alpha"
            type="number"
            min="0.001"
            max="0.999"
            step="any"
            value={draftAlpha}
            onChange={(event) => setDraftAlpha(event.target.value)}
          />
        </div>
        <button type="submit">Recalculate</button>
      </form>

      {formError && <p className="error">{formError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {resultQuery.isLoading && <p>Computing the comparison…</p>}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="compare-slopes-intercepts"
            params={resultQuery.data.params}
          />
          <CompareSlopesInterceptsResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
