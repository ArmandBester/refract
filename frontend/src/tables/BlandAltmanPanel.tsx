import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  computeBlandAltman,
  type BlandAltmanParams,
} from "../api/client";
import BlandAltmanResultView from "./BlandAltmanResultView";
import SaveAnalysisControl from "./SaveAnalysisControl";

const DEFAULT_PARAMS: BlandAltmanParams = {
  confidence_level: 0.95,
  alpha: 0.05,
};

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Bland-Altman analysis could not be computed.";
}

export default function BlandAltmanPanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [confidenceDraft, setConfidenceDraft] = useState("95");
  const [alphaDraft, setAlphaDraft] = useState("0.05");
  const [applied, setApplied] = useState<BlandAltmanParams>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["bland-altman", tableId, revision, applied],
    queryFn: () => computeBlandAltman(tableId, applied),
  });

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const confidencePercent = Number(confidenceDraft);
    if (
      !Number.isFinite(confidencePercent) ||
      confidencePercent <= 0 ||
      confidencePercent >= 100
    ) {
      setFormError("Confidence level must be between 0 and 100 (exclusive).");
      return;
    }
    const alpha = Number(alphaDraft);
    if (!Number.isFinite(alpha) || alpha <= 0 || alpha >= 1) {
      setFormError("Alpha must be between 0 and 1 (exclusive).");
      return;
    }
    setFormError(null);
    setApplied({
      confidence_level: confidencePercent / 100,
      alpha,
    });
  };

  return (
    <section className="card descriptive-panel">
      <div className="row">
        <div>
          <h2>Bland-Altman analysis</h2>
          <p className="muted">
            Compares two paired measurements from an XY table with exactly one X
            and one Y column. The difference is Y - X and each point is plotted
            at the mean of the two measurements. Results update after each save.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="bland-altman-confidence">Confidence level (%)</label>
          <input
            id="bland-altman-confidence"
            type="number"
            min="0.01"
            max="99.99"
            step="any"
            value={confidenceDraft}
            onChange={(event) => setConfidenceDraft(event.target.value)}
          />
        </div>
        <div>
          <label htmlFor="bland-altman-alpha">Alpha</label>
          <input
            id="bland-altman-alpha"
            type="number"
            min="0.001"
            max="0.999"
            step="any"
            value={alphaDraft}
            onChange={(event) => setAlphaDraft(event.target.value)}
          />
        </div>
        <button type="submit">Recalculate</button>
      </form>

      {formError && <p className="error">{formError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {resultQuery.isLoading && <p>Computing Bland-Altman analysis…</p>}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="bland-altman"
            params={resultQuery.data.params}
          />
          <BlandAltmanResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
