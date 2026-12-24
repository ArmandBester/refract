import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { ApiError, computeDunnett, type DunnettParams } from "../api/client";
import DunnettResultView from "./DunnettResultView";
import SaveAnalysisControl from "./SaveAnalysisControl";

const DEFAULT_PARAMS: DunnettParams = {
  alpha: 0.05,
  confidence_level: 0.95,
  control_group_index: 0,
};

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Dunnett could not be computed.";
}

export default function DunnettPanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [draftAlpha, setDraftAlpha] = useState("0.05");
  const [draftConfidence, setDraftConfidence] = useState("0.95");
  const [draftControl, setDraftControl] = useState("0");
  const [applied, setApplied] = useState<DunnettParams>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["dunnett", tableId, revision, applied],
    queryFn: () => computeDunnett(tableId, applied),
  });
  const groups = resultQuery.data?.groups ?? [];
  const controlValue = groups.some(
    (group) => String(group.group_index) === draftControl,
  )
    ? draftControl
    : groups.length > 0
      ? String(groups[0].group_index)
      : "0";

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const alpha = Number(draftAlpha);
    const confidenceLevel = Number(draftConfidence);
    const controlIndex = Number(controlValue);
    if (!Number.isFinite(alpha) || alpha <= 0 || alpha >= 1) {
      setFormError("Alpha must be between 0 and 1 (exclusive).");
      return;
    }
    if (
      !Number.isFinite(confidenceLevel) ||
      confidenceLevel <= 0 ||
      confidenceLevel >= 1
    ) {
      setFormError("Confidence level must be between 0 and 1 (exclusive).");
      return;
    }
    if (!Number.isInteger(controlIndex) || controlIndex < 0) {
      setFormError("Control group index must be a non-negative integer.");
      return;
    }
    if (groups.length > 0 && controlIndex >= groups.length) {
      setFormError("Choose one of the resolved groups as the control group.");
      return;
    }
    setFormError(null);
    setApplied({
      alpha,
      confidence_level: confidenceLevel,
      control_group_index: controlIndex,
    });
  };

  return (
    <section className="card descriptive-panel">
      <div className="row">
        <div>
          <h2>Dunnett post-hoc comparisons</h2>
          <p className="muted">
            Treatment-versus-control mean comparisons after an ordinary one-way
            ANOVA across Column and Grouped tables using the shared
            replicate-pooling group rules. Reports the pooled within-group mean
            square, treatment-minus-control differences, Dunnett single-step
            p-values, simultaneous confidence intervals, assumption checks, and
            a plain-language summary.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="dunnett-control">Control group</label>
          <select
            id="dunnett-control"
            value={controlValue}
            disabled={groups.length === 0}
            onChange={(event) => setDraftControl(event.target.value)}
          >
            {groups.length === 0 ? (
              <option value="0">Loading groups…</option>
            ) : (
              groups.map((group) => (
                <option key={group.group_index} value={String(group.group_index)}>
                  {group.title}
                </option>
              ))
            )}
          </select>
        </div>
        <div>
          <label htmlFor="dunnett-alpha">Alpha</label>
          <input
            id="dunnett-alpha"
            type="number"
            min="0.0001"
            max="0.9999"
            step="any"
            value={draftAlpha}
            onChange={(event) => setDraftAlpha(event.target.value)}
          />
        </div>
        <div>
          <label htmlFor="dunnett-confidence">Confidence level</label>
          <input
            id="dunnett-confidence"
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
      {resultQuery.isLoading && <p>Computing Dunnett…</p>}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="dunnett"
            params={resultQuery.data.params}
          />
          <DunnettResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
