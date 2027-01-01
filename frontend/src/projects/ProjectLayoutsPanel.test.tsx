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
  listLayouts: vi.fn(),
  createLayout: vi.fn(),
  deleteLayout: vi.fn(),
  updateLayout: vi.fn(),
  listTables: vi.fn().mockResolvedValue([]),
}));

vi.mock("./LayoutPanelRenderer", () => ({
  default: ({ tableId, family }: { tableId: number; family: string }) => (
    <span data-testid="panel-renderer">
      {family}#{tableId}
    </span>
  ),
}));

import {
  createLayout,
  listLayouts,
  listTables,
} from "../api/client";

import ProjectLayoutsPanel from "./ProjectLayoutsPanel";

describe("ProjectLayoutsPanel", () => {
  it("creates a layout and shows it", async () => {
    vi.mocked(listLayouts)
      .mockResolvedValueOnce([])
      .mockResolvedValue([
        {
          id: 1,
          project_id: 1,
          name: "My layout",
          spec: { rows: 2, columns: 2, panels: [] },
          created_at: "",
          updated_at: "",
        },
      ]);
    vi.mocked(createLayout).mockResolvedValue({
      id: 1,
      project_id: 1,
      name: "My layout",
      spec: { rows: 2, columns: 2, panels: [] },
      created_at: "",
      updated_at: "",
    });
    vi.mocked(listTables).mockResolvedValue([]);

    const queryClient = new QueryClient();
    render(
      <MemoryRouter>
        <QueryClientProvider client={queryClient}>
          <ProjectLayoutsPanel projectId={1} />
        </QueryClientProvider>
      </MemoryRouter>,
    );

    fireEvent.change(screen.getByLabelText(/name/i), { target: { value: "My layout" } });
    fireEvent.click(screen.getByRole("button", { name: /create layout/i }));

    await waitFor(() => expect(screen.getByText("My layout")).toBeInTheDocument());
    expect(createLayout).toHaveBeenCalledWith(1, {
      name: "My layout",
      spec: { rows: 2, columns: 2, panels: [] },
    });
  });

  it("renders an existing layout with its panels", async () => {
    vi.mocked(listLayouts).mockResolvedValue([
      {
        id: 2,
        project_id: 1,
        name: "Existing",
        spec: {
          rows: 1,
          columns: 1,
          panels: [
            {
              row: 0,
              col: 0,
              rowspan: 1,
              colspan: 1,
              table_id: 5,
              graph_family: "column",
            },
          ],
        },
        created_at: "",
        updated_at: "",
      },
    ]);
    vi.mocked(listTables).mockResolvedValue([]);

    const queryClient = new QueryClient();
    render(
      <MemoryRouter>
        <QueryClientProvider client={queryClient}>
          <ProjectLayoutsPanel projectId={1} />
        </QueryClientProvider>
      </MemoryRouter>,
    );

    await waitFor(() => expect(screen.getByText("Existing")).toBeInTheDocument());
    expect(screen.getByTestId("panel-renderer")).toHaveTextContent("column#5");
  });
});
