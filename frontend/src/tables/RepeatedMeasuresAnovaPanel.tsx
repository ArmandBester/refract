import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  computeRepeatedMeasuresAnova,
  type RepeatedMeasuresAnovaParams,
} from "../api/client";
import RepeatedMeasuresAnovaResultView from "./RepeatedMeasuresAnovaResultView";
import SaveAnalysisControl from "./SaveAnalysisControl";

const DEFAULT_PARAMS: RepeatedMeasuresAnovaParams = {
  alpha: 0.05,
};

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Repeated-measures ANOVA could not be computed.";
}

export default function RepeatedMeasuresAnovaPanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [draftAlpha, setDraftAlpha] = useState("0.05");
  const [applied, setApplied] = useState<RepeatedMeasuresAnovaParams>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["repeated-measures-anova", tableId, revision, applied],
    queryFn: () => computeRepeatedMeasuresAnova(tableId, applied),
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
          <h2>Repeated-measures ANOVA</h2>
          <p className="muted">
            One-way repeated-measures ANOVA for Grouped tables with one column per
            condition and one row per subject. Reports F, partial eta squared,
            Mauchly&apos;s test, Greenhouse-Geisser and Huynh-Feldt corrections,
            condition summaries, assumption checks, and a plain-language summary.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="repeated-measures-anova-alpha">Alpha</label>
          <input
            id="repeated-measures-anova-alpha"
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
      {resultQuery.isLoading && <p>Computing repeated-measures ANOVA…</p>}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="repeated-measures-anova"
            params={resultQuery.data.params}
          />
          <RepeatedMeasuresAnovaResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
