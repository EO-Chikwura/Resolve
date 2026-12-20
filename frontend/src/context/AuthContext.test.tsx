import { describe, it, expect, vi, beforeEach } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { renderWithProviders, createTestQueryClient } from "@/test/helpers";
import { setNavigator } from "@/lib/navigator";

const { apiMock, storage } = vi.hoisted(() => {
  const store = new Map<string, string>();
  return {
    apiMock: { get: vi.fn(), post: vi.fn(), patch: vi.fn(), delete: vi.fn() },
    storage: {
      getItem: (k: string) => store.get(k) ?? null,
      setItem: (k: string, v: string) => void store.set(k, v),
      removeItem: (k: string) => void store.delete(k),
      clear: () => store.clear(),
    },
  };
});

vi.mock("@/lib/api", () => ({
  api: apiMock,
  default: apiMock,
  getToken: () => storage.getItem("resolve_token"),
  setToken: (token: string, user: unknown) => {
    storage.setItem("resolve_token", token);
    storage.setItem("resolve_user", JSON.stringify(user));
  },
  clearAuth: () => {
    storage.removeItem("resolve_token");
    storage.removeItem("resolve_user");
  },
  setLogoutHandler: vi.fn(),
}));

import { AuthProvider, useAuth } from "./AuthContext";

const userFixture = {
  id: 1,
  email: "owner@demo.resolve.local",
  full_name: "Demo Owner",
  is_platform_admin: false,
  is_active: true,
  date_joined: "2026-01-01T00:00:00Z",
  organization_ids: [1],
};

function Probe() {
  const { user: ctxUser, token, login, logout } = useAuth();
  return (
    <div>
      <span data-testid="user">{ctxUser?.full_name ?? "anonymous"}</span>
      <span data-testid="token">{token ?? "none"}</span>
      <button onClick={() => login("abc123", userFixture)}>login</button>
      <button onClick={logout}>logout</button>
    </div>
  );
}

describe("AuthContext", () => {
  let navSpy: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    storage.clear();
    vi.clearAllMocks();
    apiMock.post.mockResolvedValue({ data: null, status: 204 });
    navSpy = vi.fn();
    setNavigator(navSpy as unknown as (to: string, options?: unknown) => void);
  });

  it("stores the session on login and exposes it to consumers", async () => {
    const user = userEvent.setup();
    renderWithProviders(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    );

    expect(screen.getByTestId("user")).toHaveTextContent("anonymous");

    await user.click(screen.getByRole("button", { name: "login" }));

    expect(screen.getByTestId("user")).toHaveTextContent("Demo Owner");
    expect(screen.getByTestId("token")).toHaveTextContent("abc123");
    expect(storage.getItem("resolve_token")).toBe("abc123");
    expect(storage.getItem("resolve_user")).toContain("owner@demo.resolve.local");
  });

  it("clears the session on logout and returns to the login page", async () => {
    const user = userEvent.setup();
    storage.setItem("resolve_token", "abc123");
    storage.setItem("resolve_user", JSON.stringify(userFixture));

    renderWithProviders(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    );

    // Restores the session from storage on mount.
    expect(screen.getByTestId("token")).toHaveTextContent("abc123");

    await user.click(screen.getByRole("button", { name: "logout" }));

    await waitFor(() => {
      expect(screen.getByTestId("user")).toHaveTextContent("anonymous");
    });
    expect(storage.getItem("resolve_token")).toBeNull();
    expect(navSpy.mock.calls[0][0]).toBe("/login");
    // The server-side token is revoked using the token captured before clearing.
    expect(apiMock.post).toHaveBeenCalledWith("/api/auth/logout/", null, {
      headers: { Authorization: "Token abc123" },
    });
  });

  it("discards cached query data on both logout and login", async () => {
    const user = userEvent.setup();
    const queryClient = createTestQueryClient();
    storage.setItem("resolve_token", "abc123");
    storage.setItem("resolve_user", JSON.stringify(userFixture));
    queryClient.setQueryData(["memberships"], [
      { id: 1, user_membership_role: "customer" },
    ]);
    queryClient.setQueryData(["portal-tickets"], [{ id: 9 }]);

    renderWithProviders(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
      { queryClient },
    );

    await user.click(screen.getByRole("button", { name: "logout" }));
    await waitFor(() => {
      expect(screen.getByTestId("user")).toHaveTextContent("anonymous");
    });
    expect(queryClient.getQueryData(["memberships"])).toBeUndefined();
    expect(queryClient.getQueryData(["portal-tickets"])).toBeUndefined();

    queryClient.setQueryData(["portal-tickets"], [{ id: 7 }]);
    await user.click(screen.getByRole("button", { name: "login" }));
    expect(queryClient.getQueryData(["portal-tickets"])).toBeUndefined();
  });

  it("returns portal users to the portal login when the session ends", async () => {
    const user = userEvent.setup();
    storage.setItem("resolve_token", "abc123");
    storage.setItem("resolve_user", JSON.stringify(userFixture));
    window.history.pushState({}, "", "/portal/tickets");

    try {
      renderWithProviders(
        <AuthProvider>
          <Probe />
        </AuthProvider>,
      );

      await user.click(screen.getByRole("button", { name: "logout" }));
      await waitFor(() => {
        expect(screen.getByTestId("user")).toHaveTextContent("anonymous");
      });
      expect(storage.getItem("resolve_token")).toBeNull();
      expect(navSpy.mock.calls[0][0]).toBe("/portal/login");
    } finally {
      window.history.pushState({}, "", "/");
    }
  });

  it("still clears the local session when the logout request fails", async () => {
    const user = userEvent.setup();
    apiMock.post.mockRejectedValue(new Error("network down"));
    storage.setItem("resolve_token", "abc123");
    storage.setItem("resolve_user", JSON.stringify(userFixture));

    renderWithProviders(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    );

    await user.click(screen.getByRole("button", { name: "logout" }));
    await waitFor(() => {
      expect(screen.getByTestId("user")).toHaveTextContent("anonymous");
    });
    expect(storage.getItem("resolve_token")).toBeNull();
    expect(navSpy.mock.calls[0][0]).toBe("/login");
  });
});
