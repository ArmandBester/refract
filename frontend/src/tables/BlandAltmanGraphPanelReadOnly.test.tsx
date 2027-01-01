import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../api/client", () => ({
  getBlandAltmanGraphSettings: vi.fn().mockResolvedValue({ params: null }),
  computeBlandAltmanGraph: vi.fn((_id, params) => Promise.resolve({ figure: { data: [], layout: {} }, params: params ?? {}, brackets: [], notes: [], columns: [], groups: [], series: [], items: [] })),
  saveBlandAltmanGraphSettings: vi.fn(),
  exportBlandAltmanGraph: vi.fn(),
}));

import BlandAltmanGraphPanel from "./BlandAltmanGraphPanel";

describe("BlandAltmanGraphPanel read-only", () => {
  it("hides controls when read-only and shows them otherwise", async () => {
    const qc1 = new QueryClient();
    const { container: c1 } = render(
      <QueryClientProvider client={qc1}>
        <BlandAltmanGraphPanel tableId={1} revision={0} readOnly={true} />
      </QueryClientProvider>,
    );
    await new Promise((r) => setTimeout(r, 200));
    expect(c1.querySelector("form")).toBeNull();

    const qc2 = new QueryClient();
    const { container: c2 } = render(
      <QueryClientProvider client={qc2}>
        <BlandAltmanGraphPanel tableId={1} revision={0} readOnly={false} />
      </QueryClientProvider>,
    );
    await new Promise((r) => setTimeout(r, 200));
    expect(c2.querySelector("form")).not.toBeNull();
  });
});
