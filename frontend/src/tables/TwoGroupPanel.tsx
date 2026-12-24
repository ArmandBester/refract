import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  computeTwoGroup,
  type Alternative,
  type TwoGroupParams,
  type TwoGroupTest,
} from "../api/client";
import SaveAnalysisControl from "./SaveAnalysisControl";
import TwoGroupResultView from "./TwoGroupResultView";

const DEFAULT_PARAMS: TwoGroupParams = {
  test: "student_t",
  group_a: 0,
  group_b: 1,
  alternative: "two-sided",
  confidence_level: 0.95,
  alpha: 0.05,
  continuity_correction: true,
};

interface DraftParams {
  test: TwoGroupTest;
  groupA: string;
  groupB: string;
  alternative: Alternative;
  confidencePercent: string;
  alpha: string;
  continuityCorrection: boolean;
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Two-group comparison could not be computed.";
}

export default function TwoGroupPanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [draft, setDraft] = useState<DraftParams>({
    test: "student_t",
    groupA: "0",
    groupB: "1",
    alternative: "two-sided",
    confidencePercent: "95",
    alpha: "0.05",
    continuityCorrection: true,
  });
  const [applied, setApplied] = useState<TwoGroupParams>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["two-group", tableId, revision, applied],
    queryFn: () => computeTwoGroup(tableId, applied),
  });

  const groups = resultQuery.data?.groups ?? [
    { group_index: 0, title: "Group 1", column_indices: [0] },
    { group_index: 1, title: "Group 2", column_indices: [1] },
  ];

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const groupA = Number(draft.groupA);
    const groupB = Number(draft.groupB);
    const confidencePercent = Number(draft.confidencePercent);
    const alpha = Number(draft.alpha);
    if (!Number.isInteger(groupA) || !Number.isInteger(groupB) || groupA < 0 || groupB < 0) {
      setFormError("Choose two groups.");
      return;
    }
    if (groupA === groupB) {
      setFormError("Choose two different groups for Group A and Group B.");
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
      test: draft.test,
      group_a: groupA,
      group_b: groupB,
      alternative: draft.alternative,
      confidence_level: confidencePercent / 100,
      alpha,
      continuity_correction: draft.continuityCorrection,
    });
  };

  const isPaired = draft.test === "paired_t" || draft.test === "wilcoxon";

  return (
    <section className="card descriptive-panel">
      <div className="row">
        <div>
          <h2>Two-group comparisons</h2>
          <p className="muted">
            Compares two groups from a Column or Grouped table. Unpaired tests pool all
            numeric values in each group; paired tests align observations by row and
            require each group to resolve to one column.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="two-group-test">Test</label>
          <select
            id="two-group-test"
            value={draft.test}
            onChange={(event) =>
              setDraft({ ...draft, test: event.target.value as TwoGroupTest })
            }
          >
            <option value="student_t">Student two-sample t test</option>
            <option value="welch_t">Welch two-sample t test</option>
            <option value="paired_t">Paired t test</option>
            <option value="mann_whitney">Mann-Whitney U</option>
            <option value="wilcoxon">Wilcoxon signed-rank</option>
            <option value="ks">Kolmogorov-Smirnov</option>
          </select>
        </div>
        <div>
          <label htmlFor="two-group-a">Group A</label>
          <select
            id="two-group-a"
            value={draft.groupA}
            onChange={(event) => setDraft({ ...draft, groupA: event.target.value })}
          >
            {groups.map((group) => (
              <option key={group.group_index} value={String(group.group_index)}>
                {group.title}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="two-group-b">Group B</label>
          <select
            id="two-group-b"
            value={draft.groupB}
            onChange={(event) => setDraft({ ...draft, groupB: event.target.value })}
          >
            {groups.map((group) => (
              <option key={group.group_index} value={String(group.group_index)}>
                {group.title}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="two-group-alternative">Alternative</label>
          <select
            id="two-group-alternative"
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
          <label htmlFor="two-group-confidence">Confidence level (%)</label>
          <input
            id="two-group-confidence"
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
          <label htmlFor="two-group-alpha">Alpha</label>
          <input
            id="two-group-alpha"
            type="number"
            min="0.0001"
            max="0.9999"
            step="any"
            value={draft.alpha}
            onChange={(event) => setDraft({ ...draft, alpha: event.target.value })}
          />
        </div>
        <div>
          <label htmlFor="two-group-cc" className="inline-check">
            <input
              id="two-group-cc"
              type="checkbox"
              checked={draft.continuityCorrection}
              onChange={(event) =>
                setDraft({ ...draft, continuityCorrection: event.target.checked })
              }
            />
            Continuity correction
          </label>
        </div>
        <button type="submit">Recalculate</button>
      </form>

      {isPaired && (
        <p className="muted">
          Paired tests use rows with numeric values in both selected columns and report
          excluded rows and cells.
        </p>
      )}
      {formError && <p className="error">{formError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {resultQuery.isLoading && <p>Computing two-group comparison…</p>}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="two-group"
            params={resultQuery.data.params}
          />
          <TwoGroupResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
