import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../api/client", () => ({
  getNWayAnovaMeansGraphSettings: vi.fn().mockResolvedValue({ params: null }),
  computeNWayAnovaMeansGraph: vi.fn((_id, params) => Promise.resolve({ figure: { data: [], layout: {} }, params: params ?? {}, brackets: [], notes: [], columns: [], groups: [], series: [], items: [] })),
  saveNWayAnovaMeansGraphSettings: vi.fn(),
  exportNWayAnovaMeansGraph: vi.fn(),
}));

import NAwayAnovaMeansGraphPanel from "./NAwayAnovaMeansGraphPanel";

describe("NAwayAnovaMeansGraphPanel read-only", () => {
  it("hides controls when read-only and shows them otherwise", async () => {
    const qc1 = new QueryClient();
    const { container: c1 } = render(
      <QueryClientProvider client={qc1}>
        <NAwayAnovaMeansGraphPanel tableId={1} revision={0} columns={[]} readOnly={true} />
      </QueryClientProvider>,
    );
    await new Promise((r) => setTimeout(r, 200));
    expect(c1.querySelector("form")).toBeNull();

    const qc2 = new QueryClient();
    const { container: c2 } = render(
      <QueryClientProvider client={qc2}>
        <NAwayAnovaMeansGraphPanel tableId={1} revision={0} columns={[]} readOnly={false} />
      </QueryClientProvider>,
    );
    await new Promise((r) => setTimeout(r, 200));
    expect(c2.querySelector("form")).not.toBeNull();
  });
});
