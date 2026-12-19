import { describe, it, expect, vi, beforeEach } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { renderWithProviders } from "@/test/helpers";

const { apiMock } = vi.hoisted(() => ({
  apiMock: {
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
    delete: vi.fn(),
  },
}));

vi.mock("@/lib/api", () => ({
  api: apiMock,
  default: apiMock,
  getToken: () => localStorage.getItem("resolve_token"),
  setToken: vi.fn(),
  clearAuth: vi.fn(),
  setLogoutHandler: vi.fn(),
}));

import { TicketsPage } from "./tickets";

const ticket = {
  id: 1,
  reference: "DEMO-0001",
  subject: "Feature request: export ticket history",
  status: "new",
  priority: "low",
  customer: { name: "Casey Customer" },
  team: null,
  assigned_agent: null,
  updated_at: new Date().toISOString(),
};

describe("TicketsPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders tickets returned by the API", async () => {
    apiMock.get.mockResolvedValue({ data: { count: 1, results: [ticket], next: null } });

    renderWithProviders(<TicketsPage />, { route: "/tickets" });

    expect(await screen.findByText("DEMO-0001")).toBeInTheDocument();
    expect(screen.getByText("Feature request: export ticket history")).toBeInTheDocument();
    expect(screen.getByText("Casey Customer")).toBeInTheDocument();
    expect(screen.getByText(/1 tickets/)).toBeInTheDocument();
    expect(apiMock.get).toHaveBeenCalledWith("/api/tickets/", { params: { page: "1" } });
  });

  it("shows an empty state when there are no tickets", async () => {
    apiMock.get.mockResolvedValue({ data: { count: 0, results: [], next: null } });

    renderWithProviders(<TicketsPage />, { route: "/tickets" });

    expect(await screen.findByText("No tickets found")).toBeInTheDocument();
  });

  it("applies the status filter when a status is selected", async () => {
    apiMock.get.mockResolvedValue({ data: { count: 0, results: [], next: null } });

    const user = userEvent.setup();
    renderWithProviders(<TicketsPage />, { route: "/tickets" });
    await screen.findByText("No tickets found");

    const statusTrigger = screen.getAllByRole("combobox")[0];
    await user.click(statusTrigger);
    await user.click(await screen.findByRole("option", { name: "Open" }));

    await waitFor(() => {
      expect(apiMock.get).toHaveBeenCalledWith("/api/tickets/", {
        params: { status: "open", page: "1" },
      });
    });
  });
});
