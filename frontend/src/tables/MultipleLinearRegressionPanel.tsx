import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  computeMultipleLinearRegression,
  type MultipleLinearRegressionParams,
} from "../api/client";
import MultipleLinearRegressionResultView from "./MultipleLinearRegressionResultView";
import SaveAnalysisControl from "./SaveAnalysisControl";

const DEFAULT_PARAMS: MultipleLinearRegressionParams = {
  confidence_level: 0.95,
  alpha: 0.05,
};

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Multiple linear regression could not be computed.";
}

export default function MultipleLinearRegressionPanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [draft, setDraft] = useState<{
    confidencePercent: string;
    alpha: string;
    refitOmittedIndices: string;
  }>({
    confidencePercent: "95",
    alpha: "0.05",
    refitOmittedIndices: "",
  });
  const [applied, setApplied] =
    useState<MultipleLinearRegressionParams>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["multiple-linear-regression", tableId, revision, applied],
    queryFn: () => computeMultipleLinearRegression(tableId, applied),
  });

  const flaggedPointIndices = Array.from(
    new Set(
      (resultQuery.data?.y_results ?? []).flatMap((result) =>
        result.residual_points.map((point, index) =>
          point.standardized_residual_flagged ||
          point.cooks_distance_flagged ||
          point.leverage_flagged
            ? index + 1
            : null,
        ),
      ),
    ),
  )
    .filter((value): value is number => value !== null)
    .sort((a, b) => a - b);
  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const confidencePercent = Number(draft.confidencePercent);
    if (
      !Number.isFinite(confidencePercent) ||
      confidencePercent <= 0 ||
      confidencePercent >= 100
    ) {
      setFormError("Confidence level must be between 0 and 100 (exclusive).");
      return;
    }
    const alpha = Number(draft.alpha);
    if (!Number.isFinite(alpha) || alpha <= 0 || alpha >= 1) {
      setFormError("Alpha must be between 0 and 1 (exclusive).");
      return;
    }
    const refitOmittedIndices = draft.refitOmittedIndices
      .split(",")
      .map((value) => Number(value.trim()))
      .filter((value) => Number.isFinite(value));
    if (refitOmittedIndices.some((value) => !Number.isInteger(value) || value < 1)) {
      setFormError("Omitted point indices must be positive whole numbers.");
      return;
    }
    setFormError(null);
    setApplied({
      confidence_level: confidencePercent / 100,
      alpha,
      ...(refitOmittedIndices.length > 0
        ? { refit_omitted_indices: refitOmittedIndices }
        : {}),
    });
  };

  return (
    <section className="card descriptive-panel">
      <div className="row">
        <div>
          <h2>Multiple linear regression</h2>
          <p className="muted">
            Uses every X column as a predictor and fits each Y column separately.
            Rows with missing or non-numeric predictors or Y are excluded listwise
            for each Y column. Results update after each save.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="mlr-confidence">Confidence level (%)</label>
          <input
            id="mlr-confidence"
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
          <label htmlFor="mlr-alpha">Alpha</label>
          <input
            id="mlr-alpha"
            type="number"
            min="0.001"
            max="0.999"
            step="any"
            value={draft.alpha}
            onChange={(event) => setDraft({ ...draft, alpha: event.target.value })}
          />
        </div>
        <div>
          <label htmlFor="mlr-refit-omitted">Points to omit (comma-separated indices, optional)</label>
          <input
            id="mlr-refit-omitted"
            type="text"
            placeholder="e.g. 3, 7"
            value={draft.refitOmittedIndices}
            onChange={(event) =>
              setDraft({ ...draft, refitOmittedIndices: event.target.value })
            }
          />
          <button
            type="button"
            disabled={flaggedPointIndices.length === 0}
            onClick={() =>
              setDraft({
                ...draft,
                refitOmittedIndices: flaggedPointIndices.join(", "),
              })
            }
          >
            Use flagged points
          </button>
        </div>
        <button type="submit">Recalculate</button>
      </form>

      {formError && <p className="error">{formError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {resultQuery.isLoading && <p>Computing multiple linear regression…</p>}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="multiple-linear-regression"
            params={resultQuery.data.params}
          />
          <MultipleLinearRegressionResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
