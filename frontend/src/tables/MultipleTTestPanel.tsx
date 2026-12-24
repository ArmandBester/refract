import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  computeMultipleT,
  type Alternative,
  type ComparisonMode,
  type MultipleTAdjustment,
  type MultipleTParams,
  type MultipleTTest,
} from "../api/client";
import MultipleTTestResultView from "./MultipleTTestResultView";
import SaveAnalysisControl from "./SaveAnalysisControl";

const DEFAULT_PARAMS: MultipleTParams = {
  test: "student_t",
  comparison_mode: "all_pairs",
  control_group: 0,
  alternative: "two-sided",
  confidence_level: 0.95,
  alpha: 0.05,
  adjustment: "benjamini_hochberg",
};

interface DraftParams {
  test: MultipleTTest;
  comparisonMode: ComparisonMode;
  controlGroup: string;
  alternative: Alternative;
  confidencePercent: string;
  alpha: string;
  adjustment: MultipleTAdjustment;
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Multiple t tests could not be computed.";
}

export default function MultipleTTestPanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [draft, setDraft] = useState<DraftParams>({
    test: "student_t",
    comparisonMode: "all_pairs",
    controlGroup: "0",
    alternative: "two-sided",
    confidencePercent: "95",
    alpha: "0.05",
    adjustment: "benjamini_hochberg",
  });
  const [applied, setApplied] = useState<MultipleTParams>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["multiple-t", tableId, revision, applied],
    queryFn: () => computeMultipleT(tableId, applied),
  });

  const groups = resultQuery.data?.groups ?? [
    { group_index: 0, title: "Group 1", column_indices: [0] },
  ];

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const controlGroup = Number(draft.controlGroup);
    const confidencePercent = Number(draft.confidencePercent);
    const alpha = Number(draft.alpha);
    if (!Number.isInteger(controlGroup) || controlGroup < 0) {
      setFormError("Choose a valid control group.");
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
      comparison_mode: draft.comparisonMode,
      control_group: controlGroup,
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
          <h2>Multiple t tests</h2>
          <p className="muted">
            Runs unpaired Student or Welch t tests across all groups (or against a
            control group), adjusts p-values for multiple comparisons, and reports
            unadjusted confidence intervals. Supports Column and Grouped tables using
            the shared replicate-pooling group rules.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="multiple-t-test">Test</label>
          <select
            id="multiple-t-test"
            value={draft.test}
            onChange={(event) =>
              setDraft({ ...draft, test: event.target.value as MultipleTTest })
            }
          >
            <option value="student_t">Student two-sample t test</option>
            <option value="welch_t">Welch two-sample t test</option>
          </select>
        </div>
        <div>
          <label htmlFor="multiple-t-mode">Comparisons</label>
          <select
            id="multiple-t-mode"
            value={draft.comparisonMode}
            onChange={(event) =>
              setDraft({
                ...draft,
                comparisonMode: event.target.value as ComparisonMode,
              })
            }
          >
            <option value="all_pairs">All pairs</option>
            <option value="vs_control">Each group vs control</option>
          </select>
        </div>
        {draft.comparisonMode === "vs_control" && (
          <div>
            <label htmlFor="multiple-t-control">Control group</label>
            <select
              id="multiple-t-control"
              value={draft.controlGroup}
              onChange={(event) =>
                setDraft({ ...draft, controlGroup: event.target.value })
              }
            >
              {groups.map((group) => (
                <option key={group.group_index} value={String(group.group_index)}>
                  {group.title}
                </option>
              ))}
            </select>
          </div>
        )}
        <div>
          <label htmlFor="multiple-t-alternative">Alternative</label>
          <select
            id="multiple-t-alternative"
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
          <label htmlFor="multiple-t-adjustment">Adjustment</label>
          <select
            id="multiple-t-adjustment"
            value={draft.adjustment}
            onChange={(event) =>
              setDraft({
                ...draft,
                adjustment: event.target.value as MultipleTAdjustment,
              })
            }
          >
            <option value="benjamini_hochberg">Benjamini-Hochberg (FDR)</option>
            <option value="benjamini_krieger_yekutieli">
              Benjamini-Krieger-Yekutieli (adaptive FDR)
            </option>
            <option value="bonferroni">Bonferroni (FWER)</option>
          </select>
        </div>
        <div>
          <label htmlFor="multiple-t-confidence">Confidence level (%)</label>
          <input
            id="multiple-t-confidence"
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
          <label htmlFor="multiple-t-alpha">Alpha</label>
          <input
            id="multiple-t-alpha"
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
      {resultQuery.isLoading && <p>Computing multiple t tests…</p>}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="multiple-t-tests"
            params={resultQuery.data.params}
          />
          <MultipleTTestResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
