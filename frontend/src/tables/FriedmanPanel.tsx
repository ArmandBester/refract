import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  computeFriedman,
  type FriedmanParams,
} from "../api/client";
import FriedmanResultView from "./FriedmanResultView";
import SaveAnalysisControl from "./SaveAnalysisControl";

const DEFAULT_PARAMS: FriedmanParams = {
  alpha: 0.05,
};

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Friedman test could not be computed.";
}

export default function FriedmanPanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [draftAlpha, setDraftAlpha] = useState("0.05");
  const [applied, setApplied] = useState<FriedmanParams>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["friedman", tableId, revision, applied],
    queryFn: () => computeFriedman(tableId, applied),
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
          <h2>Friedman test</h2>
          <p className="muted">
            Rank-based repeated-measures comparison across Grouped tables, with
            one column per treatment and one row per block. Reports the
            tie-corrected Friedman chi-squared statistic, Kendall&apos;s W,
            block and treatment summaries, assumption checks, and a
            plain-language summary. With two groups it is equivalent to a sign
            test on paired differences.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="friedman-alpha">Alpha</label>
          <input
            id="friedman-alpha"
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
      {resultQuery.isLoading && <p>Computing Friedman…</p>}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="friedman"
            params={resultQuery.data.params}
          />
          <FriedmanResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
