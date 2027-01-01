import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

vi.mock("../api/client", () => ({
  previewTableImport: vi.fn(),
  importTableFile: vi.fn(),
}));

import ImportWizard from "./ImportWizard";

describe("ImportWizard", () => {
  it("renders the file input and disabled import button", () => {
    const queryClient = new QueryClient();
    render(
      <MemoryRouter>
        <QueryClientProvider client={queryClient}>
          <ImportWizard projectId={1} />
        </QueryClientProvider>
      </MemoryRouter>,
    );
    expect(screen.getByLabelText(/file/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /import table/i })).toBeDisabled();
  });
});