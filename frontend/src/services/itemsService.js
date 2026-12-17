import { apiRequest } from "./apiClient.js";

/**
 * Fetch Lost and Found items from the FastAPI backend (public).
 */
export function fetchItems({ itemType = "", status = "", signal } = {}) {
  const params = new URLSearchParams();

  if (itemType) {
    params.append("item_type", itemType);
  }
  if (status) {
    params.append("status", status);
  }

  const query = params.toString();
  const path = query ? `/api/v1/items?${query}` : "/api/v1/items";

  return apiRequest(path, { signal, auth: false });
}

/**
 * Fetch a single Lost or Found item by its UUID (public).
 */
export function fetchItemById(itemId, { signal } = {}) {
  return apiRequest(`/api/v1/items/${itemId}`, { signal, auth: false });
}

/**
 * Upload an item image (JPEG, PNG, WebP, max 5 MB) to Amazon S3 via FastAPI.
 */
export function uploadItemImage(file, { signal } = {}) {
  const formData = new FormData();
  formData.append("file", file);

  return apiRequest("/api/v1/uploads/images", {
    method: "POST",
    body: formData,
    signal,
    auth: true,
  });
}

/**
 * Create a new Lost or Found item report (authenticated).
 */
export function createItem(payload) {
  return apiRequest("/api/v1/items", {
    method: "POST",
    body: payload,
    auth: true,
  });
}

/**
 * Submit a claim for an eligible FOUND/OPEN item (authenticated).
 */
export function createClaim(itemId, payload) {
  return apiRequest(`/api/v1/items/${itemId}/claims`, {
    method: "POST",
    body: payload,
    auth: true,
  });
}

/**
 * Fetch claims from the global reviewer queue (`GET /api/v1/claims`, staff).
 */
export function fetchClaims({ status = "", signal } = {}) {
  const params = new URLSearchParams();
  if (status) {
    params.append("status", status);
  }

  const query = params.toString();
  const path = query ? `/api/v1/claims?${query}` : "/api/v1/claims";

  return apiRequest(path, { signal, auth: true });
}

/**
 * Fetch claims submitted by the currently authenticated user (`GET /api/v1/claims/my`).
 */
export function fetchMyClaims({ status = "", signal } = {}) {
  const params = new URLSearchParams();
  if (status) {
    params.append("status", status);
  }

  const query = params.toString();
  const path = query ? `/api/v1/claims/my?${query}` : "/api/v1/claims/my";

  return apiRequest(path, { signal, auth: true });
}

/**
 * Approve or reject a PENDING claim (`PATCH /api/v1/claims/{claim_id}/review`, staff).
 */
export function reviewClaim(claimId, { status, reviewerNote = "" }) {
  const trimmedNote = reviewerNote.trim();
  return apiRequest(`/api/v1/claims/${claimId}/review`, {
    method: "PATCH",
    body: {
      status,
      reviewer_note: trimmedNote || null,
    },
    auth: true,
  });
}
