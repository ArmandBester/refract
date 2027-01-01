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

type GraphSettings = { params: unknown };
type GraphResult = { figure: FigurePayload };

type Renderer = {
  family: string;
  getSettings: (id: number) => Promise<GraphSettings>;
  compute: (id: number, params: unknown) => Promise<GraphResult>;
};

const RENDERERS: Renderer[] = [
  { family: "column", getSettings: getColumnGraphSettings, compute: (id, p) => computeColumnGraph(id, p as never) },
  { family: "xy", getSettings: getXyGraphSettings, compute: (id, p) => computeXyGraph(id, p as never) },
  { family: "grouped", getSettings: getGroupedGraphSettings, compute: (id, p) => computeGroupedGraph(id, p as never) },
  { family: "volcano", getSettings: getVolcanoGraphSettings, compute: (id, p) => computeVolcanoGraph(id, p as never) },
  { family: "contingency", getSettings: getContingencyGraphSettings, compute: (id, p) => computeContingencyGraph(id, p as never) },
  { family: "survival", getSettings: getSurvivalGraphSettings, compute: (id, p) => computeSurvivalGraph(id, p as never) },
  { family: "pie", getSettings: getPieGraphSettings, compute: (id, p) => computePieGraph(id, p as never) },
  { family: "roc", getSettings: getRocGraphSettings, compute: (id, p) => computeRocGraph(id, p as never) },
  { family: "bland-altman", getSettings: getBlandAltmanGraphSettings, compute: (id, p) => computeBlandAltmanGraph(id, p as never) },
  { family: "n-way-anova-means", getSettings: getNWayAnovaMeansGraphSettings, compute: (id, p) => computeNWayAnovaMeansGraph(id, p as never) },
  { family: "bubble", getSettings: getBubbleGraphSettings, compute: (id, p) => computeBubbleGraph(id, p as never) },
];

export default function LayoutPanelRenderer({
  tableId,
  family,
}: {
  tableId: number;
  family: string;
}) {
  const renderer = RENDERERS.find((r) => r.family === family);

  const query = useQuery({
    queryKey: ["layout-panel", tableId, family],
    queryFn: async () => {
      if (!renderer) throw new Error(`Unsupported graph family: ${family}`);
      const settings = await renderer.getSettings(tableId);
      return renderer.compute(tableId, settings.params);
    },
    retry: false,
    enabled: !!renderer,
  });

  if (!renderer) {
    return <p className="error">{`Unsupported graph family: ${family}`}</p>;
  }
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
