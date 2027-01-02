import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  computeAreaUnderCurve,
  type AreaUnderCurveParams,
} from "../api/client";
import AreaUnderCurveResultView from "./AreaUnderCurveResultView";
import SaveAnalysisControl from "./SaveAnalysisControl";

const DEFAULT_PARAMS: AreaUnderCurveParams = {
  baseline: 0,
  x_from: null,
  x_to: null,
  interpolate_boundaries: false,
  normalize: false,
  bootstrap_replicates: 0,
  bootstrap_seed: 0,
  confidence_level: 0.95,
};

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Area under the curve could not be computed.";
}

export default function AreaUnderCurvePanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [baselineDraft, setBaselineDraft] = useState("0");
  const [xFromDraft, setXFromDraft] = useState("");
  const [xToDraft, setXToDraft] = useState("");
  const [interpolateDraft, setInterpolateDraft] = useState(false);
  const [normalizeDraft, setNormalizeDraft] = useState(false);
  const [replicatesDraft, setReplicatesDraft] = useState("0");
  const [seedDraft, setSeedDraft] = useState("0");
  const [confidenceDraft, setConfidenceDraft] = useState("0.95");
  const [applied, setApplied] = useState<AreaUnderCurveParams>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["area-under-curve", tableId, revision, applied],
    queryFn: () => computeAreaUnderCurve(tableId, applied),
  });

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const baseline = Number(baselineDraft);
    if (!Number.isFinite(baseline)) {
      setFormError("Baseline must be a number.");
      return;
    }
    let xFrom: number | null = null;
    let xTo: number | null = null;
    if (xFromDraft.trim() !== "") {
      xFrom = Number(xFromDraft);
      if (!Number.isFinite(xFrom)) {
        setFormError("X from must be a number.");
        return;
      }
    }
    if (xToDraft.trim() !== "") {
      xTo = Number(xToDraft);
      if (!Number.isFinite(xTo)) {
        setFormError("X to must be a number.");
        return;
      }
    }
    if (xFrom !== null && xTo !== null && xFrom > xTo) {
      setFormError("X from must be less than or equal to X to.");
      return;
    }
    const replicates = Number(replicatesDraft);
    if (!Number.isInteger(replicates) || replicates < 0) {
      setFormError("Replicates must be a non-negative integer.");
      return;
    }
    const seed = Number(seedDraft);
    if (!Number.isInteger(seed)) {
      setFormError("Seed must be an integer.");
      return;
    }
    const confidence = Number(confidenceDraft);
    if (!Number.isFinite(confidence) || confidence <= 0 || confidence >= 1) {
      setFormError("Confidence level must be between 0 and 1.");
      return;
    }
    setFormError(null);
    setApplied({
      baseline,
      x_from: xFrom,
      x_to: xTo,
      interpolate_boundaries: interpolateDraft,
      normalize: normalizeDraft,
      bootstrap_replicates: replicates,
      bootstrap_seed: seed,
      confidence_level: confidence,
    });
  };

  const result = resultQuery.data;

  return (
    <section className="card descriptive-panel">
      <div className="row">
        <div>
          <h2>Area under the curve</h2>
          <p className="muted">
            Computes the trapezoidal area under each Y curve of an XY table.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="auc-baseline">Baseline</label>
          <input
            id="auc-baseline"
            type="number"
            step="any"
            value={baselineDraft}
            onChange={(event) => setBaselineDraft(event.target.value)}
          />
        </div>
        <div>
          <label htmlFor="auc-x-from">X from</label>
          <input
            id="auc-x-from"
            type="number"
            step="any"
            value={xFromDraft}
            onChange={(event) => setXFromDraft(event.target.value)}
          />
        </div>
        <div>
          <label htmlFor="auc-x-to">X to</label>
          <input
            id="auc-x-to"
            type="number"
            step="any"
            value={xToDraft}
            onChange={(event) => setXToDraft(event.target.value)}
          />
        </div>
        <div>
          <label htmlFor="auc-interpolate">Interpolate boundaries</label>
          <input
            id="auc-interpolate"
            type="checkbox"
            checked={interpolateDraft}
            onChange={(event) => setInterpolateDraft(event.target.checked)}
          />
        </div>
        <div>
          <label htmlFor="auc-normalize">Normalize by X span</label>
          <input
            id="auc-normalize"
            type="checkbox"
            checked={normalizeDraft}
            onChange={(event) => setNormalizeDraft(event.target.checked)}
          />
        </div>
        <div>
          <label htmlFor="auc-replicates">Bootstrap replicates</label>
          <input
            id="auc-replicates"
            type="number"
            step="1"
            value={replicatesDraft}
            onChange={(event) => setReplicatesDraft(event.target.value)}
          />
        </div>
        <div>
          <label htmlFor="auc-seed">Bootstrap seed</label>
          <input
            id="auc-seed"
            type="number"
            step="1"
            value={seedDraft}
            onChange={(event) => setSeedDraft(event.target.value)}
          />
        </div>
        <div>
          <label htmlFor="auc-confidence">Confidence level</label>
          <input
            id="auc-confidence"
            type="number"
            step="any"
            value={confidenceDraft}
            onChange={(event) => setConfidenceDraft(event.target.value)}
          />
        </div>
        <button type="submit">Recalculate</button>
      </form>

      {formError && <p className="error">{formError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {resultQuery.isLoading && <p>Computing area under the curve…</p>}

      {result && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="area-under-curve"
            params={result.params}
          />
          <AreaUnderCurveResultView result={result} />
        </>
      )}
    </section>
  );
}