import { describe, it, expect, vi, beforeEach } from "vitest";
import { screen } from "@testing-library/react";
import { Routes, Route } from "react-router-dom";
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

import { PortalTicketDetail } from "./ticket-detail";

const ticket = {
  id: 2,
  reference: "DEMO-0002",
  subject: "Cannot log in to the customer portal",
  status: "open",
  priority: "urgent",
  created_at: "2026-12-16T17:01:00Z",
  resolved_at: null,
};

describe("PortalTicketDetail", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    apiMock.get.mockImplementation((url: string) => {
      if (url === "/api/tickets/2/") {
        return Promise.resolve({ data: ticket });
      }
      if (url === "/api/tickets/2/messages/") {
        return Promise.resolve({
          data: {
            results: [
              {
                id: 1,
                body: "Public reply visible to the customer.",
                message_type: "public",
                is_internal: false,
                created_at: "2026-12-16T18:00:00Z",
                author: { full_name: "Alex Agent" },
              },
              {
                id: 2,
                body: "SECRET internal note about escalation.",
                message_type: "internal",
                is_internal: true,
                created_at: "2026-12-16T18:05:00Z",
                author: { full_name: "Alex Agent" },
              },
            ],
          },
        });
      }
      return Promise.reject(new Error(`Unexpected URL: ${url}`));
    });
  });

  it("renders the ticket and public replies", async () => {
    renderWithProviders(
      <Routes>
        <Route path="/portal/tickets/:ticketId" element={<PortalTicketDetail />} />
      </Routes>,
      { route: "/portal/tickets/2" },
    );

    expect(await screen.findByText("Cannot log in to the customer portal")).toBeInTheDocument();
    expect(
      await screen.findByText("Public reply visible to the customer."),
    ).toBeInTheDocument();
  });

  it("never renders internal notes in the customer portal", async () => {
    renderWithProviders(
      <Routes>
        <Route path="/portal/tickets/:ticketId" element={<PortalTicketDetail />} />
      </Routes>,
      { route: "/portal/tickets/2" },
    );

    expect(await screen.findByText("Public reply visible to the customer.")).toBeInTheDocument();
    expect(screen.queryByText(/SECRET internal note/)).not.toBeInTheDocument();
    expect(screen.queryByText(/INTERNAL NOTE/i)).not.toBeInTheDocument();
  });
});
