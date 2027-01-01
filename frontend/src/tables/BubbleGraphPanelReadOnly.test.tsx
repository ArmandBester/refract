import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../api/client", () => ({
  getBubbleGraphSettings: vi.fn().mockResolvedValue({ params: null }),
  computeBubbleGraph: vi.fn((_id, params) => Promise.resolve({ figure: { data: [], layout: {} }, params: params ?? {}, brackets: [], notes: [], columns: [] })),
  saveBubbleGraphSettings: vi.fn(),
  exportBubbleGraph: vi.fn(),
}));

import BubbleGraphPanel from "./BubbleGraphPanel";

describe("BubbleGraphPanel read-only", () => {
  it("renders no form", async () => {
    const qc = new QueryClient();
    const { container } = render(
      <QueryClientProvider client={qc}>
        <BubbleGraphPanel tableId={1} revision={0} readOnly={true} columns={[]} />
      </QueryClientProvider>,
    );
    await new Promise((r) => setTimeout(r, 200));
    expect(container.querySelector("form")).toBeNull();
  });
});
