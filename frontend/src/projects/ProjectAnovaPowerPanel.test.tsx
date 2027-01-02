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
  computePowerAnova: vi.fn().mockResolvedValue({
    solved_for: "n",
    groups: 3,
    effect_size: 0.5,
    alpha: 0.05,
    n: 20.3,
    power: 0.8,
    df_between: 2,
    df_within: 57.9,
    ncp: 15.23,
    critical_value: 3.16,
    checks: [],
    summary: "summary text",
  }),
}));

import { computePowerAnova } from "../api/client";
import ProjectAnovaPowerPanel from "./ProjectAnovaPowerPanel";

describe("ProjectAnovaPowerPanel", () => {
  it("computes power and shows result", async () => {
    const queryClient = new QueryClient();
    render(
      <QueryClientProvider client={queryClient}>
        <ProjectAnovaPowerPanel projectId={1} />
      </QueryClientProvider>,
    );
    const form = screen.getByRole("button", { name: /compute/i }).closest("form")!;
    fireEvent.submit(form);
    await waitFor(() => expect(screen.getByText(/required n per group/i)).toBeInTheDocument());
    expect(computePowerAnova).toHaveBeenCalled();
  });

  it("shows an error when computation fails", async () => {
    vi.mocked(computePowerAnova).mockRejectedValueOnce(new Error("boom"));
    const queryClient = new QueryClient();
    render(
      <QueryClientProvider client={queryClient}>
        <ProjectAnovaPowerPanel projectId={1} />
      </QueryClientProvider>,
    );
    const form = screen.getByRole("button", { name: /compute/i }).closest("form")!;
    fireEvent.submit(form);
    await waitFor(() => expect(screen.getByText(/could not compute/i)).toBeInTheDocument());
  });
});
