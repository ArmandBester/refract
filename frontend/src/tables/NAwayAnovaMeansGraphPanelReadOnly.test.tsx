import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../api/client", () => ({
  getNWayAnovaMeansGraphSettings: vi.fn().mockResolvedValue({ params: null }),
  computeNWayAnovaMeansGraph: vi.fn((_id, params) => Promise.resolve({ figure: { data: [], layout: {} }, params: params ?? {}, brackets: [], notes: [], columns: [] })),
  saveNWayAnovaMeansGraphSettings: vi.fn(),
  exportNWayAnovaMeansGraph: vi.fn(),
}));

import NAwayAnovaMeansGraphPanel from "./NAwayAnovaMeansGraphPanel";

describe("NAwayAnovaMeansGraphPanel read-only", () => {
  it("renders no form", async () => {
    const qc = new QueryClient();
    const { container } = render(
      <QueryClientProvider client={qc}>
        <NAwayAnovaMeansGraphPanel tableId={1} revision={0} readOnly={true} columns={[]} />
      </QueryClientProvider>,
    );
    await new Promise((r) => setTimeout(r, 200));
    expect(container.querySelector("form")).toBeNull();
  });
});
