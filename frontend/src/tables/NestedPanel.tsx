import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { computeNested, type NestedParams } from "../api/client";
import NestedResultView from "./NestedResultView";
import SaveAnalysisControl from "./SaveAnalysisControl";

const DEFAULT_PARAMS: NestedParams = { alpha: 0.05, confidence_level: 0.95, adjustment: "holm", reml: false };

export default function NestedPanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [applied, setApplied] = useState<NestedParams>(DEFAULT_PARAMS);
  const resultQuery = useQuery({
    queryKey: ["nested", tableId, revision, applied],
    queryFn: () => computeNested(tableId, applied),
  });

  return (
    <section className="analysis-panel">
      <h3>Nested mixed model</h3>
      <label>
        Alpha
        <input
          type="number"
          step="0.01"
          value={applied.alpha}
          onChange={(event) =>
            setApplied((current) => ({ ...current, alpha: Number(event.target.value) }))
          }
        />
      </label>
      <label>
        REML
        <input
          type="checkbox"
          checked={applied.reml}
          onChange={(event) =>
            setApplied((current) => ({ ...current, reml: event.target.checked }))
          }
        />
      </label>
      <button type="button" onClick={() => setApplied((current) => ({ ...current }))}>
        Run
      </button>
      {resultQuery.isLoading && <p>Loading…</p>}
      {resultQuery.isError && <p>Analysis failed.</p>}
      {resultQuery.data && (
        <>
          <SaveAnalysisControl tableId={tableId} analysisKey="nested" params={resultQuery.data.params} />
          <NestedResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
