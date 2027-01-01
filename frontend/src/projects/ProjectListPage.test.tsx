import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

vi.mock("../api/client", () => ({
  ApiError: class ApiError extends Error {
    status: number;
    constructor(status: number, message: string) {
      super(message);
      this.status = status;
    }
  },
  listProjects: vi.fn().mockResolvedValue([]),
  createProject: vi.fn(),
  importProjectBundle: vi.fn(),
}));

import { ApiError, importProjectBundle } from "../api/client";

import ProjectListPage from "./ProjectListPage";

describe("ProjectListPage", () => {
  it("shows an error when import fails", async () => {
    vi.mocked(importProjectBundle).mockRejectedValue(new ApiError(400, "bad bundle"));
    const queryClient = new QueryClient();
    render(
      <MemoryRouter>
        <QueryClientProvider client={queryClient}>
          <ProjectListPage />
        </QueryClientProvider>
      </MemoryRouter>,
    );
    const file = new File(["x"], "bundle.zip", { type: "application/zip" });
    const input = document.querySelector('input[type="file"]') as HTMLInputElement;
    fireEvent.change(input, { target: { files: [file] } });
    fireEvent.click(screen.getByRole("button", { name: /import bundle/i }));
    await waitFor(() => expect(screen.getByText(/bad bundle/i)).toBeInTheDocument());
  });

  it("renders the bundle import control", () => {
    const queryClient = new QueryClient();
    render(
      <MemoryRouter>
        <QueryClientProvider client={queryClient}>
          <ProjectListPage />
        </QueryClientProvider>
      </MemoryRouter>,
    );
    expect(screen.getByRole("heading", { name: /import bundle/i })).toBeInTheDocument();
    expect(document.querySelector('input[type="file"]')).toBeInTheDocument();
  });
});