import axios, { type AxiosInstance } from "axios";

const API_BASE =
  import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

export const api: AxiosInstance = axios.create({
  baseURL: API_BASE,
  headers: { "Content-Type": "application/json" },
});

let onLogout: (() => void) | null = null;

export function setLogoutHandler(handler: () => void) {
  onLogout = handler;
}

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("resolve_token");
  if (token) {
    config.headers.Authorization = `Token ${token}`;
  }
  // Let the browser set the multipart boundary for file uploads instead of
  // the instance-wide application/json default.
  if (typeof FormData !== "undefined" && config.data instanceof FormData) {
    const headers = config.headers as unknown as {
      delete?: (name: string) => void;
    } & Record<string, unknown>;
    if (typeof headers?.delete === "function") {
      headers.delete("Content-Type");
    } else if (headers) {
      delete headers["Content-Type"];
    }
  }
  return config;
});

api.interceptors.response.use(
  (res) => res,
  (error) => {
    if (error.response && error.response.status === 401) {
      localStorage.removeItem("resolve_token");
      localStorage.removeItem("resolve_user");
      if (onLogout) onLogout();
    }
    return Promise.reject(error);
  },
);

export function getToken(): string | null {
  return localStorage.getItem("resolve_token");
}

export function setToken(token: string, user: unknown) {
  localStorage.setItem("resolve_token", token);
  localStorage.setItem("resolve_user", JSON.stringify(user));
}

export function clearAuth() {
  localStorage.removeItem("resolve_token");
  localStorage.removeItem("resolve_user");
}

export default api;
