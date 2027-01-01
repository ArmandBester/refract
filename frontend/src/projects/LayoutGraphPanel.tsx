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
}: {
  tableId: number;
  family: string;
  projectId: number;
}) {
  switch (family) {
    case "column":
      return <GraphPanel tableId={tableId} revision={0} />;
    case "xy":
      return <XyGraphPanel tableId={tableId} projectId={projectId} revision={0} />;
    case "grouped":
      return <GroupedGraphPanel tableId={tableId} revision={0} />;
    case "volcano":
      return <VolcanoPanel tableId={tableId} revision={0} />;
    case "contingency":
      return (
        <ContingencyGraphPanel tableId={tableId} revision={0} rowCount={0} columnTitles={[]} />
      );
    case "survival":
      return <SurvivalGraphPanel tableId={tableId} revision={0} />;
    case "pie":
      return <PieGraphPanel tableId={tableId} revision={0} />;
    case "roc":
      return <RocGraphPanel tableId={tableId} revision={0} />;
    case "bland-altman":
      return <BlandAltmanGraphPanel tableId={tableId} revision={0} />;
    case "n-way-anova-means":
      return <NAwayAnovaMeansGraphPanel tableId={tableId} revision={0} columns={[]} />;
    case "bubble":
      return <BubbleGraphPanel tableId={tableId} revision={0} columns={[]} />;
    default:
      return <p className="error">{`Unsupported graph family: ${family}`}</p>;
  }
}
