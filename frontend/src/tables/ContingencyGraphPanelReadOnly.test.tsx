import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../api/client", () => ({
  getContingencyGraphSettings: vi.fn().mockResolvedValue({ params: null }),
  computeContingencyGraph: vi.fn((_id, params) => Promise.resolve({ figure: { data: [], layout: {} }, params: params ?? {}, brackets: [], notes: [], columns: [], groups: [], series: [], items: [] })),
  saveContingencyGraphSettings: vi.fn(),
  exportContingencyGraph: vi.fn(),
}));

import ContingencyGraphPanel from "./ContingencyGraphPanel";

describe("ContingencyGraphPanel read-only", () => {
  it("hides controls when read-only and shows them otherwise", async () => {
    const qc1 = new QueryClient();
    const { container: c1 } = render(
      <QueryClientProvider client={qc1}>
        <ContingencyGraphPanel tableId={1} revision={0} rowCount={0} columnTitles={[]} readOnly={true} />
      </QueryClientProvider>,
    );
    await new Promise((r) => setTimeout(r, 200));
    expect(c1.querySelector("form")).toBeNull();

    const qc2 = new QueryClient();
    const { container: c2 } = render(
      <QueryClientProvider client={qc2}>
        <ContingencyGraphPanel tableId={1} revision={0} rowCount={0} columnTitles={[]} readOnly={false} />
      </QueryClientProvider>,
    );
    await new Promise((r) => setTimeout(r, 200));
    expect(c2.querySelector("form")).not.toBeNull();
  });
});
