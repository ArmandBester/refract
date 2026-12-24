import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  computeOneSample,
  type Alternative,
  type OneSampleParams,
  type OneSampleTest,
} from "../api/client";
import OneSampleResultView from "./OneSampleResultView";
import SaveAnalysisControl from "./SaveAnalysisControl";

const DEFAULT_PARAMS: OneSampleParams = {
  test: "t",
  null_value: 0,
  alternative: "two-sided",
  confidence_level: 0.95,
  alpha: 0.05,
  continuity_correction: true,
};

interface DraftParams {
  test: OneSampleTest;
  nullValue: string;
  alternative: Alternative;
  confidencePercent: string;
  alpha: string;
  continuityCorrection: boolean;
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "One-sample tests could not be computed.";
}

export default function OneSamplePanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [draft, setDraft] = useState<DraftParams>({
    test: "t",
    nullValue: "0",
    alternative: "two-sided",
    confidencePercent: "95",
    alpha: "0.05",
    continuityCorrection: true,
  });
  const [applied, setApplied] = useState<OneSampleParams>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["one-sample", tableId, revision, applied],
    queryFn: () => computeOneSample(tableId, applied),
  });

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const nullValue = Number(draft.nullValue);
    const confidencePercent = Number(draft.confidencePercent);
    const alpha = Number(draft.alpha);
    if (!Number.isFinite(nullValue)) {
      setFormError("Null value must be a finite number.");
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
      null_value: nullValue,
      alternative: draft.alternative,
      confidence_level: confidencePercent / 100,
      alpha,
      continuity_correction: draft.continuityCorrection,
    });
  };

  return (
    <section className="card descriptive-panel">
      <div className="row">
        <div>
          <h2>One-sample t and Wilcoxon tests</h2>
          <p className="muted">
            Compares each column with an explicit null value. Computed on the server from
            the saved table; results update after each save.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="one-sample-test">Test</label>
          <select
            id="one-sample-test"
            value={draft.test}
            onChange={(event) =>
              setDraft({ ...draft, test: event.target.value as OneSampleTest })
            }
          >
            <option value="t">One-sample t test</option>
            <option value="wilcoxon">Wilcoxon signed-rank</option>
          </select>
        </div>
        <div>
          <label htmlFor="one-sample-null">Null value</label>
          <input
            id="one-sample-null"
            type="number"
            step="any"
            value={draft.nullValue}
            onChange={(event) => setDraft({ ...draft, nullValue: event.target.value })}
          />
        </div>
        <div>
          <label htmlFor="one-sample-alternative">Alternative</label>
          <select
            id="one-sample-alternative"
            value={draft.alternative}
            onChange={(event) =>
              setDraft({ ...draft, alternative: event.target.value as Alternative })
            }
          >
            <option value="two-sided">Two-sided</option>
            <option value="greater">Greater than null</option>
            <option value="less">Less than null</option>
          </select>
        </div>
        <div>
          <label htmlFor="one-sample-confidence">Confidence level (%)</label>
          <input
            id="one-sample-confidence"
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
          <label htmlFor="one-sample-alpha">Alpha</label>
          <input
            id="one-sample-alpha"
            type="number"
            min="0.0001"
            max="0.9999"
            step="any"
            value={draft.alpha}
            onChange={(event) => setDraft({ ...draft, alpha: event.target.value })}
          />
        </div>
        <div>
          <label htmlFor="one-sample-cc" className="inline-check">
            <input
              id="one-sample-cc"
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

      {formError && <p className="error">{formError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {resultQuery.isLoading && <p>Computing one-sample tests…</p>}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="one-sample"
            params={resultQuery.data.params}
          />
          <OneSampleResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
