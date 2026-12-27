import { useQuery } from "@tanstack/react-query";

import { ApiError, computePartsOfWhole } from "../api/client";
import PartsOfWholeResultView from "./PartsOfWholeResultView";
import SaveAnalysisControl from "./SaveAnalysisControl";

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Parts-of-whole analysis could not be computed.";
}

export default function PartsOfWholePanel({
  tableId,
  revision,
}: {
  tableId: number;
  revision: number;
}) {
  const resultQuery = useQuery({
    queryKey: ["parts-of-whole", tableId, revision],
    queryFn: () => computePartsOfWhole(tableId, {}),
  });

  return (
    <section className="card descriptive-panel">
      <div className="row">
        <div>
          <h2>Parts-of-whole analysis</h2>
          <p className="muted">
            The first column holds slice labels and the second holds non-negative
            numeric values. Reports each slice&apos;s share of the total. Blank
            rows are ignored; a blank label becomes Row N and a blank value counts
            as zero.
          </p>
        </div>
        {resultQuery.isFetching && <span className="muted">Recalculating…</span>}
      </div>

      {resultQuery.isError && <p className="error">{errorMessage(resultQuery.error)}</p>}
      {resultQuery.isLoading && <p>Computing parts-of-whole analysis…</p>}

      {resultQuery.data && (
        <>
          <SaveAnalysisControl
            tableId={tableId}
            analysisKey="parts-of-whole"
            params={resultQuery.data.params}
          />
          <PartsOfWholeResultView result={resultQuery.data} />
        </>
      )}
    </section>
  );
}
