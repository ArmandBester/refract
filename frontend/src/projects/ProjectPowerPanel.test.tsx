import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("../api/client", () => ({
  ApiError: class ApiError extends Error {
    status: number;
    constructor(status: number, message: string) {
      super(message);
      this.status = status;
    }
  },
  computePowerTTest: vi.fn().mockResolvedValue({
    solved_for: "n",
    test_type: "two_sample",
    alternative: "two_sided",
    alpha: 0.05,
    effect_size: 0.5,
    n: 63.77,
    power: 0.8,
    df: 125.53,
    ncp: 2.82,
    critical_value: 1.98,
    notes: [],
    checks: [],
    summary: "summary text",
  }),
}));

import { computePowerTTest } from "../api/client";
import ProjectPowerPanel from "./ProjectPowerPanel";

describe("ProjectPowerPanel", () => {
  it("computes power and shows result", async () => {
    const queryClient = new QueryClient();
    render(
      <QueryClientProvider client={queryClient}>
        <ProjectPowerPanel projectId={1} />
      </QueryClientProvider>,
    );
    const form = screen.getByRole("button", { name: /compute/i }).closest("form")!;
    fireEvent.submit(form);
    await waitFor(() => expect(screen.getByText(/required n per group/i)).toBeInTheDocument());
  });

  it("shows an error when computation fails", async () => {
    vi.mocked(computePowerTTest).mockRejectedValueOnce(new Error("boom"));
    const queryClient = new QueryClient();
    render(
      <QueryClientProvider client={queryClient}>
        <ProjectPowerPanel projectId={1} />
      </QueryClientProvider>,
    );
    const form = screen.getByRole("button", { name: /compute/i }).closest("form")!;
    fireEvent.submit(form);
    await waitFor(() => expect(screen.getByText(/could not compute/i)).toBeInTheDocument());
  });
});
