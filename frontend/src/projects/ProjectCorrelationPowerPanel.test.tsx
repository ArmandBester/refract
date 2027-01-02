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
  computePowerCorrelation: vi.fn().mockResolvedValue({
    solved_for: "n",
    alternative: "two_sided",
    effect_size: 0.3,
    alpha: 0.05,
    n: 84.07,
    power: 0.8,
    critical_value: 0.21,
    checks: [],
    summary: "summary text",
  }),
}));

import { computePowerCorrelation } from "../api/client";
import ProjectCorrelationPowerPanel from "./ProjectCorrelationPowerPanel";

describe("ProjectCorrelationPowerPanel", () => {
  it("computes power and shows result", async () => {
    const queryClient = new QueryClient();
    render(
      <QueryClientProvider client={queryClient}>
        <ProjectCorrelationPowerPanel projectId={1} />
      </QueryClientProvider>,
    );
    const form = screen.getByRole("button", { name: /compute/i }).closest("form")!;
    fireEvent.submit(form);
    await waitFor(() => expect(screen.getByText(/required n/i)).toBeInTheDocument());
    expect(computePowerCorrelation).toHaveBeenCalled();
  });

  it("shows an error when computation fails", async () => {
    vi.mocked(computePowerCorrelation).mockRejectedValueOnce(new Error("boom"));
    const queryClient = new QueryClient();
    render(
      <QueryClientProvider client={queryClient}>
        <ProjectCorrelationPowerPanel projectId={1} />
      </QueryClientProvider>,
    );
    const form = screen.getByRole("button", { name: /compute/i }).closest("form")!;
    fireEvent.submit(form);
    await waitFor(() => expect(screen.getByText(/could not compute/i)).toBeInTheDocument());
  });
});
