import { createContext, useContext, useEffect, useState, useCallback } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { navigate } from "@/lib/navigator";
import {
  api,
  setToken,
  clearAuth,
  getToken,
  setLogoutHandler,
} from "@/lib/api";
import type { User } from "@/types";

interface AuthContextType {
  user: User | null;
  token: string | null;
  isLoading: boolean;
  login: (token: string, user: User) => void;
  logout: () => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

function readStoredUser(): User | null {
  const token = getToken();
  if (!token) return null;
  try {
    const raw = localStorage.getItem("resolve_user");
    return raw ? (JSON.parse(raw) as User) : null;
  } catch {
    clearAuth();
    return null;
  }
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const queryClient = useQueryClient();
  const [user, setUser] = useState<User | null>(readStoredUser);
  const [isLoading, setIsLoading] = useState(true);

  const token = getToken();

  useEffect(() => {
    setIsLoading(false);
  }, []);

  const login = useCallback(
    (token: string, user: User) => {
      // Drop anything cached for the previous account so the new session never
      // renders stale memberships/tickets (or gets routed by them).
      queryClient.removeQueries();
      setToken(token, user);
      setUser(user);
    },
    [queryClient],
  );

  const logout = useCallback(() => {
    // Revoke the token server-side before clearing local state (best-effort:
    // logout must still complete if the API is unreachable). Send the captured
    // token explicitly because the request interceptor reads localStorage.
    const token = getToken();
    if (token) {
      Promise.resolve(
        api.post("/api/auth/logout/", null, {
          headers: { Authorization: `Token ${token}` },
        }),
      ).catch(() => {});
    }
    clearAuth();
    setUser(null);
    queryClient.clear();
    const onPortal = window.location.pathname.startsWith("/portal");
    navigate(onPortal ? "/portal/login" : "/login");
  }, [queryClient]);

  useEffect(() => {
    setLogoutHandler(logout);
  }, [logout]);

  return (
    <AuthContext.Provider value={{ user, token, isLoading, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within an AuthProvider");
  return ctx;
}
