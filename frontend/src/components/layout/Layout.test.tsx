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
  setToken: (token: string, user: unknown) => {
    localStorage.setItem("resolve_token", token);
    localStorage.setItem("resolve_user", JSON.stringify(user));
  },
  clearAuth: () => {
    localStorage.removeItem("resolve_token");
    localStorage.removeItem("resolve_user");
  },
  setLogoutHandler: vi.fn(),
}));

import { Layout } from "./Layout";
import { AuthProvider } from "@/context/AuthContext";

const userFixture = {
  id: 10,
  email: "new@example.com",
  full_name: "New User",
  is_platform_admin: false,
  is_active: true,
  date_joined: "2026-01-01T00:00:00Z",
  organization_ids: [],
};

function renderLayout(memberships: Array<{ id: number; user_membership_role: string }>) {
  localStorage.setItem("resolve_token", "test-token");
  localStorage.setItem("resolve_user", JSON.stringify(userFixture));
  apiMock.get.mockImplementation((url: string) => {
    if (url === "/api/organizations/memberships/") {
      return Promise.resolve({ data: { results: memberships } });
    }
    if (url === "/api/notifications/") {
      return Promise.resolve({ data: { results: [] } });
    }
    return Promise.reject(new Error(`Unexpected URL: ${url}`));
  });

  return renderWithProviders(
    <AuthProvider>
      <Routes>
        <Route path="/" element={<Layout />}>
          <Route index element={<div>Dashboard content</div>} />
          <Route path="organizations" element={<div>Organization setup page</div>} />
        </Route>
        <Route path="/portal/tickets" element={<div>Portal tickets page</div>} />
      </Routes>
    </AuthProvider>,
    { route: "/" },
  );
}

describe("Layout access guard", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.clearAllMocks();
  });

  it("sends accounts with no organization to organization setup instead of the dashboard", async () => {
    renderLayout([]);

    expect(await screen.findByText("Organization setup page")).toBeInTheDocument();
    expect(screen.queryByText("Dashboard content")).not.toBeInTheDocument();
  });

  it("sends customer-only accounts to the customer portal", async () => {
    renderLayout([{ id: 1, user_membership_role: "customer" }]);

    expect(await screen.findByText("Portal tickets page")).toBeInTheDocument();
    expect(screen.queryByText("Dashboard content")).not.toBeInTheDocument();
  });

  it("renders the dashboard for staff accounts", async () => {
    renderLayout([{ id: 1, user_membership_role: "owner" }]);

    expect(await screen.findByText("Dashboard content")).toBeInTheDocument();
  });
});
