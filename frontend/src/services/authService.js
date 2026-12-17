import { apiRequest } from "./apiClient.js";

/**
 * Log in with email and password (`POST /api/v1/auth/login`).
 * Returns `{ access_token, token_type }`.
 */
export function loginUser({ email, password }) {
  return apiRequest("/api/v1/auth/login", {
    method: "POST",
    body: { email, password },
    auth: false,
  });
}

/**
 * Register a new student account (`POST /api/v1/auth/register`).
 * Returns `{ id, full_name, email, role, is_active, created_at }`.
 */
export function registerStudent({ fullName, email, password }) {
  return apiRequest("/api/v1/auth/register", {
    method: "POST",
    body: {
      full_name: fullName,
      email,
      password,
    },
    auth: false,
  });
}

/**
 * Fetch the currently authenticated user (`GET /api/v1/auth/me`).
 */
export function fetchCurrentUser(signal) {
  return apiRequest("/api/v1/auth/me", {
    signal,
    auth: true,
  });
}
