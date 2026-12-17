const TOKEN_STORAGE_KEY = "aiu_findit_access_token";

const API_BASE_URL = (import.meta.env?.VITE_API_BASE_URL || "").replace(
  /\/+$/,
  ""
);

let unauthorizedHandler = null;

/**
 * Safely read the stored JWT access token from sessionStorage.
 */
export function getStoredToken() {
  try {
    if (typeof sessionStorage === "undefined") return null;
    const token = sessionStorage.getItem(TOKEN_STORAGE_KEY);
    if (typeof token === "string" && token.trim().length > 0) {
      return token;
    }
    return null;
  } catch {
    return null;
  }
}

/**
 * Store a non-empty JWT access token string in sessionStorage.
 */
export function setStoredToken(token) {
  try {
    if (typeof sessionStorage === "undefined") return;
    if (typeof token === "string" && token.trim().length > 0) {
      sessionStorage.setItem(TOKEN_STORAGE_KEY, token);
    } else {
      sessionStorage.removeItem(TOKEN_STORAGE_KEY);
    }
  } catch {
    // Ignore storage access errors (e.g., restricted browser privacy modes).
  }
}

/**
 * Remove any stored JWT access token from sessionStorage.
 */
export function clearStoredToken() {
  try {
    if (typeof sessionStorage === "undefined") return;
    sessionStorage.removeItem(TOKEN_STORAGE_KEY);
  } catch {
    // Ignore storage access errors.
  }
}

/**
 * Register a single callback invoked when an authenticated request returns 401.
 * Returns an unsubscribe function to avoid stale callback references.
 */
export function setOnUnauthorized(handler) {
  unauthorizedHandler = typeof handler === "function" ? handler : null;
  return () => {
    if (unauthorizedHandler === handler) {
      unauthorizedHandler = null;
    }
  };
}

/**
 * Parse a readable error message from a failed FastAPI JSON response.
 */
async function parseErrorMessage(response) {
  let message = `Request failed with status ${response.status}`;
  try {
    const errorData = await response.json();
    if (errorData && typeof errorData.detail === "string") {
      message = errorData.detail;
    } else if (errorData && Array.isArray(errorData.detail)) {
      const parts = errorData.detail.map((entry) => {
        const field = Array.isArray(entry.loc)
          ? entry.loc[entry.loc.length - 1]
          : null;
        return field ? `${field}: ${entry.msg}` : entry.msg;
      });
      if (parts.length > 0) {
        message = parts.join("; ");
      }
    }
  } catch {
    // Keep fallback status message if response body is not JSON.
  }
  return message;
}

/**
 * Perform an HTTP request against the FastAPI backend.
 *
 * - Uses VITE_API_BASE_URL when configured, or relative paths for Vite's proxy.
 * - Attaches `Authorization: Bearer <token>` only when `auth: true`.
 * - Invokes `onUnauthorized` only when an authenticated request receives 401.
 */
export async function apiRequest(
  path,
  { method = "GET", body, signal, auth = false, headers = {} } = {}
) {
  const requestHeaders = { ...headers };
  let requestBody;

  if (body !== undefined) {
    const isFormData =
      typeof FormData !== "undefined" && body instanceof FormData;
    if (isFormData) {
      requestBody = body;
    } else {
      if (!requestHeaders["Content-Type"]) {
        requestHeaders["Content-Type"] = "application/json";
      }
      requestBody = typeof body === "string" ? body : JSON.stringify(body);
    }
  }

  if (auth) {
    const token = getStoredToken();
    if (token) {
      requestHeaders.Authorization = `Bearer ${token}`;
    }
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    method,
    headers: requestHeaders,
    body: requestBody,
    signal,
  });

  if (!response.ok) {
    if (
      auth &&
      response.status === 401 &&
      typeof unauthorizedHandler === "function"
    ) {
      unauthorizedHandler();
    }
    throw new Error(await parseErrorMessage(response));
  }

  if (response.status === 204) {
    return null;
  }

  const text = await response.text();
  if (!text) {
    return null;
  }

  try {
    return JSON.parse(text);
  } catch {
    return text;
  }
}
