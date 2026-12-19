import { describe, it, expect, vi, beforeEach } from "vitest";
import { screen } from "@testing-library/react";
import { renderWithProviders } from "@/test/helpers";
import { setNavigator } from "@/lib/navigator";

const state = vi.hoisted(() => ({ token: null as string | null }));

vi.mock("@/lib/api", () => ({
  api: { get: vi.fn(), post: vi.fn(), patch: vi.fn(), delete: vi.fn() },
  default: {},
  getToken: () => state.token,
  setToken: vi.fn(),
  clearAuth: vi.fn(),
  setLogoutHandler: vi.fn(),
}));

import { RequireAuth } from "./RequireAuth";
import { AuthProvider } from "@/context/AuthContext";

describe("RequireAuth", () => {
  let navSpy: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    state.token = null;
    navSpy = vi.fn();
    setNavigator(navSpy as unknown as (to: string, options?: unknown) => void);
  });

  it("redirects to the login page when there is no token", () => {
    renderWithProviders(
      <AuthProvider>
        <RequireAuth>
          <div>Secret content</div>
        </RequireAuth>
      </AuthProvider>,
    );

    expect(screen.queryByText("Secret content")).not.toBeInTheDocument();
    expect(navSpy.mock.calls[0][0]).toBe("/login");
  });

  it("renders children when a token exists", () => {
    state.token = "valid-token";

    renderWithProviders(
      <AuthProvider>
        <RequireAuth>
          <div>Secret content</div>
        </RequireAuth>
      </AuthProvider>,
    );

    expect(screen.getByText("Secret content")).toBeInTheDocument();
    expect(navSpy).not.toHaveBeenCalled();
  });

  it("honours a custom redirect target", () => {
    state.token = null;

    renderWithProviders(
      <AuthProvider>
        <RequireAuth redirectTo="/portal/login">
          <div>Portal content</div>
        </RequireAuth>
      </AuthProvider>,
    );

    expect(screen.queryByText("Portal content")).not.toBeInTheDocument();
    expect(navSpy.mock.calls[0][0]).toBe("/portal/login");
  });
});
