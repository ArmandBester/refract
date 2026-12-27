import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { ApiError, computeRoc, type RocParams } from "../api/client";
import RocResultView from "./RocResultView";
import SaveAnalysisControl from "./SaveAnalysisControl";

const DEFAULT_PARAMS: RocParams = {
  positive_group: 1,
  negative_group: 0,
  alpha: 0.05,
  confidence_level: 0.95,
};

interface DraftParams {
  positiveGroup: string;
  negativeGroup: string;
  confidencePercent: string;
  alpha: string;
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "ROC analysis could not be computed.";
}

export default function RocPanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [draft, setDraft] = useState<DraftParams>({
    positiveGroup: "1",
    negativeGroup: "0",
    confidencePercent: "95",
    alpha: "0.05",
  });
  const [applied, setApplied] = useState<RocParams>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["roc", tableId, revision, applied],
    queryFn: () => computeRoc(tableId, applied),
  });

  const groups = resultQuery.data?.groups ?? [
    { group_index: 0, title: "Group 1", column_indices: [0], n: 0, missing: 0, non_numeric: 0 },
    { group_index: 1, title: "Group 2", column_indices: [1], n: 0, missing: 0, non_numeric: 0 },
  ];

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const positiveGroup = Number(draft.positiveGroup);
    const negativeGroup = Number(draft.negativeGroup);
    const confidencePercent = Number(draft.confidencePercent);
    const alpha = Number(draft.alpha);
    if (
      !Number.isInteger(positiveGroup) ||
      !Number.isInteger(negativeGroup) ||
      positiveGroup < 0 ||
      negativeGroup < 0
    ) {
      setFormError("Choose two groups.");
      return;
    }
    if (positiveGroup === negativeGroup) {
      setFormError("Choose two different groups for Positive and Negative.");
      return;
    }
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
      positive_group: positiveGroup,
      negative_group: negativeGroup,
      alpha,
      confidence_level: confidencePercent / 100,
    });
  };

  return (
    <section className="card descriptive-panel">
      <div className="row">
        <div>
          <h2>ROC curve</h2>
          <p className="muted">
            Compares two groups from a Column or Grouped table. Higher values
            indicate the positive group. The positive group is the disease or
            case group; the negative group is the control group.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="roc-positive-group">Positive (case) group</label>
          <select
            id="roc-positive-group"
            value={draft.positiveGroup}
            onChange={(event) =>
              setDraft({ ...draft, positiveGroup: event.target.value })
            }
          >
            {groups.map((group) => (
              <option key={group.group_index} value={String(group.group_index)}>
                {group.title}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="roc-negative-group">Negative (control) group</label>
          <select
            id="roc-negative-group"
            value={draft.negativeGroup}
            onChange={(event) =>
              setDraft({ ...draft, negativeGroup: event.target.value })
            }
          >
            {groups.map((group) => (
              <option key={group.group_index} value={String(group.group_index)}>
                {group.title}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="roc-confidence">Confidence level (%)</label>
          <input
            id="roc-confidence"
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
          <label htmlFor="roc-alpha">Alpha</label>
          <input
            id="roc-alpha"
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
      {resultQuery.isLoading && <p>Computing ROC analysis…</p>}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="roc"
            params={resultQuery.data.params}
          />
          <RocResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
