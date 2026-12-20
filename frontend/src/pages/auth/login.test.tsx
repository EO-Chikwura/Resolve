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

function renderLogin(route = "/login") {
  return renderWithProviders(
    <AuthProvider>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/dashboard" element={<div>Dashboard page</div>} />
        <Route path="/portal/tickets" element={<div>Portal tickets page</div>} />
        <Route path="/organizations" element={<div>Organization setup page</div>} />
      </Routes>
    </AuthProvider>,
    { route },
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

  it("prefills the email carried over from a portal switch", () => {
    renderLogin("/login?email=customer%40example.com");
    expect(screen.getByLabelText("Email address")).toHaveValue(
      "customer@example.com",
    );
    expect(screen.getByLabelText("Password")).toHaveValue("");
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

  it("sends staff credentials to the staff dashboard with the staff portal", async () => {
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
        portal: "staff",
      });
    });

    await waitFor(() => {
      expect(screen.getByText("Dashboard page")).toBeInTheDocument();
    });
    expect(localStorage.getItem("resolve_token")).toBe("test-token");
  });

  it("shows a portal mismatch without authenticating customer-only accounts", async () => {
    const user = userEvent.setup();
    apiMock.post.mockRejectedValue({
      response: {
        status: 403,
        data: {
          code: "portal_mismatch",
          detail:
            "This email is registered for the customer portal. Please sign in through the customer portal to access your account.",
          portal: "staff",
          suggested_portal: "customer",
        },
      },
    });

    renderLogin();

    await user.type(screen.getByLabelText("Email address"), "customer@example.com");
    await user.type(screen.getByLabelText("Password"), "SecretPass123!");
    await user.click(screen.getByRole("button", { name: /sign in/i }));

    await waitFor(() => {
      expect(
        screen.getByText(
          "This email is registered for the customer portal. Please sign in through the customer portal to access your account.",
        ),
      ).toBeInTheDocument();
    });
    const switchLink = screen.getByRole("link", {
      name: /go to customer sign in/i,
    });
    expect(switchLink).toHaveAttribute(
      "href",
      "/portal/login?email=customer%40example.com",
    );
    expect(switchLink.getAttribute("href")).not.toContain("SecretPass123!");
    expect(screen.queryByText("Portal tickets page")).not.toBeInTheDocument();
    expect(screen.queryByText("Dashboard page")).not.toBeInTheDocument();
    expect(localStorage.getItem("resolve_token")).toBeNull();
  });

  it("never redirects to the customer portal after a staff-portal login", async () => {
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
      expect(screen.getByText("Organization setup page")).toBeInTheDocument();
    });
    expect(screen.queryByText("Portal tickets page")).not.toBeInTheDocument();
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

    renderLogin();

    await user.type(screen.getByLabelText("Email address"), "new@example.com");
    await user.type(screen.getByLabelText("Password"), "DemoPass123!");
    await user.click(screen.getByRole("button", { name: /sign in/i }));

    await waitFor(() => {
      expect(screen.getByText("Organization setup page")).toBeInTheDocument();
    });
  });

  it("shows an error message when credentials are rejected", async () => {
    const user = userEvent.setup();
    apiMock.post.mockRejectedValue({
      response: {
        status: 401,
        data: { detail: "Invalid email or password." },
      },
    });

    renderLogin();

    await user.type(screen.getByLabelText("Email address"), "wrong@example.com");
    await user.type(screen.getByLabelText("Password"), "bad-password");
    await user.click(screen.getByRole("button", { name: /sign in/i }));

    await waitFor(() => {
      expect(screen.getByText("Invalid email or password.")).toBeInTheDocument();
    });
    expect(localStorage.getItem("resolve_token")).toBeNull();
    expect(screen.queryByRole("link", { name: /go to/i })).not.toBeInTheDocument();
  });

  it("shows a network error and re-enables the form when the server is unreachable", async () => {
    const user = userEvent.setup();
    apiMock.post.mockRejectedValue(new Error("Network Error"));

    renderLogin();

    await user.type(screen.getByLabelText("Email address"), "owner@demo.resolve.local");
    await user.type(screen.getByLabelText("Password"), "DemoPass123!");
    await user.click(screen.getByRole("button", { name: /sign in/i }));

    await waitFor(() => {
      expect(
        screen.getByText(
          "Unable to connect to the server. Please check your connection and try again.",
        ),
      ).toBeInTheDocument();
    });
    expect(screen.getByRole("button", { name: /sign in/i })).toBeEnabled();
  });

  it("disables the submit button while signing in", async () => {
    const user = userEvent.setup();
    let resolveRequest: (value: unknown) => void = () => {};
    apiMock.post.mockReturnValue(
      new Promise((resolve) => {
        resolveRequest = resolve;
      }),
    );

    renderLogin();

    await user.type(screen.getByLabelText("Email address"), "owner@demo.resolve.local");
    await user.type(screen.getByLabelText("Password"), "DemoPass123!");
    await user.click(screen.getByRole("button", { name: /sign in/i }));

    const pendingButton = screen.getByRole("button", { name: /signing in/i });
    expect(pendingButton).toBeDisabled();

    resolveRequest({
      data: { token: "test-token", user: userFixture },
    });

    await waitFor(() => {
      expect(screen.getByText("Dashboard page")).toBeInTheDocument();
    });
  });
});
