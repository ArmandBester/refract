import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../api/client", () => ({
  getSurvivalGraphSettings: vi.fn().mockResolvedValue({ params: null }),
  computeSurvivalGraph: vi.fn((_id, params) => Promise.resolve({ figure: { data: [], layout: {} }, params: params ?? {}, brackets: [], notes: [], columns: [] })),
  saveSurvivalGraphSettings: vi.fn(),
  exportSurvivalGraph: vi.fn(),
}));

import SurvivalGraphPanel from "./SurvivalGraphPanel";

describe("SurvivalGraphPanel read-only", () => {
  it("renders no form", async () => {
    const qc = new QueryClient();
    const { container } = render(
      <QueryClientProvider client={qc}>
        <SurvivalGraphPanel tableId={1} revision={0} readOnly={true} />
      </QueryClientProvider>,
    );
    await new Promise((r) => setTimeout(r, 200));
    expect(container.querySelector("form")).toBeNull();
  });
});
