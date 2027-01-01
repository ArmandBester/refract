import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

const { getSettings, compute } = vi.hoisted(() => ({
  getSettings: vi.fn().mockResolvedValue({ params: null }),
  compute: vi.fn().mockResolvedValue({ figure: { data: [], layout: {} }, brackets: [], notes: [], columns: [] }),
}));

vi.mock("../api/client", () => ({
  getColumnGraphSettings: getSettings,
  computeColumnGraph: compute,
  saveColumnGraphSettings: vi.fn(),
  exportColumnGraph: vi.fn(),
}));

import GraphPanel from "./GraphPanel";

describe("GraphPanel read-only", () => {
  it("renders no form", async () => {
    const queryClient = new QueryClient();
    const { container } = render(
      <QueryClientProvider client={queryClient}>
        <GraphPanel tableId={1} revision={0} readOnly={true} />
      </QueryClientProvider>,
    );
    await waitFor(() => expect(container.querySelector("form")).toBeNull());
    expect(container.querySelector("form")).toBeNull();
  });
});
