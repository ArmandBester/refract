import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

const { settingsMock, computeMock } = vi.hoisted(() => ({
  settingsMock: vi.fn(),
  computeMock: vi.fn(),
}));

vi.mock("../api/client", () => ({
  getColumnGraphSettings: settingsMock,
  getXyGraphSettings: vi.fn(),
  getGroupedGraphSettings: vi.fn(),
  getVolcanoGraphSettings: vi.fn(),
  getContingencyGraphSettings: vi.fn(),
  getSurvivalGraphSettings: vi.fn(),
  getPieGraphSettings: vi.fn(),
  getRocGraphSettings: vi.fn(),
  getBlandAltmanGraphSettings: vi.fn(),
  getNWayAnovaMeansGraphSettings: vi.fn(),
  getBubbleGraphSettings: vi.fn(),
  computeColumnGraph: computeMock,
  computeXyGraph: vi.fn(),
  computeGroupedGraph: vi.fn(),
  computeVolcanoGraph: vi.fn(),
  computeContingencyGraph: vi.fn(),
  computeSurvivalGraph: vi.fn(),
  computePieGraph: vi.fn(),
  computeRocGraph: vi.fn(),
  computeBlandAltmanGraph: vi.fn(),
  computeNWayAnovaMeansGraph: vi.fn(),
  computeBubbleGraph: vi.fn(),
}));

vi.mock("../tables/PlotlyChart", () => ({
  default: ({ figure }: { figure?: { title?: string } }) => (
    <div data-testid="plotly-chart">{figure?.title ?? "chart"}</div>
  ),
}));

import LayoutPanelRenderer from "./LayoutPanelRenderer";
import { computeXyGraph, getXyGraphSettings } from "../api/client";

describe("LayoutPanelRenderer", () => {
  it("renders a chart on success", async () => {
    settingsMock.mockResolvedValue({ params: {} });
    computeMock.mockResolvedValue({ figure: { title: "ok", data: [], layout: {} } });

    const queryClient = new QueryClient();
    render(
      <QueryClientProvider client={queryClient}>
        <LayoutPanelRenderer tableId={7} family="column" />
      </QueryClientProvider>,
    );

    await waitFor(() => expect(screen.getByTestId("plotly-chart")).toBeInTheDocument());
    expect(screen.getByTestId("plotly-chart")).toHaveTextContent("ok");
  });

  it("renders a non-column panel on success", async () => {
    vi.mocked(getXyGraphSettings).mockResolvedValue({ params: {} });
    vi.mocked(computeXyGraph).mockResolvedValue({
      figure: { title: "xy-ok", data: [], layout: {} },
    });

    const queryClient = new QueryClient();
    render(
      <QueryClientProvider client={queryClient}>
        <LayoutPanelRenderer tableId={9} family="xy" />
      </QueryClientProvider>,
    );

    await waitFor(() => expect(screen.getByTestId("plotly-chart")).toBeInTheDocument());
    expect(screen.getByTestId("plotly-chart")).toHaveTextContent("xy-ok");
  });

  it("shows an error for an unsupported family", async () => {
    const queryClient = new QueryClient();
    render(
      <QueryClientProvider client={queryClient}>
        <LayoutPanelRenderer tableId={7} family="unknown" />
      </QueryClientProvider>,
    );

    await waitFor(() => expect(screen.getByText(/unsupported graph family/i)).toBeInTheDocument());
  });
});
