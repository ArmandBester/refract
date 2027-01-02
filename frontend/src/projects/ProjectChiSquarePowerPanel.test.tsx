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
  computePowerChiSquare: vi.fn().mockResolvedValue({
    solved_for: "n",
    effect_size: 0.3,
    alpha: 0.05,
    df: 1,
    n: 87.21,
    power: 0.8,
    critical_value: 3.84,
    ncp: 7.85,
    notes: [],
    checks: [],
    summary: "summary text",
  }),
}));

import { computePowerChiSquare } from "../api/client";
import ProjectChiSquarePowerPanel from "./ProjectChiSquarePowerPanel";

describe("ProjectChiSquarePowerPanel", () => {
  it("computes power and shows result", async () => {
    const queryClient = new QueryClient();
    render(
      <QueryClientProvider client={queryClient}>
        <ProjectChiSquarePowerPanel projectId={1} />
      </QueryClientProvider>,
    );
    const form = screen.getByRole("button", { name: /compute/i }).closest("form")!;
    fireEvent.submit(form);
    await waitFor(() => expect(screen.getByText(/required n/i)).toBeInTheDocument());
    expect(computePowerChiSquare).toHaveBeenCalled();
  });

  it("shows an error when computation fails", async () => {
    vi.mocked(computePowerChiSquare).mockRejectedValueOnce(new Error("boom"));
    const queryClient = new QueryClient();
    render(
      <QueryClientProvider client={queryClient}>
        <ProjectChiSquarePowerPanel projectId={1} />
      </QueryClientProvider>,
    );
    const form = screen.getByRole("button", { name: /compute/i }).closest("form")!;
    fireEvent.submit(form);
    await waitFor(() => expect(screen.getByText(/could not compute/i)).toBeInTheDocument());
  });
});
