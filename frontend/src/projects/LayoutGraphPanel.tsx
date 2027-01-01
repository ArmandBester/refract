import BlandAltmanGraphPanel from "../tables/BlandAltmanGraphPanel";
import BubbleGraphPanel from "../tables/BubbleGraphPanel";
import ContingencyGraphPanel from "../tables/ContingencyGraphPanel";
import GraphPanel from "../tables/GraphPanel";
import GroupedGraphPanel from "../tables/GroupedGraphPanel";
import NAwayAnovaMeansGraphPanel from "../tables/NAwayAnovaMeansGraphPanel";
import PieGraphPanel from "../tables/PieGraphPanel";
import RocGraphPanel from "../tables/RocGraphPanel";
import SurvivalGraphPanel from "../tables/SurvivalGraphPanel";
import VolcanoPanel from "../tables/VolcanoPanel";
import XyGraphPanel from "../tables/XyGraphPanel";

export default function LayoutGraphPanel({
  tableId,
  family,
  projectId,
  revision = 0,
}: {
  tableId: number;
  family: string;
  projectId: number;
  revision?: number;
}) {
  switch (family) {
    case "column":
      return <GraphPanel tableId={tableId} revision={revision} />;
    case "xy":
      return <XyGraphPanel tableId={tableId} projectId={projectId} revision={revision} />;
    case "grouped":
      return <GroupedGraphPanel tableId={tableId} revision={revision} />;
    case "volcano":
      return <VolcanoPanel tableId={tableId} revision={revision} />;
    case "contingency":
      return (
        <ContingencyGraphPanel tableId={tableId} revision={revision} rowCount={0} columnTitles={[]} />
      );
    case "survival":
      return <SurvivalGraphPanel tableId={tableId} revision={revision} />;
    case "pie":
      return <PieGraphPanel tableId={tableId} revision={revision} />;
    case "roc":
      return <RocGraphPanel tableId={tableId} revision={revision} />;
    case "bland-altman":
      return <BlandAltmanGraphPanel tableId={tableId} revision={revision} />;
    case "n-way-anova-means":
      return <NAwayAnovaMeansGraphPanel tableId={tableId} revision={revision} columns={[]} />;
    case "bubble":
      return <BubbleGraphPanel tableId={tableId} revision={revision} columns={[]} />;
    default:
      return <p className="error">{`Unsupported graph family: ${family}`}</p>;
  }
}
