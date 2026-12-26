import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { ApiError, computeCox, type CoxParams, type CoxTies } from "../api/client";
import CoxResultView from "./CoxResultView";
import SaveAnalysisControl from "./SaveAnalysisControl";

const DEFAULT_PARAMS: CoxParams = {
  alpha: 0.05,
  confidence_level: 0.95,
  ties: "efron",
};

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Cox regression could not be computed.";
}

function parseUnitInterval(text: string): number | null {
  const value = Number(text);
  return Number.isFinite(value) && value > 0 && value < 1 ? value : null;
}

export default function CoxPanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [draftAlpha, setDraftAlpha] = useState("0.05");
  const [draftConfidence, setDraftConfidence] = useState("0.95");
  const [draftTies, setDraftTies] = useState<CoxTies>("efron");
  const [applied, setApplied] = useState<CoxParams>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["cox", tableId, revision, applied],
    queryFn: () => computeCox(tableId, applied),
  });

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const alpha = parseUnitInterval(draftAlpha);
    if (alpha === null) {
      setFormError("Alpha must be between 0 and 1 (exclusive).");
      return;
    }
    const confidence = parseUnitInterval(draftConfidence);
    if (confidence === null) {
      setFormError("Confidence level must be between 0 and 1 (exclusive).");
      return;
    }
    setFormError(null);
    setApplied({ alpha, confidence_level: confidence, ties: draftTies });
  };

  return (
    <section className="card descriptive-panel">
      <div className="row">
        <div>
          <h2>Cox proportional hazards</h2>
          <p className="muted">
            Fits a Cox model with all group and covariate columns after the event column.
            Categorical predictors use the first-seen level as the reference. Rows with a
            missing covariate value are excluded.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="cox-alpha">Alpha</label>
          <input
            id="cox-alpha"
            type="number"
            min="0.0001"
            max="0.9999"
            step="any"
            value={draftAlpha}
            onChange={(event) => setDraftAlpha(event.target.value)}
          />
        </div>
        <div>
          <label htmlFor="cox-confidence">Confidence level</label>
          <input
            id="cox-confidence"
            type="number"
            min="0.0001"
            max="0.9999"
            step="any"
            value={draftConfidence}
            onChange={(event) => setDraftConfidence(event.target.value)}
          />
        </div>
        <div>
          <label htmlFor="cox-ties">Ties</label>
          <select
            id="cox-ties"
            value={draftTies}
            onChange={(event) => setDraftTies(event.target.value as CoxTies)}
          >
            <option value="efron">Efron</option>
            <option value="breslow">Breslow</option>
          </select>
        </div>
        <button type="submit">Recalculate</button>
      </form>

      {formError && <p className="error">{formError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {resultQuery.isLoading && <p>Computing Cox regression…</p>}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="cox"
            params={resultQuery.data.params}
          />
          <CoxResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
