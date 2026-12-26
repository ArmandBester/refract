import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  computeContingency,
  type ContingencyParams,
} from "../api/client";
import ContingencyResultView from "./ContingencyResultView";
import SaveAnalysisControl from "./SaveAnalysisControl";

const DEFAULT_PARAMS: ContingencyParams = {
  alpha: 0.05,
  yates_correction: false,
  confidence_level: 0.95,
};

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Contingency table analysis could not be computed.";
}

export default function ContingencyPanel({
  tableId,
  revision,
  rowCount,
  columnCount,
}: {
  tableId: number;
  revision: number;
  rowCount: number;
  columnCount: number;
}) {
  const [draftAlpha, setDraftAlpha] = useState("0.05");
  const [draftYates, setDraftYates] = useState(false);
  const [draftConfidence, setDraftConfidence] = useState("0.95");
  const [applied, setApplied] = useState<ContingencyParams>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);
  const isTwoByTwo = rowCount === 2 && columnCount === 2;

  const resultQuery = useQuery({
    queryKey: ["contingency", tableId, revision, applied],
    queryFn: () => computeContingency(tableId, applied),
  });

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const alpha = Number(draftAlpha);
    if (!Number.isFinite(alpha) || alpha <= 0 || alpha >= 1) {
      setFormError("Alpha must be between 0 and 1 (exclusive).");
      return;
    }
    const confidence = Number(draftConfidence);
    if (!Number.isFinite(confidence) || confidence <= 0 || confidence >= 1) {
      setFormError("Confidence level must be between 0 and 1 (exclusive).");
      return;
    }
    setFormError(null);
    setApplied({
      alpha,
      yates_correction: isTwoByTwo ? draftYates : false,
      confidence_level: confidence,
    });
  };

  return (
    <section className="card descriptive-panel">
      <div className="row">
        <div>
          <h2>Contingency table analysis</h2>
          <p className="muted">
            The first column holds row labels; the other columns hold
            non-negative whole-number counts (blank cells count as zero).
            Reports Pearson chi-square for all table sizes, plus Fisher exact
            two-sided, odds ratio, and relative risk for 2 by 2 tables.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="contingency-alpha">Alpha</label>
          <input
            id="contingency-alpha"
            type="number"
            min="0.0001"
            max="0.9999"
            step="any"
            value={draftAlpha}
            onChange={(event) => setDraftAlpha(event.target.value)}
          />
        </div>
        <div>
          <label htmlFor="contingency-confidence">Confidence level</label>
          <input
            id="contingency-confidence"
            type="number"
            min="0.0001"
            max="0.9999"
            step="any"
            value={draftConfidence}
            onChange={(event) => setDraftConfidence(event.target.value)}
          />
        </div>
        {isTwoByTwo && (
          <div>
            <label htmlFor="contingency-yates">
              <input
                id="contingency-yates"
                type="checkbox"
                checked={draftYates}
                onChange={(event) => setDraftYates(event.target.checked)}
              />{" "}
              Yates correction (2 by 2 only)
            </label>
          </div>
        )}
        {!isTwoByTwo && (
          <p className="muted">
            Yates continuity correction is off because this table is not 2 by
            2.
          </p>
        )}
        <button type="submit">Recalculate</button>
      </form>

      {formError && <p className="error">{formError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {resultQuery.isLoading && <p>Computing contingency table analysis…</p>}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="contingency"
            params={resultQuery.data.params}
          />
          <ContingencyResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
