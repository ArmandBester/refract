import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  computeRepeatedMeasuresTwoWayAnova,
  type RepeatedMeasuresTwoWayAnovaParams,
} from "../api/client";
import RepeatedMeasuresTwoWayAnovaResultView from "./RepeatedMeasuresTwoWayAnovaResultView";
import SaveAnalysisControl from "./SaveAnalysisControl";

const DEFAULT_PARAMS: RepeatedMeasuresTwoWayAnovaParams = {
  alpha: 0.05,
};

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Repeated-measures two-way ANOVA could not be computed.";
}

export default function RepeatedMeasuresTwoWayAnovaPanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [draftAlpha, setDraftAlpha] = useState("0.05");
  const [applied, setApplied] = useState<RepeatedMeasuresTwoWayAnovaParams>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["repeated-measures-two-way-anova", tableId, revision, applied],
    queryFn: () => computeRepeatedMeasuresTwoWayAnova(tableId, applied),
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
          <h2>Repeated-measures two-way ANOVA</h2>
          <p className="muted">
            Mixed-design two-way ANOVA for Grouped tables. Group headers are
            between-subjects Factor A levels. Matching subcolumn titles are
            within-subjects Factor B levels. Rows within each Factor A group are
            subjects. Reports F, partial eta squared, sphericity diagnostics with
            Greenhouse-Geisser and Huynh-Feldt corrections, cell summaries,
            assumption checks, and a plain-language summary.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="repeated-measures-two-way-anova-alpha">Alpha</label>
          <input
            id="repeated-measures-two-way-anova-alpha"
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
      {resultQuery.isLoading && <p>Computing repeated-measures two-way ANOVA…</p>}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="repeated-measures-two-way-anova"
            params={resultQuery.data.params}
          />
          <RepeatedMeasuresTwoWayAnovaResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
