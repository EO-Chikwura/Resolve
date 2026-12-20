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

import { PortalRegister } from "./register";
import { AuthProvider } from "@/context/AuthContext";

const userFixture = {
  id: 9,
  email: "newcustomer@example.com",
  full_name: "New Customer",
  is_platform_admin: false,
  is_active: true,
  date_joined: "2026-01-01T00:00:00Z",
  organization_ids: [3],
};

function renderPortalRegister() {
  return renderWithProviders(
    <AuthProvider>
      <Routes>
        <Route path="/portal/register" element={<PortalRegister />} />
        <Route path="/portal/tickets" element={<div>Portal tickets page</div>} />
      </Routes>
    </AuthProvider>,
    { route: "/portal/register" },
  );
}

describe("PortalRegister", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.clearAllMocks();
  });

  it("registers the customer account atomically and opens the portal", async () => {
    const user = userEvent.setup();
    apiMock.post.mockResolvedValue({
      data: { token: "portal-token", user: userFixture },
    });

    renderPortalRegister();

    await user.type(screen.getByLabelText("Full name"), "New Customer");
    await user.type(screen.getByLabelText("Email address"), "newcustomer@example.com");
    await user.type(screen.getByLabelText("Password"), "StrongPass123!");
    await user.click(screen.getByRole("button", { name: /continue/i }));

    await waitFor(() => {
      expect(apiMock.post).toHaveBeenCalledWith("/api/auth/register/customer/", {
        full_name: "New Customer",
        email: "newcustomer@example.com",
        password: "StrongPass123!",
      });
    });
    expect(apiMock.post).toHaveBeenCalledTimes(1);
    expect(await screen.findByText("Account created")).toBeInTheDocument();
    expect(screen.getByText("Your organization and customer profile are ready.")).toBeInTheDocument();
    expect(localStorage.getItem("resolve_token")).toBe("portal-token");

    await user.click(screen.getByRole("button", { name: /go to my tickets/i }));
    await waitFor(() => {
      expect(screen.getByText("Portal tickets page")).toBeInTheDocument();
    });
  });

  it("shows the duplicate-email error returned by the API", async () => {
    const user = userEvent.setup();
    apiMock.post.mockRejectedValue({
      response: {
        status: 400,
        data: { email: ["A user with this email already exists."] },
      },
    });

    renderPortalRegister();

    await user.type(screen.getByLabelText("Full name"), "Existing Customer");
    await user.type(screen.getByLabelText("Email address"), "existing@example.com");
    await user.type(screen.getByLabelText("Password"), "StrongPass123!");
    await user.click(screen.getByRole("button", { name: /continue/i }));

    expect(
      await screen.findByText("A user with this email already exists."),
    ).toBeInTheDocument();
    expect(screen.queryByText("Account created")).not.toBeInTheDocument();
    expect(localStorage.getItem("resolve_token")).toBeNull();
    expect(screen.getByRole("button", { name: /continue/i })).toBeEnabled();
  });

  it("links back to customer sign-in and staff sign-in", () => {
    renderPortalRegister();
    expect(screen.getByRole("link", { name: "Sign in" })).toHaveAttribute(
      "href",
      "/portal/login",
    );
    expect(screen.getByRole("link", { name: "Staff sign in" })).toHaveAttribute(
      "href",
      "/login",
    );
  });

  it("shows field validation errors instead of a generic failure", async () => {
    const user = userEvent.setup();
    apiMock.post.mockRejectedValue({
      response: {
        status: 400,
        data: { password: ["Ensure this field has at least 8 characters."] },
      },
    });

    renderPortalRegister();

    await user.type(screen.getByLabelText("Full name"), "New Customer");
    await user.type(screen.getByLabelText("Email address"), "newcustomer@example.com");
    await user.type(screen.getByLabelText("Password"), "short");
    await user.click(screen.getByRole("button", { name: /continue/i }));

    expect(
      await screen.findByText("Ensure this field has at least 8 characters."),
    ).toBeInTheDocument();
  });
});
