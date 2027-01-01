import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

const families = [
  "column",
  "xy",
  "grouped",
  "volcano",
  "contingency",
  "survival",
  "pie",
  "roc",
  "bland-altman",
  "n-way-anova-means",
  "bubble",
];

vi.mock("../tables/GraphPanel", () => ({ default: () => <span>graph-panel</span> }));
vi.mock("../tables/XyGraphPanel", () => ({ default: () => <span>xy-panel</span> }));
vi.mock("../tables/GroupedGraphPanel", () => ({ default: () => <span>grouped-panel</span> }));
vi.mock("../tables/VolcanoPanel", () => ({ default: () => <span>volcano-panel</span> }));
vi.mock("../tables/ContingencyGraphPanel", () => ({ default: () => <span>contingency-panel</span> }));
vi.mock("../tables/SurvivalGraphPanel", () => ({ default: () => <span>survival-panel</span> }));
vi.mock("../tables/PieGraphPanel", () => ({ default: () => <span>pie-panel</span> }));
vi.mock("../tables/RocGraphPanel", () => ({ default: () => <span>roc-panel</span> }));
vi.mock("../tables/BlandAltmanGraphPanel", () => ({ default: () => <span>bland-altman-panel</span> }));
vi.mock("../tables/NAwayAnovaMeansGraphPanel", () => ({ default: () => <span>nway-panel</span> }));
vi.mock("../tables/BubbleGraphPanel", () => ({ default: () => <span>bubble-panel</span> }));

import LayoutGraphPanel from "./LayoutGraphPanel";

describe("LayoutGraphPanel", () => {
  it("renders a panel for every supported family", () => {
    for (const family of families) {
      const { unmount } = render(
        <LayoutGraphPanel tableId={1} family={family} projectId={1} />,
      );
      expect(screen.getByText(/-panel$/)).toBeInTheDocument();
      unmount();
    }
  });
});
