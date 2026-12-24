import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  computeOneWayAnova,
  type OneWayAnovaParams,
  type OneWayAnovaTest,
} from "../api/client";
import OneWayAnovaResultView from "./OneWayAnovaResultView";
import SaveAnalysisControl from "./SaveAnalysisControl";

const DEFAULT_PARAMS: OneWayAnovaParams = {
  test: "ordinary",
  alpha: 0.05,
};

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "One-way ANOVA could not be computed.";
}

export default function OneWayAnovaPanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [draftTest, setDraftTest] = useState<OneWayAnovaTest>("ordinary");
  const [draftAlpha, setDraftAlpha] = useState("0.05");
  const [applied, setApplied] = useState<OneWayAnovaParams>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["one-way-anova", tableId, revision, applied],
    queryFn: () => computeOneWayAnova(tableId, applied),
  });

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const alpha = Number(draftAlpha);
    if (!Number.isFinite(alpha) || alpha <= 0 || alpha >= 1) {
      setFormError("Alpha must be between 0 and 1 (exclusive).");
      return;
    }
    setFormError(null);
    setApplied({ test: draftTest, alpha });
  };

  return (
    <section className="card descriptive-panel">
      <div className="row">
        <div>
          <h2>One-way ANOVA</h2>
          <p className="muted">
            Compares group means across Column and Grouped tables using the shared
            replicate-pooling group rules. Reports ordinary, Welch, or
            Brown-Forsythe ANOVA, effect sizes, Bartlett&apos;s homogeneity test,
            assumption checks, and a plain-language summary.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="one-way-anova-test">Test</label>
          <select
            id="one-way-anova-test"
            value={draftTest}
            onChange={(event) =>
              setDraftTest(event.target.value as OneWayAnovaTest)
            }
          >
            <option value="ordinary">Ordinary one-way ANOVA</option>
            <option value="welch">Welch one-way ANOVA</option>
            <option value="brown_forsythe">Brown-Forsythe one-way ANOVA</option>
          </select>
        </div>
        <div>
          <label htmlFor="one-way-anova-alpha">Alpha</label>
          <input
            id="one-way-anova-alpha"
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
      {resultQuery.isLoading && <p>Computing one-way ANOVA…</p>}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="one-way-anova"
            params={resultQuery.data.params}
          />
          <OneWayAnovaResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
