import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../api/client", () => ({
  getRocGraphSettings: vi.fn().mockResolvedValue({ params: null }),
  computeRocGraph: vi.fn((_id, params) => Promise.resolve({ figure: { data: [], layout: {} }, params: params ?? {}, brackets: [], notes: [], columns: [] })),
  saveRocGraphSettings: vi.fn(),
  exportRocGraph: vi.fn(),
}));

import RocGraphPanel from "./RocGraphPanel";

describe("RocGraphPanel read-only", () => {
  it("renders no form", async () => {
    const qc = new QueryClient();
    const { container } = render(
      <QueryClientProvider client={qc}>
        <RocGraphPanel tableId={1} revision={0} readOnly={true} />
      </QueryClientProvider>,
    );
    await new Promise((r) => setTimeout(r, 200));
    expect(container.querySelector("form")).toBeNull();
  });
});
