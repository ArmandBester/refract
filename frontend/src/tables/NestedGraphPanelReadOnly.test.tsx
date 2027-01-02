import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../api/client", () => ({
  computeNested: vi.fn((_id, params) =>
    Promise.resolve({
      fixed_effects: [],
      group_summaries: [],
      params: params ?? {},
    }),
  ),
}));

import NestedGraphPanel from "./NestedGraphPanel";

describe("NestedGraphPanel read-only", () => {
  it("hides controls when read-only and shows them otherwise", async () => {
    const qc1 = new QueryClient();
    const { container: c1 } = render(
      <QueryClientProvider client={qc1}>
        <NestedGraphPanel tableId={1} revision={0} readOnly={true} />
      </QueryClientProvider>,
    );
    await new Promise((r) => setTimeout(r, 200));
    expect(c1.querySelector("form")).toBeNull();

    const qc2 = new QueryClient();
    const { container: c2 } = render(
      <QueryClientProvider client={qc2}>
        <NestedGraphPanel tableId={1} revision={0} readOnly={false} />
      </QueryClientProvider>,
    );
    await new Promise((r) => setTimeout(r, 200));
    expect(c2.querySelector("form")).not.toBeNull();
  });
});