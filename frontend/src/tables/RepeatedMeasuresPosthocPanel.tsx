import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  computeRepeatedMeasuresPosthoc,
  type Alternative,
  type RepeatedMeasuresPosthocAdjustment,
  type RepeatedMeasuresPosthocParams,
} from "../api/client";
import RepeatedMeasuresPosthocResultView from "./RepeatedMeasuresPosthocResultView";
import SaveAnalysisControl from "./SaveAnalysisControl";

const DEFAULT_PARAMS: RepeatedMeasuresPosthocParams = {
  alternative: "two-sided",
  confidence_level: 0.95,
  alpha: 0.05,
  adjustment: "holm",
};

interface DraftParams {
  alternative: Alternative;
  confidencePercent: string;
  alpha: string;
  adjustment: RepeatedMeasuresPosthocAdjustment;
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Repeated-measures post-hoc tests could not be computed.";
}

export default function RepeatedMeasuresPosthocPanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [draft, setDraft] = useState<DraftParams>({
    alternative: "two-sided",
    confidencePercent: "95",
    alpha: "0.05",
    adjustment: "holm",
  });
  const [applied, setApplied] = useState<RepeatedMeasuresPosthocParams>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["repeated-measures-posthoc", tableId, revision, applied],
    queryFn: () => computeRepeatedMeasuresPosthoc(tableId, applied),
  });

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const confidencePercent = Number(draft.confidencePercent);
    const alpha = Number(draft.alpha);
    if (
      !Number.isFinite(confidencePercent) ||
      confidencePercent <= 0 ||
      confidencePercent >= 100
    ) {
      setFormError("Confidence level must be between 0 and 100 (exclusive).");
      return;
    }
    if (!Number.isFinite(alpha) || alpha <= 0 || alpha >= 1) {
      setFormError("Alpha must be between 0 and 1 (exclusive).");
      return;
    }
    setFormError(null);
    setApplied({
      alternative: draft.alternative,
      confidence_level: confidencePercent / 100,
      alpha,
      adjustment: draft.adjustment,
    });
  };

  return (
    <section className="card descriptive-panel">
      <div className="row">
        <div>
          <h2>Repeated-measures post-hoc tests</h2>
          <p className="muted">
            Runs paired t tests between every pair of conditions, adjusts p-values
            for multiple comparisons, and reports per-comparison confidence intervals.
            Requires a Grouped table with one column per condition.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="rm-posthoc-alternative">Alternative</label>
          <select
            id="rm-posthoc-alternative"
            value={draft.alternative}
            onChange={(event) =>
              setDraft({ ...draft, alternative: event.target.value as Alternative })
            }
          >
            <option value="two-sided">Two-sided</option>
            <option value="greater">Greater (A &gt; B)</option>
            <option value="less">Less (A &lt; B)</option>
          </select>
        </div>
        <div>
          <label htmlFor="rm-posthoc-adjustment">Adjustment</label>
          <select
            id="rm-posthoc-adjustment"
            value={draft.adjustment}
            onChange={(event) =>
              setDraft({
                ...draft,
                adjustment: event.target.value as RepeatedMeasuresPosthocAdjustment,
              })
            }
          >
            <option value="holm">Holm (FWER)</option>
            <option value="bonferroni">Bonferroni (FWER)</option>
            <option value="benjamini_hochberg">Benjamini-Hochberg (FDR)</option>
            <option value="benjamini_krieger_yekutieli">
              Benjamini-Krieger-Yekutieli (adaptive FDR)
            </option>
          </select>
        </div>
        <div>
          <label htmlFor="rm-posthoc-confidence">Confidence level (%)</label>
          <input
            id="rm-posthoc-confidence"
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
          <label htmlFor="rm-posthoc-alpha">Alpha</label>
          <input
            id="rm-posthoc-alpha"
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
      {resultQuery.isLoading && <p>Computing repeated-measures post-hoc tests…</p>}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="repeated-measures-posthoc"
            params={resultQuery.data.params}
          />
          <RepeatedMeasuresPosthocResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
