import { describe, it, expect, vi } from "vitest";
import { screen } from "@testing-library/react";
import { Routes, Route } from "react-router-dom";
import { renderWithProviders } from "@/test/helpers";

vi.mock("@/lib/api", () => ({
  api: { get: vi.fn(), post: vi.fn(), patch: vi.fn(), delete: vi.fn() },
  default: {},
  getToken: () => null,
  setToken: vi.fn(),
  clearAuth: vi.fn(),
  setLogoutHandler: vi.fn(),
}));

import { RegisterPage } from "./register";
import { AuthProvider } from "@/context/AuthContext";

describe("RegisterPage", () => {
  it("links customers to the customer portal registration and sign-in pages", () => {
    renderWithProviders(
      <AuthProvider>
        <Routes>
          <Route path="/register" element={<RegisterPage />} />
        </Routes>
      </AuthProvider>,
      { route: "/register" },
    );

    expect(
      screen.getByRole("link", { name: "Create a customer account" }),
    ).toHaveAttribute("href", "/portal/register");
    expect(screen.getByRole("link", { name: "customer sign in" })).toHaveAttribute(
      "href",
      "/portal/login",
    );
  });
});
