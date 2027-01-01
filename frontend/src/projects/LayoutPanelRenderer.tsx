import { useQuery } from "@tanstack/react-query";

import {
  computeBlandAltmanGraph,
  computeBubbleGraph,
  computeColumnGraph,
  computeContingencyGraph,
  computeGroupedGraph,
  computeNWayAnovaMeansGraph,
  computePieGraph,
  computeRocGraph,
  computeSurvivalGraph,
  computeVolcanoGraph,
  computeXyGraph,
  getBlandAltmanGraphSettings,
  getBubbleGraphSettings,
  getColumnGraphSettings,
  getContingencyGraphSettings,
  getGroupedGraphSettings,
  getNWayAnovaMeansGraphSettings,
  getPieGraphSettings,
  getRocGraphSettings,
  getSurvivalGraphSettings,
  getVolcanoGraphSettings,
  getXyGraphSettings,
  type FigurePayload,
} from "../api/client";
import PlotlyChart from "../tables/PlotlyChart";

const settingsFns: Record<string, (id: number) => Promise<{ params: any }>> = {
  column: getColumnGraphSettings,
  xy: getXyGraphSettings,
  grouped: getGroupedGraphSettings,
  volcano: getVolcanoGraphSettings,
  contingency: getContingencyGraphSettings,
  survival: getSurvivalGraphSettings,
  pie: getPieGraphSettings,
  roc: getRocGraphSettings,
  "bland-altman": getBlandAltmanGraphSettings,
  "n-way-anova-means": getNWayAnovaMeansGraphSettings,
  bubble: getBubbleGraphSettings,
};

const computeFns: Record<
  string,
  (id: number, params: any) => Promise<{ figure: FigurePayload }>
> = {
  column: (id, params) => computeColumnGraph(id, params),
  xy: (id, params) => computeXyGraph(id, params),
  grouped: (id, params) => computeGroupedGraph(id, params),
  volcano: (id, params) => computeVolcanoGraph(id, params),
  contingency: (id, params) => computeContingencyGraph(id, params),
  survival: (id, params) => computeSurvivalGraph(id, params),
  pie: (id, params) => computePieGraph(id, params),
  roc: (id, params) => computeRocGraph(id, params),
  "bland-altman": (id, params) => computeBlandAltmanGraph(id, params),
  "n-way-anova-means": (id, params) => computeNWayAnovaMeansGraph(id, params),
  bubble: (id, params) => computeBubbleGraph(id, params),
};

export default function LayoutPanelRenderer({
  tableId,
  family,
}: {
  tableId: number;
  family: string;
}) {
  const query = useQuery({
    queryKey: ["layout-panel", tableId, family],
    queryFn: async () => {
      const settingsFn = settingsFns[family];
      const computeFn = computeFns[family];
      if (!settingsFn || !computeFn) {
        throw new Error(`Unsupported graph family: ${family}`);
      }
      const settings = await settingsFn(tableId);
      const result = await computeFn(tableId, settings.params);
      return result;
    },
    retry: false,
  });

  if (query.isPending) {
    return <p className="muted">Loading graph…</p>;
  }
  if (query.isError) {
    return <p className="error">{String(query.error)}</p>;
  }
  const figure = query.data?.figure;
  if (!figure) {
    return <p className="muted">No figure available.</p>;
  }
  return <PlotlyChart figure={figure} />;
}
