import { describe, it, expect, vi, beforeEach } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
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

import { PortalLogin } from "./login";
import { AuthProvider } from "@/context/AuthContext";

const userFixture = {
  id: 5,
  email: "customer@demo.resolve.local",
  full_name: "Casey Customer",
  is_platform_admin: false,
  is_active: true,
  date_joined: "2026-01-01T00:00:00Z",
  organization_ids: [1],
};

function renderPortalLogin() {
  return renderWithProviders(
    <AuthProvider>
      <Routes>
        <Route path="/portal/login" element={<PortalLogin />} />
        <Route path="/portal/tickets" element={<div>Portal tickets page</div>} />
        <Route path="/dashboard" element={<div>Dashboard page</div>} />
      </Routes>
    </AuthProvider>,
    { route: "/portal/login" },
  );
}

function mockMembershipRole(role: string) {
  apiMock.get.mockImplementation((url: string) => {
    if (url === "/api/organizations/memberships/") {
      return Promise.resolve({
        data: { results: [{ id: 1, name: "Demo Corporation", user_membership_role: role }] },
      });
    }
    return Promise.reject(new Error(`Unexpected URL: ${url}`));
  });
}

describe("PortalLogin", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.clearAllMocks();
  });

  it("sends customers to the portal tickets page", async () => {
    const user = userEvent.setup();
    mockMembershipRole("customer");
    apiMock.post.mockResolvedValue({
      data: { token: "customer-token", user: userFixture },
    });

    renderPortalLogin();

    await user.type(screen.getByLabelText("Email address"), "customer@demo.resolve.local");
    await user.type(screen.getByLabelText("Password"), "DemoPass123!");
    await user.click(screen.getByRole("button", { name: /sign in/i }));

    await waitFor(() => {
      expect(screen.getByText("Portal tickets page")).toBeInTheDocument();
    });
  });

  it("sends staff credentials to the staff dashboard", async () => {
    const user = userEvent.setup();
    mockMembershipRole("owner");
    apiMock.post.mockResolvedValue({
      data: {
        token: "staff-token",
        user: {
          ...userFixture,
          id: 1,
          email: "owner@demo.resolve.local",
          full_name: "Demo Owner",
        },
      },
    });

    renderPortalLogin();

    await user.type(screen.getByLabelText("Email address"), "owner@demo.resolve.local");
    await user.type(screen.getByLabelText("Password"), "DemoPass123!");
    await user.click(screen.getByRole("button", { name: /sign in/i }));

    await waitFor(() => {
      expect(screen.getByText("Dashboard page")).toBeInTheDocument();
    });
    expect(screen.queryByText("Portal tickets page")).not.toBeInTheDocument();
  });
});
