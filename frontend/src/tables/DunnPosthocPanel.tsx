import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  computeDunnPosthoc,
  type DunnPosthocAdjustment,
  type DunnPosthocParams,
} from "../api/client";
import DunnPosthocResultView from "./DunnPosthocResultView";
import SaveAnalysisControl from "./SaveAnalysisControl";

const DEFAULT_PARAMS: DunnPosthocParams = {
  alpha: 0.05,
  confidence_level: 0.95,
  adjustment: "holm",
};

const ADJUSTMENT_CHOICES: { value: DunnPosthocAdjustment; label: string }[] = [
  { value: "holm", label: "Holm" },
  { value: "bonferroni", label: "Bonferroni" },
  { value: "benjamini_hochberg", label: "Benjamini-Hochberg (FDR)" },
  { value: "benjamini_krieger_yekutieli", label: "Benjamini-Krieger-Yekutieli (adaptive FDR)" },
];

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Dunn post-hoc comparisons could not be computed.";
}

export default function DunnPosthocPanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [draftAlpha, setDraftAlpha] = useState("0.05");
  const [draftConfidence, setDraftConfidence] = useState("95");
  const [draftAdjustment, setDraftAdjustment] =
    useState<DunnPosthocAdjustment>("holm");
  const [applied, setApplied] = useState<DunnPosthocParams>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["dunn-posthoc", tableId, revision, applied],
    queryFn: () => computeDunnPosthoc(tableId, applied),
  });

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const alpha = Number(draftAlpha);
    if (!Number.isFinite(alpha) || alpha <= 0 || alpha >= 1) {
      setFormError("Alpha must be between 0 and 1 (exclusive).");
      return;
    }
    const confidencePercent = Number(draftConfidence);
    if (
      !Number.isFinite(confidencePercent) ||
      confidencePercent <= 0 ||
      confidencePercent >= 100
    ) {
      setFormError("Confidence level must be between 0 and 100 (exclusive).");
      return;
    }
    setFormError(null);
    setApplied({
      alpha,
      confidence_level: confidencePercent / 100,
      adjustment: draftAdjustment,
    });
  };

  return (
    <section className="card descriptive-panel">
      <div className="row">
        <div>
          <h2>Dunn post-hoc comparisons</h2>
          <p className="muted">
            All-pairs rank comparisons after Kruskal-Wallis across Column and
            Grouped tables using the shared replicate-pooling group rules.
            Reports pooled average ranks, tie-corrected z statistics, raw and
            adjusted p-values, assumption checks, and a plain-language summary.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="dunn-posthoc-alpha">Alpha</label>
          <input
            id="dunn-posthoc-alpha"
            type="number"
            min="0.0001"
            max="0.9999"
            step="any"
            value={draftAlpha}
            onChange={(event) => setDraftAlpha(event.target.value)}
          />
        </div>
        <div>
          <label htmlFor="dunn-posthoc-confidence">Confidence level (%)</label>
          <input
            id="dunn-posthoc-confidence"
            type="number"
            min="0.01"
            max="99.99"
            step="any"
            value={draftConfidence}
            onChange={(event) => setDraftConfidence(event.target.value)}
          />
        </div>
        <div>
          <label htmlFor="dunn-posthoc-adjustment">P-value adjustment</label>
          <select
            id="dunn-posthoc-adjustment"
            value={draftAdjustment}
            onChange={(event) =>
              setDraftAdjustment(event.target.value as DunnPosthocAdjustment)
            }
          >
            {ADJUSTMENT_CHOICES.map((choice) => (
              <option key={choice.value} value={choice.value}>
                {choice.label}
              </option>
            ))}
          </select>
        </div>
        <button type="submit">Recalculate</button>
      </form>

      {formError && <p className="error">{formError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {resultQuery.isLoading && <p>Computing Dunn post-hoc comparisons…</p>}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="dunn-posthoc"
            params={resultQuery.data.params}
          />
          <DunnPosthocResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
