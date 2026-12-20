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

import { LoginPage } from "./login";
import { AuthProvider } from "@/context/AuthContext";

const userFixture = {
  id: 1,
  email: "owner@demo.resolve.local",
  full_name: "Demo Owner",
  is_platform_admin: false,
  is_active: true,
  date_joined: "2026-01-01T00:00:00Z",
  organization_ids: [1],
};

function renderLogin() {
  return renderWithProviders(
    <AuthProvider>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/dashboard" element={<div>Dashboard page</div>} />
        <Route path="/portal/tickets" element={<div>Portal tickets page</div>} />
      </Routes>
    </AuthProvider>,
    { route: "/login" },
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

describe("LoginPage", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.clearAllMocks();
    mockMembershipRole("owner");
  });

  it("renders the sign-in form", () => {
    renderLogin();
    expect(screen.getByText("Sign in to Resolve")).toBeInTheDocument();
    expect(screen.getByLabelText("Email address")).toBeInTheDocument();
    expect(screen.getByLabelText("Password")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /sign in/i })).toBeInTheDocument();
  });

  it("links customers to the customer portal sign-in and registration pages", () => {
    renderLogin();
    expect(screen.getByRole("link", { name: "Customer sign in" })).toHaveAttribute(
      "href",
      "/portal/login",
    );
    expect(
      screen.getByRole("link", { name: "Create a customer account" }),
    ).toHaveAttribute("href", "/portal/register");
  });

  it("sends staff credentials to the staff dashboard", async () => {
    const user = userEvent.setup();
    apiMock.post.mockResolvedValue({
      data: { token: "test-token", user: userFixture },
    });

    renderLogin();

    await user.type(screen.getByLabelText("Email address"), "owner@demo.resolve.local");
    await user.type(screen.getByLabelText("Password"), "DemoPass123!");
    await user.click(screen.getByRole("button", { name: /sign in/i }));

    await waitFor(() => {
      expect(apiMock.post).toHaveBeenCalledWith("/api/auth/login/", {
        email: "owner@demo.resolve.local",
        password: "DemoPass123!",
      });
    });

    await waitFor(() => {
      expect(screen.getByText("Dashboard page")).toBeInTheDocument();
    });
    expect(localStorage.getItem("resolve_token")).toBe("test-token");
  });

  it("sends customer accounts to the portal instead of the staff dashboard", async () => {
    const user = userEvent.setup();
    mockMembershipRole("customer");
    apiMock.post.mockResolvedValue({
      data: {
        token: "customer-token",
        user: {
          ...userFixture,
          id: 5,
          email: "customer@demo.resolve.local",
          full_name: "Casey Customer",
        },
      },
    });

    renderLogin();

    await user.type(screen.getByLabelText("Email address"), "customer@demo.resolve.local");
    await user.type(screen.getByLabelText("Password"), "DemoPass123!");
    await user.click(screen.getByRole("button", { name: /sign in/i }));

    await waitFor(() => {
      expect(screen.getByText("Portal tickets page")).toBeInTheDocument();
    });
    expect(screen.queryByText("Dashboard page")).not.toBeInTheDocument();
  });

  it("sends accounts without an organization to organization setup", async () => {
    const user = userEvent.setup();
    apiMock.get.mockImplementation((url: string) => {
      if (url === "/api/organizations/memberships/") {
        return Promise.resolve({ data: { results: [] } });
      }
      return Promise.reject(new Error(`Unexpected URL: ${url}`));
    });
    apiMock.post.mockResolvedValue({
      data: {
        token: "new-token",
        user: { ...userFixture, id: 10, email: "new@example.com", full_name: "New User" },
      },
    });

    renderWithProviders(
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/organizations" element={<div>Organization setup page</div>} />
        </Routes>
      </AuthProvider>,
      { route: "/login" },
    );

    await user.type(screen.getByLabelText("Email address"), "new@example.com");
    await user.type(screen.getByLabelText("Password"), "DemoPass123!");
    await user.click(screen.getByRole("button", { name: /sign in/i }));

    await waitFor(() => {
      expect(screen.getByText("Organization setup page")).toBeInTheDocument();
    });
  });

  it("shows an error message when credentials are rejected", async () => {
    const user = userEvent.setup();
    apiMock.post.mockRejectedValue({ response: { status: 400, data: {} } });

    renderLogin();

    await user.type(screen.getByLabelText("Email address"), "wrong@example.com");
    await user.type(screen.getByLabelText("Password"), "bad-password");
    await user.click(screen.getByRole("button", { name: /sign in/i }));

    await waitFor(() => {
      expect(screen.getByText("Invalid email or password.")).toBeInTheDocument();
    });
    expect(localStorage.getItem("resolve_token")).toBeNull();
  });
});
