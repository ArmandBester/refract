import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  computeDescriptive,
  type DescriptiveParams,
} from "../api/client";
import DescriptiveResultView from "./DescriptiveResultView";
import SaveAnalysisControl from "./SaveAnalysisControl";

const DEFAULT_PARAMS: DescriptiveParams = {
  confidence_level: 0.95,
  frequency_bins: 10,
  alpha: 0.05,
};

interface DraftParams {
  confidencePercent: string;
  frequencyBins: string;
  alpha: string;
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Descriptive statistics could not be computed.";
}

export default function DescriptivePanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [draft, setDraft] = useState<DraftParams>({
    confidencePercent: "95",
    frequencyBins: "10",
    alpha: "0.05",
  });
  const [applied, setApplied] = useState<DescriptiveParams>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["descriptive", tableId, revision, applied],
    queryFn: () => computeDescriptive(tableId, applied),
  });

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const confidencePercent = Number(draft.confidencePercent);
    const frequencyBins = Number(draft.frequencyBins);
    const alpha = Number(draft.alpha);
    if (!Number.isFinite(confidencePercent) || confidencePercent <= 0 || confidencePercent >= 100) {
      setFormError("Confidence level must be between 0 and 100 (exclusive).");
      return;
    }
    if (!Number.isInteger(frequencyBins) || frequencyBins < 1 || frequencyBins > 200) {
      setFormError("Frequency bins must be an integer from 1 to 200.");
      return;
    }
    if (!Number.isFinite(alpha) || alpha <= 0 || alpha >= 1) {
      setFormError("Alpha must be between 0 and 1 (exclusive).");
      return;
    }
    setFormError(null);
    setApplied({
      confidence_level: confidencePercent / 100,
      frequency_bins: frequencyBins,
      alpha,
    });
  };

  const result = resultQuery.data;

  return (
    <section className="card descriptive-panel">
      <div className="row">
        <div>
          <h2>Descriptive statistics</h2>
          <p className="muted">
            Computed on the server from the saved table. Edit cells above and results update after
            each save.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="descriptive-confidence">Confidence level (%)</label>
          <input
            id="descriptive-confidence"
            type="number"
            min="0.01"
            max="99.99"
            step="any"
            value={draft.confidencePercent}
            onChange={(event) =>
              setDraft({ ...draft, confidencePercent: event.target.value })
            }
          />
        </div>
        <div>
          <label htmlFor="descriptive-bins">Frequency bins</label>
          <input
            id="descriptive-bins"
            type="number"
            min="1"
            max="200"
            step="1"
            value={draft.frequencyBins}
            onChange={(event) => setDraft({ ...draft, frequencyBins: event.target.value })}
          />
        </div>
        <div>
          <label htmlFor="descriptive-alpha">Alpha</label>
          <input
            id="descriptive-alpha"
            type="number"
            min="0.0001"
            max="0.9999"
            step="any"
            value={draft.alpha}
            onChange={(event) => setDraft({ ...draft, alpha: event.target.value })}
          />
        </div>
        <button type="submit">Recalculate</button>
      </form>

      {formError && <p className="error">{formError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {resultQuery.isLoading && <p>Computing descriptive statistics…</p>}

      {result && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="descriptive"
            params={result.params}
          />
          <DescriptiveResultView result={result} />
        </>
      )}
    </section>
  );
}
