import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../api/client", () => ({
  getBlandAltmanGraphSettings: vi.fn().mockResolvedValue({ params: null }),
  computeBlandAltmanGraph: vi.fn((_id, params) => Promise.resolve({ figure: { data: [], layout: {} }, params: params ?? {}, brackets: [], notes: [], columns: [] })),
  saveBlandAltmanGraphSettings: vi.fn(),
  exportBlandAltmanGraph: vi.fn(),
}));

import BlandAltmanGraphPanel from "./BlandAltmanGraphPanel";

describe("BlandAltmanGraphPanel read-only", () => {
  it("renders no form", async () => {
    const qc = new QueryClient();
    const { container } = render(
      <QueryClientProvider client={qc}>
        <BlandAltmanGraphPanel tableId={1} revision={0} readOnly={true} />
      </QueryClientProvider>,
    );
    await new Promise((r) => setTimeout(r, 200));
    expect(container.querySelector("form")).toBeNull();
  });
});
