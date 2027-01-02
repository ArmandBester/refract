import { useQuery } from "@tanstack/react-query";
import { useMemo, useState, type FormEvent } from "react";
import { computeNested, type NestedParams } from "../api/client";
import PlotlyChart from "./PlotlyChart";

const DEFAULT_PARAMS: NestedParams = { alpha: 0.05, confidence_level: 0.95, adjustment: "holm", reml: false };

export default function NestedGraphPanel({
  tableId,
  revision,
  readOnly,
}: {
  tableId: number;
  revision: number;
  readOnly?: boolean;
}) {
  const [applied, setApplied] = useState<NestedParams>(DEFAULT_PARAMS);
  const resultQuery = useQuery({
    queryKey: ["nested-graph", tableId, revision, applied],
    queryFn: () => computeNested(tableId, applied),
  });

  const figure = useMemo(() => {
    const result = resultQuery.data;
    if (!result) return null;
    const x = result.fixed_effects.map((item) => item.title);
    const y = result.fixed_effects.map((item) => item.estimate ?? 0);
    const err = result.fixed_effects.map(
      (_, index) => result.group_summaries[index]?.subcolumn_spread ?? 0,
    );
    return {
      data: [
        {
          type: "bar" as const,
          x,
          y,
          error_y: { type: "data" as const, array: err, visible: true },
        },
      ],
      layout: {
        title: { text: "Nested condition means" },
        xaxis: { title: { text: "Condition" } },
        yaxis: { title: { text: "Mean" } },
        height: 360,
      },
    };
  }, [resultQuery.data]);

  const submit = (event: FormEvent) => {
    event.preventDefault();
    setApplied((current) => ({ ...current }));
  };

  return (
    <section className="analysis-panel">
      <h3>Nested graph</h3>
      {!readOnly && (
        <form onSubmit={submit}>
          <button type="submit">Run</button>
        </form>
      )}
      {resultQuery.isLoading && <p>Loading…</p>}
      {resultQuery.isError && <p>Analysis failed.</p>}
      {figure && <PlotlyChart figure={figure} />}
    </section>
  );
}