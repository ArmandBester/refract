import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import {
  computeRepeatedMeasuresMixedModel,
  type RepeatedMeasuresMixedModelParams,
} from "../api/client";
import RepeatedMeasuresMixedModelResultView from "./RepeatedMeasuresMixedModelResultView";
import SaveAnalysisControl from "./SaveAnalysisControl";

const DEFAULT_PARAMS: RepeatedMeasuresMixedModelParams = { alpha: 0.05, adjustment: "holm" };

export default function RepeatedMeasuresMixedModelPanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const [applied, setApplied] = useState<RepeatedMeasuresMixedModelParams>(DEFAULT_PARAMS);
  const resultQuery = useQuery({
    queryKey: ["repeated-measures-mixed-model", tableId, revision, applied],
    queryFn: () => computeRepeatedMeasuresMixedModel(tableId, applied),
  });

  return (
    <section className="analysis-panel">
      <h3>Repeated-measures mixed model</h3>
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
      <button type="button" onClick={() => setApplied((current) => ({ ...current }))}>
        Run
      </button>
      {resultQuery.isLoading && <p>Loading…</p>}
      {resultQuery.isError && <p>Analysis failed.</p>}
      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="repeated-measures-mixed-model"
            params={resultQuery.data.params}
          />
          <RepeatedMeasuresMixedModelResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
