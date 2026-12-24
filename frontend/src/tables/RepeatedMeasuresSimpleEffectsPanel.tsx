import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  computeRepeatedMeasuresSimpleEffects,
  type RepeatedMeasuresSimpleEffectsParams,
  type SimpleEffectAdjustment,
  type SimpleEffectErrorTerm,
} from "../api/client";
import RepeatedMeasuresSimpleEffectsResultView from "./RepeatedMeasuresSimpleEffectsResultView";
import SaveAnalysisControl from "./SaveAnalysisControl";

const DEFAULT_PARAMS: RepeatedMeasuresSimpleEffectsParams = {
  adjustment: "holm",
  error_term: "separate",
  alpha: 0.05,
  confidence_level: 0.95,
};

const ERROR_TERM_OPTIONS: { value: SimpleEffectErrorTerm; label: string }[] = [
  { value: "separate", label: "Separate (per group and Factor B level)" },
  { value: "pooled", label: "Pooled (mixed ANOVA error terms)" },
];

const ADJUSTMENT_OPTIONS: { value: SimpleEffectAdjustment; label: string }[] = [
  { value: "holm", label: "Holm" },
  { value: "bonferroni", label: "Bonferroni" },
  { value: "benjamini_hochberg", label: "Benjamini-Hochberg" },
  { value: "benjamini_krieger_yekutieli", label: "Benjamini-Krieger-Yekutieli" },
  { value: "none", label: "No adjustment" },
];

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Repeated-measures simple effects could not be computed.";
}

export default function RepeatedMeasuresSimpleEffectsPanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [draftAdjustment, setDraftAdjustment] = useState<SimpleEffectAdjustment>("holm");
  const [draftErrorTerm, setDraftErrorTerm] = useState<SimpleEffectErrorTerm>("separate");
  const [draftAlpha, setDraftAlpha] = useState("0.05");
  const [draftConfidence, setDraftConfidence] = useState("0.95");
  const [applied, setApplied] =
    useState<RepeatedMeasuresSimpleEffectsParams>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["repeated-measures-simple-effects", tableId, revision, applied],
    queryFn: () => computeRepeatedMeasuresSimpleEffects(tableId, applied),
  });

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const alpha = Number(draftAlpha);
    const confidenceLevel = Number(draftConfidence);
    if (!Number.isFinite(alpha) || alpha <= 0 || alpha >= 1) {
      setFormError("Alpha must be between 0 and 1 (exclusive).");
      return;
    }
    if (!Number.isFinite(confidenceLevel) || confidenceLevel <= 0 || confidenceLevel >= 1) {
      setFormError("Confidence level must be between 0 and 1 (exclusive).");
      return;
    }
    setFormError(null);
    setApplied({
      adjustment: draftAdjustment,
      error_term: draftErrorTerm,
      alpha,
      confidence_level: confidenceLevel,
    });
  };

  return (
    <section className="card descriptive-panel">
      <div className="row">
        <div>
          <h2>Repeated-measures simple effects (post-hoc)</h2>
          <p className="muted">
            Simple main effects and pairwise post-hoc tests for the mixed design on
            Grouped tables: between-subjects Factor A from group headers,
            within-subjects Factor B from matching subcolumn titles, and rows within
            each Factor A group as subjects. Reports Factor B effects within each
            Factor A group (one-way repeated-measures ANOVA), Factor A effects at
            each Factor B level (one-way ANOVA), paired t comparisons of Factor B
            levels within groups, and equal-variance t comparisons of Factor A
            groups at each Factor B level. Use separate error terms per group and
            Factor B level, or pooled mixed ANOVA error terms. P-values can be
            adjusted within each simple-effect family (Holm by default).
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="repeated-measures-simple-effects-error-term">Error term</label>
          <select
            id="repeated-measures-simple-effects-error-term"
            value={draftErrorTerm}
            onChange={(event) => setDraftErrorTerm(event.target.value as SimpleEffectErrorTerm)}
          >
            {ERROR_TERM_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="repeated-measures-simple-effects-adjustment">Adjustment</label>
          <select
            id="repeated-measures-simple-effects-adjustment"
            value={draftAdjustment}
            onChange={(event) => setDraftAdjustment(event.target.value as SimpleEffectAdjustment)}
          >
            {ADJUSTMENT_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="repeated-measures-simple-effects-alpha">Alpha</label>
          <input
            id="repeated-measures-simple-effects-alpha"
            type="number"
            min="0.0001"
            max="0.9999"
            step="any"
            value={draftAlpha}
            onChange={(event) => setDraftAlpha(event.target.value)}
          />
        </div>
        <div>
          <label htmlFor="repeated-measures-simple-effects-confidence">
            Confidence level
          </label>
          <input
            id="repeated-measures-simple-effects-confidence"
            type="number"
            min="0.0001"
            max="0.9999"
            step="any"
            value={draftConfidence}
            onChange={(event) => setDraftConfidence(event.target.value)}
          />
        </div>
        <button type="submit">Recalculate</button>
      </form>

      {formError && <p className="error">{formError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {resultQuery.isLoading && <p>Computing repeated-measures simple effects…</p>}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="repeated-measures-simple-effects"
            params={resultQuery.data.params}
          />
          <RepeatedMeasuresSimpleEffectsResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
