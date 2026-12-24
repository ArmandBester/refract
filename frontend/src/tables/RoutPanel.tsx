import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import {
  ApiError,
  computeRout,
  type RoutParams,
} from "../api/client";
import RoutResultView from "./RoutResultView";
import SaveAnalysisControl from "./SaveAnalysisControl";

const DEFAULT_PARAMS: RoutParams = { q: 0.01 };

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "ROUT outlier detection could not be computed.";
}

export default function RoutPanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [qDraft, setQDraft] = useState("0.01");
  const [applied, setApplied] = useState<RoutParams>(DEFAULT_PARAMS);
  const [formError, setFormError] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ["rout", tableId, revision, applied],
    queryFn: () => computeRout(tableId, applied),
  });

  const applyParams = (event: FormEvent) => {
    event.preventDefault();
    const q = Number(qDraft);
    if (!Number.isFinite(q) || q <= 0 || q >= 1) {
      setFormError("Q must be between 0 and 1 (exclusive).");
      return;
    }
    setFormError(null);
    setApplied({ q });
  };

  return (
    <section className="card descriptive-panel">
      <div className="row">
        <div>
          <h2>ROUT outlier detection</h2>
          <p className="muted">
            Robust nonlinear regression outlier test for a constant model, using the
            Benjamini-Hochberg false discovery rate. Computed on the server from the saved
            table.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      <form className="table-form-row descriptive-controls" onSubmit={applyParams}>
        <div>
          <label htmlFor="rout-q">Q (false discovery rate)</label>
          <input
            id="rout-q"
            type="number"
            min="0.0001"
            max="0.9999"
            step="any"
            value={qDraft}
            onChange={(event) => setQDraft(event.target.value)}
          />
        </div>
        <button type="submit">Recalculate</button>
      </form>

      {formError && <p className="error">{formError}</p>}
      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {resultQuery.isLoading && <p>Computing ROUT outlier detection…</p>}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="rout"
            params={resultQuery.data.params}
          />
          <RoutResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
