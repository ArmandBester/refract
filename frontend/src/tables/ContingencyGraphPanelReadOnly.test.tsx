import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../api/client", () => ({
  getContingencyGraphSettings: vi.fn().mockResolvedValue({ params: null }),
  computeContingencyGraph: vi.fn((_id, params) => Promise.resolve({ figure: { data: [], layout: {} }, params: params ?? {}, brackets: [], notes: [], columns: [] })),
  saveContingencyGraphSettings: vi.fn(),
  exportContingencyGraph: vi.fn(),
}));

import ContingencyGraphPanel from "./ContingencyGraphPanel";

describe("ContingencyGraphPanel read-only", () => {
  it("renders no form", async () => {
    const qc = new QueryClient();
    const { container } = render(
      <QueryClientProvider client={qc}>
        <ContingencyGraphPanel tableId={1} revision={0} readOnly={true} rowCount={0} columnTitles={[]} />
      </QueryClientProvider>,
    );
    await new Promise((r) => setTimeout(r, 200));
    expect(container.querySelector("form")).toBeNull();
  });
});
