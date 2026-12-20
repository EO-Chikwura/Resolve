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

function renderPortalLogin(route = "/portal/login") {
  return renderWithProviders(
    <AuthProvider>
      <Routes>
        <Route path="/portal/login" element={<PortalLogin />} />
        <Route path="/portal/tickets" element={<div>Portal tickets page</div>} />
        <Route path="/dashboard" element={<div>Dashboard page</div>} />
        <Route path="/login" element={<div>Staff login page</div>} />
      </Routes>
    </AuthProvider>,
    { route },
  );
}

describe("PortalLogin", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.clearAllMocks();
  });

  it("prefills the email carried over from a portal switch", () => {
    renderPortalLogin("/portal/login?email=owner%40example.com");
    expect(screen.getByLabelText("Email address")).toHaveValue(
      "owner@example.com",
    );
    expect(screen.getByLabelText("Password")).toHaveValue("");
  });

  it("sends customers to the portal tickets page with the customer portal", async () => {
    const user = userEvent.setup();
    apiMock.post.mockResolvedValue({
      data: { token: "customer-token", user: userFixture },
    });

    renderPortalLogin();

    await user.type(screen.getByLabelText("Email address"), "customer@demo.resolve.local");
    await user.type(screen.getByLabelText("Password"), "DemoPass123!");
    await user.click(screen.getByRole("button", { name: /sign in/i }));

    await waitFor(() => {
      expect(apiMock.post).toHaveBeenCalledWith("/api/auth/login/", {
        email: "customer@demo.resolve.local",
        password: "DemoPass123!",
        portal: "customer",
      });
    });

    await waitFor(() => {
      expect(screen.getByText("Portal tickets page")).toBeInTheDocument();
    });
  });

  it("shows a portal mismatch for staff-only accounts without authenticating", async () => {
    const user = userEvent.setup();
    apiMock.post.mockRejectedValue({
      response: {
        status: 403,
        data: {
          code: "portal_mismatch",
          detail:
            "This email is registered for the staff portal. Please sign in through the staff portal to access your account.",
          portal: "customer",
          suggested_portal: "staff",
        },
      },
    });

    renderPortalLogin();

    await user.type(screen.getByLabelText("Email address"), "owner@example.com");
    await user.type(screen.getByLabelText("Password"), "SecretPass123!");
    await user.click(screen.getByRole("button", { name: /sign in/i }));

    await waitFor(() => {
      expect(
        screen.getByText(
          "This email is registered for the staff portal. Please sign in through the staff portal to access your account.",
        ),
      ).toBeInTheDocument();
    });
    const switchLink = screen.getByRole("link", {
      name: /go to staff sign in/i,
    });
    expect(switchLink).toHaveAttribute(
      "href",
      "/login?email=owner%40example.com",
    );
    expect(switchLink.getAttribute("href")).not.toContain("SecretPass123!");
    expect(screen.queryByText("Dashboard page")).not.toBeInTheDocument();
    expect(screen.queryByText("Portal tickets page")).not.toBeInTheDocument();
    expect(localStorage.getItem("resolve_token")).toBeNull();
  });

  it("keeps the entered email on the staff sign-in link", async () => {
    const user = userEvent.setup();
    renderPortalLogin();

    await user.type(screen.getByLabelText("Email address"), "owner@example.com");
    expect(screen.getByRole("link", { name: "Staff sign in" })).toHaveAttribute(
      "href",
      "/login?email=owner%40example.com",
    );
  });

  it("shows an error message when credentials are rejected", async () => {
    const user = userEvent.setup();
    apiMock.post.mockRejectedValue({
      response: {
        status: 401,
        data: { detail: "Invalid email or password." },
      },
    });

    renderPortalLogin();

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

    renderPortalLogin();

    await user.type(screen.getByLabelText("Email address"), "customer@example.com");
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

    renderPortalLogin();

    await user.type(screen.getByLabelText("Email address"), "customer@example.com");
    await user.type(screen.getByLabelText("Password"), "DemoPass123!");
    await user.click(screen.getByRole("button", { name: /sign in/i }));

    const pendingButton = screen.getByRole("button", { name: /signing in/i });
    expect(pendingButton).toBeDisabled();

    resolveRequest({
      data: { token: "customer-token", user: userFixture },
    });

    await waitFor(() => {
      expect(screen.getByText("Portal tickets page")).toBeInTheDocument();
    });
  });
});
