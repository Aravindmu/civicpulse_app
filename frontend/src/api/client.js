import axios from "axios";

const API_BASE = import.meta.env.VITE_API_URL || "/api/v1";

/**
 * BFF-first API client:
 * Uses httpOnly cookies (`withCredentials: true`) managed by `/api/v1/bff/auth/*`,
 * keeping JWT access/refresh tokens out of browser-accessible storage.
 */
export const apiClient = axios.create({
  baseURL: API_BASE,
  timeout: 30000,
  withCredentials: true,
});

let refreshPromise = null;

apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error.config;
    const isAuthEndpoint =
      original?.url?.includes("/bff/auth/login") ||
      original?.url?.includes("/bff/auth/refresh") ||
      original?.url?.includes("/bff/auth/session");
    if (error.response?.status === 401 && !original?._retry && !isAuthEndpoint) {
      original._retry = true;
      try {
        if (!refreshPromise) {
          refreshPromise = apiClient
            .post("/bff/auth/refresh/")
            .finally(() => {
              refreshPromise = null;
            });
        }
        await refreshPromise;
        return apiClient(original);
      } catch {
        return Promise.reject(error);
      }
    }
    return Promise.reject(error);
  }
);

export function extractErrorMessage(err, fallback = "Something went wrong.") {
  return (
    err?.response?.data?.error?.message ||
    err?.response?.data?.detail ||
    err?.message ||
    fallback
  );
}
