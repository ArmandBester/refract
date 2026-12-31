import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  computeSimpleLinearRegression,
  type SimpleLinearRegressionParams,
} from "../api/client";
import SaveAnalysisControl from "./SaveAnalysisControl";
import SimpleLinearRegressionResultView from "./SimpleLinearRegressionResultView";

const DEFAULT_PARAMS: SimpleLinearRegressionParams = {
  confidence_level: 0.95,
  alpha: 0.05,
};

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Simple linear regression could not be computed.";
}

export default function SimpleLinearRegressionPanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [draft, setDraft] = useState<{
    confidencePercent: string;
    alpha: string;
    predictX: string;
    refitOmittingFlagged: boolean;
    refitMaxRounds: string;
  }>({
    confidencePercent: "95",
    alpha: "0.05",
    predictX: "",
    refitOmittingFlagged: false,
    refitMaxRounds: "5",
  });
  const [applied, setApplied] = useState<SimpleLinearRegressionParams>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["simple-linear-regression", tableId, revision, applied],
    queryFn: () => computeSimpleLinearRegression(tableId, applied),
  });

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const confidencePercent = Number(draft.confidencePercent);
    if (!Number.isFinite(confidencePercent) || confidencePercent <= 0 || confidencePercent >= 100) {
      setFormError("Confidence level must be between 0 and 100 (exclusive).");
      return;
    }
    const alpha = Number(draft.alpha);
    if (!Number.isFinite(alpha) || alpha <= 0 || alpha >= 1) {
      setFormError("Alpha must be between 0 and 1 (exclusive).");
      return;
    }
    let predictX: number | undefined;
    if (draft.predictX.trim() !== "") {
      predictX = Number(draft.predictX);
      if (!Number.isFinite(predictX)) {
        setFormError("X for prediction must be a finite number.");
        return;
      }
    }
    const refitMaxRounds = Number(draft.refitMaxRounds);
    if (
      !Number.isFinite(refitMaxRounds) ||
      refitMaxRounds < 1 ||
      refitMaxRounds > 10
    ) {
      setFormError("Refit max rounds must be between 1 and 10.");
      return;
    }
    setFormError(null);
    setApplied({
      confidence_level: confidencePercent / 100,
      alpha,
      ...(predictX !== undefined ? { predict_x: predictX } : {}),
      refit_omitting_flagged: draft.refitOmittingFlagged,
      refit_max_rounds: refitMaxRounds,
    });
  };

  return (
    <section className="card descriptive-panel">
      <div className="row">
        <div>
          <h2>Simple linear regression and correlation</h2>
          <p className="muted">
            Computed on the server from the saved XY table; results update after each save.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="slr-confidence">Confidence level (%)</label>
          <input
            id="slr-confidence"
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
          <label htmlFor="slr-alpha">Alpha</label>
          <input
            id="slr-alpha"
            type="number"
            min="0.001"
            max="0.999"
            step="any"
            value={draft.alpha}
            onChange={(event) => setDraft({ ...draft, alpha: event.target.value })}
          />
        </div>
        <div>
          <label htmlFor="slr-predict-x">Predict Y at X (optional)</label>
          <input
            id="slr-predict-x"
            type="number"
            step="any"
            placeholder="e.g. 6.5"
            value={draft.predictX}
            onChange={(event) =>
              setDraft({ ...draft, predictX: event.target.value })
            }
          />
        </div>
        <div>
          <label htmlFor="slr-refit-omitted">Refit omitting flagged points</label>
          <input
            id="slr-refit-omitted"
            type="checkbox"
            checked={draft.refitOmittingFlagged}
            onChange={(event) =>
              setDraft({ ...draft, refitOmittingFlagged: event.target.checked })
            }
          />
        </div>
        <div>
          <label htmlFor="slr-refit-rounds">Refit max rounds</label>
          <input
            id="slr-refit-rounds"
            type="number"
            min="1"
            max="10"
            step="1"
            value={draft.refitMaxRounds}
            onChange={(event) =>
              setDraft({ ...draft, refitMaxRounds: event.target.value })
            }
          />
        </div>
        <button type="submit">Recalculate</button>
      </form>

      {formError && <p className="error">{formError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {resultQuery.isLoading && <p>Computing simple linear regression…</p>}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="simple-linear-regression"
            params={resultQuery.data.params}
          />
          <SimpleLinearRegressionResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
